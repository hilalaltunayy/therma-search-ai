"""Synthetic storage/recovery failure injection. No torch, GPU or real training."""

from copy import deepcopy
import errno
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from test_phase07 import make_phase07_baseline, synthetic_runtime, synthetic_probe
from src.data.audit import file_digest
from src.training.phase07_plan import prepare_phase07, fingerprint
from src.training.checkpoint_store import (
    IntegrityError,
    describe_file,
    exclusive_json,
    verified_copy,
    seal_local,
    publish_local,
    validate_commit,
    require_space,
)
from src.training.phase07_recovery import (
    LEGACY_REVISION,
    audit_block,
    audit_all,
    create_session,
    validate_session,
    archive_stale_locks,
    inspect_trusted_checkpoint,
    durable_candidates,
    save_audit,
)
from src.training.phase07_durable import (
    run_recovery,
    recovery_preflight,
    recovery_lease,
    _durable_trainer,
)


def fake_state(path, plan, arm):
    return {
        "completed_epoch": 2,
        "next_epoch": 3,
        "history": {"epoch": [1, 2], "loss": [2.0, 1.0]},
        "history_columns": ["epoch", "loss"],
        "best_fitness": 0.5,
        "training_finished": False,
    }


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        baseline, archive = make_phase07_baseline(self.root)
        self.block, status = prepare_phase07(
            baseline,
            archive,
            self.root / "blocks",
            self.root / "work",
            git_commit=LEGACY_REVISION,
            batch=4,
        )
        self.data = Path(status["dataset_directory"])
        self.plan = json.loads((self.block / "frozen_plan.json").read_text())
        for arm in ("P07-C0", "P07-A1"):
            p = self.block / arm / "attempts/done"
            p.mkdir(parents=True)
            (p / "best.pt").write_bytes(b"completed-model")
            exclusive_json(p / "validation_metrics.json", {"SYNTHETIC": True})
            exclusive_json(
                p / "attempt_status.json",
                {"status": "complete", "best_sha256": file_digest(p / "best.pt")},
            )

    def files(self, root=None):
        return {
            str(p): file_digest(p)
            for p in (root or self.block).rglob("*")
            if p.is_file()
        }

    def bundle(self, arm="P07-A2", local=None, kind="epoch", epoch=2, stop=False):
        local = local or self.root / "spool" / self.block.name / arm / "attempt"
        local.mkdir(parents=True)
        for name in ("last.pt", "best.pt"):
            (local / name).write_bytes(b"SYNTHETIC MODEL " + name.encode())
        exclusive_json(
            local / "stopper.json",
            {
                "patience": 10,
                "best_epoch": 2,
                "best_fitness": 0.5,
                "possible_stop": False,
            },
        )
        (local / "results.csv").write_text(
            "epoch,loss\n" + "".join(f"{i},1.0\n" for i in range(1, epoch + 1))
        )
        files = {
            n: local / n for n in ("last.pt", "best.pt", "stopper.json", "results.csv")
        }
        marker = seal_local(
            files,
            local / "bundle",
            {
                "arm": arm,
                "epoch": epoch,
                "plan_sha256": self.plan["plan_sha256"],
                "kind": kind,
                "training_stop_requested": stop,
            },
        )
        return local, marker

    def session(self):
        audit = audit_block(self.block)
        session = create_session(
            self.block,
            audit,
            code_revision="new-code",
            approval="MIGRATE STORAGE " + audit["audit_sha256"],
        )
        return session, audit

    def test_read_only_all_blocks_hashes_locks_and_missing_payloads(self):
        d = self.block / "P07-A2/attempts/failed/snapshots/epoch_0015"
        d.mkdir(parents=True)
        exclusive_json(d / "complete.json", {"files": {"last.pt": "0" * 64}})
        (self.block / "active.lock").write_text("legacy timestamp")
        before = self.files()
        report = audit_all(self.block.parent)
        self.assertEqual(before, self.files())
        item = report["blocks"][0]
        self.assertEqual(len(item["files"]), len(before))
        self.assertEqual(len(item["locks"]), 1)
        self.assertTrue(any("Incomplete snapshot" in x for x in item["issues"]))
        self.assertEqual(item["arms"]["P07-A1"]["policy"], "protected_never_retrain")
        self.assertEqual(item["arms"]["P07-A2"]["checkpoint_files"], 0)
        save_audit(report, self.root / "new_audit")
        with self.assertRaises(FileExistsError):
            save_audit(report, self.root / "new_audit")

    def test_content_addressed_upload_and_exact_replay_dedup(self):
        local, marker = self.bundle()
        remote = self.root / "remote"
        first = publish_local(marker, remote)
        before = self.files(remote / "objects")
        second = publish_local(marker, remote)
        self.assertNotEqual(first, second)
        self.assertEqual(before, self.files(remote / "objects"))
        self.assertEqual(validate_commit(first, remote)["epoch"], 2)
        self.assertTrue((local / "last.pt").is_file())
        with self.assertRaises(FileExistsError):
            exclusive_json(first, {})

    def test_full_storage_stops_before_commit_and_keeps_sources(self):
        local, marker = self.bundle()
        before = self.files(local)
        with patch(
            "src.training.checkpoint_store.shutil.disk_usage",
            return_value=SimpleNamespace(free=0),
        ):
            with self.assertRaises(OSError) as exc:
                publish_local(marker, self.root / "full")
        self.assertEqual(exc.exception.errno, errno.ENOSPC)
        self.assertEqual(before, self.files(local))
        self.assertFalse(list((self.root / "full").glob("commits/**/*.json")))

    def test_disconnect_keeps_torn_object_and_no_complete_marker(self):
        local, marker = self.bundle()
        before = self.files(local)

        def interrupted(src, dst, **kwargs):
            dst.write(src.read(3))
            raise OSError("Drive disconnected")

        with patch("src.training.checkpoint_store.shutil.copyfileobj", interrupted):
            with self.assertRaisesRegex(OSError, "disconnected"):
                publish_local(marker, self.root / "offline")
        self.assertEqual(before, self.files(local))
        self.assertFalse(list((self.root / "offline").glob("commits/**/*.json")))
        with self.assertRaises(IntegrityError):
            publish_local(marker, self.root / "offline")
        self.assertTrue(list((self.root / "offline/objects").glob("*")))

    def test_bad_hash_readback_and_missing_checkpoint_never_commit(self):
        local, marker = self.bundle()
        record = json.loads(marker.read_text())
        (local / "last.pt").write_bytes(b"corrupt")
        with self.assertRaises(IntegrityError):
            publish_local(marker, self.root / "bad")
        self.assertFalse(list((self.root / "bad").glob("commits/**/*.json")))
        (
            local / "last.pt"
        ).unlink()  # fixture simulates missing source; production never deletes
        with self.assertRaises(IntegrityError):
            publish_local(marker, self.root / "missing")
        other = self.root / "unchanged"
        other.write_bytes(b"original")
        with self.assertRaises(IntegrityError):
            verified_copy(local / "best.pt", other)
        self.assertEqual(other.read_bytes(), b"original")

    def test_half_written_marker_and_post_commit_corruption_rejected(self):
        _, marker = self.bundle()
        remote = self.root / "remote"
        commit = publish_local(marker, remote)
        record = validate_commit(commit, remote)
        obj = remote / record["files"]["last.pt"]["object"]
        obj.write_bytes(b"bad")
        with self.assertRaises(IntegrityError):
            validate_commit(commit, remote)
        partial = remote / "commits/P07-A2/torn.json"
        partial.write_text("{")
        with self.assertRaises(ValueError):
            validate_commit(partial, remote)

    def test_lock_archival_requires_fresh_process_check_approval_and_all_sessions(self):
        lock = self.block / "active.lock"
        lock.write_text("legacy")
        audit = audit_block(self.block)
        with self.assertRaises(PermissionError):
            archive_stale_locks(audit, approval="")
        phrase = "ARCHIVE LOCKS " + audit["audit_sha256"]
        with patch(
            "src.training.phase07_recovery.process_evidence",
            return_value={"clear": False},
        ):
            with self.assertRaises(RuntimeError):
                archive_stale_locks(audit, approval=phrase, other_sessions_stopped=True)
        self.assertEqual(lock.read_text(), "legacy")
        with patch(
            "src.training.phase07_recovery.process_evidence",
            return_value={"clear": True},
        ):
            result = archive_stale_locks(
                audit, approval=phrase, other_sessions_stopped=True
            )
        self.assertEqual(Path(result[0]["archived"]).read_text(), "legacy")
        self.assertFalse(lock.exists())
        self.assertTrue(list((self.block / "recovery_lock_archive").glob("approval*")))

    def test_lock_changes_after_audit_and_foreign_lock_never_archived(self):
        lock = self.block / "active.lock"
        lock.write_text("old")
        audit = audit_block(self.block)
        lock.write_text("new")
        with patch(
            "src.training.phase07_recovery.process_evidence",
            return_value={"clear": True},
        ):
            with self.assertRaises(IntegrityError):
                archive_stale_locks(
                    audit,
                    approval="ARCHIVE LOCKS " + audit["audit_sha256"],
                    other_sessions_stopped=True,
                )
        self.assertEqual(lock.read_text(), "new")
        with self.assertRaises(FileExistsError):
            with recovery_lease(self.block):
                pass

    def test_new_lease_only_archives_own_lock_and_keeps_history(self):
        with recovery_lease(self.block):
            self.assertTrue((self.block / "active.lock").exists())
        self.assertFalse((self.block / "active.lock").exists())
        self.assertEqual(
            len(list((self.block / "recovery_lock_archive").glob("released*.lock"))), 1
        )

    def test_storage_migration_does_not_change_plan_or_science(self):
        before = (self.block / "frozen_plan.json").read_bytes()
        session, audit = self.session()
        block, plan, transition = validate_session(session, "new-code")
        self.assertEqual(before, (self.block / "frozen_plan.json").read_bytes())
        self.assertEqual(plan["plan_sha256"], self.plan["plan_sha256"])
        self.assertFalse(transition["training_authorized"])
        with self.assertRaises(IntegrityError):
            validate_session(session, "different-code")
        audit["arms"]["P07-A2"]["last_logged_epoch"] = 99
        with self.assertRaises(IntegrityError):
            create_session(
                block,
                audit,
                code_revision="new-code",
                approval="MIGRATE STORAGE " + audit["audit_sha256"],
            )

    def test_native_checkpoint_requires_optimizer_history_version_and_frozen_args(self):
        path = self.root / "native.pt"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("data", "SYNTHETIC")
        groups = [
            {"initial_lr": 0.002, "betas": [0.9, 0.999], "eps": 1e-8, "weight_decay": d}
            for d in (0.0, 0.0005, 0.0)
        ]
        native = {
            "epoch": 1,
            "version": "8.3.228",
            "train_args": self.plan["arms"]["P07-A2"]["train_arguments"],
            "optimizer": {"state": {0: {}}, "param_groups": groups},
            "ema": object(),
            "scaler": {},
            "updates": 2,
            "best_fitness": 0.5,
            "train_results": {"epoch": [1, 2], "loss": [2.0, 1.0]},
        }
        fake = SimpleNamespace(load=lambda *a, **kw: native)
        with patch.dict(sys.modules, {"torch": fake}):
            state = inspect_trusted_checkpoint(path, self.plan, "P07-A2")
            self.assertEqual(state["next_epoch"], 3)
            for key, value in [
                ("epoch", -1),
                ("optimizer", None),
                ("version", "wrong"),
                ("train_results", {"epoch": [1]}),
            ]:
                original = native[key]
                native[key] = value
                with self.assertRaises(IntegrityError):
                    inspect_trusted_checkpoint(path, self.plan, "P07-A2")
                native[key] = original
            native["train_args"] = {**native["train_args"], "optimizer": "auto"}
            with self.assertRaises(IntegrityError):
                inspect_trusted_checkpoint(path, self.plan, "P07-A2")

    def test_local_unpublished_bundle_can_recover_without_drive_checkpoint(self):
        local, marker = self.bundle()
        before = self.files()
        audit = audit_block(
            self.block,
            extra_roots=[self.root / "spool"],
            trusted_checkpoints=True,
            inspector=fake_state,
        )
        certified = [c for c in audit["candidates"] if c["status"] == "resumable"]
        self.assertEqual(len(certified), 1)
        self.assertEqual(certified[0]["state"]["completed_epoch"], 2)
        self.assertEqual(before, self.files())
        (local / "stopper.json").write_text("{}")
        candidates = durable_candidates(
            self.block,
            self.plan,
            "P07-A2",
            extra_roots=[self.root / "spool"],
            inspector=fake_state,
        )
        self.assertEqual(candidates[0]["status"], "not_resumable")

    def test_legacy_raw_last_can_match_snapshot_hash_even_if_snapshot_last_missing(
        self,
    ):
        local, _ = self.bundle(local=self.block / "P07-A2/attempts/old/train/weights")
        marker = self.block / "P07-A2/attempts/old/snapshots/epoch_0002"
        marker.mkdir(parents=True)
        (marker / "stopper.json").write_bytes((local / "stopper.json").read_bytes())
        exclusive_json(
            marker / "complete.json",
            {
                "arm": "P07-A2",
                "epoch": 2,
                "plan_sha256": self.plan["plan_sha256"],
                "files": {
                    n: file_digest(local / n)
                    for n in ("last.pt", "best.pt", "stopper.json")
                },
            },
        )
        audit = audit_block(self.block, trusted_checkpoints=True, inspector=fake_state)
        self.assertTrue(
            any(
                c["path"] == str(local / "last.pt") and c["status"] == "resumable"
                for c in audit["candidates"]
            )
        )
        self.assertTrue(any("Incomplete snapshot" in x for x in audit["issues"]))

    def test_training_default_gate_and_restart_confirmation(self):
        session, audit = self.session()
        before = self.files()
        with self.assertRaises(PermissionError):
            run_recovery(
                session,
                self.data,
                self.root / "none",
                audit,
                self.root / "spool",
                code_revision="new-code",
            )
        self.assertEqual(before, self.files())
        exclusive_json(self.block / "runtime_lock.json", synthetic_runtime())
        with patch("src.training.phase07_durable.runtime_identity", synthetic_runtime):
            preflight, record = recovery_preflight(
                session,
                self.data,
                self.root / "spool",
                code_revision="new-code",
                probe=synthetic_probe,
            )
            self.assertEqual({r["imgsz"] for r in record["results"]}, {640, 960})
            with self.assertRaisesRegex(PermissionError, "RESTART A2 FROM EPOCH 0"):
                run_recovery(
                    session,
                    self.data,
                    preflight,
                    audit,
                    self.root / "spool",
                    code_revision="new-code",
                    training_approval="TRAIN A2 THEN R1 " + audit["audit_sha256"],
                )

    def test_fake_end_to_end_a2_then_r1_and_no_c0_a1_writes(self):
        session, audit = self.session()
        protected = {
            p: h for p, h in self.files().items() if "/P07-C0/" in p or "/P07-A1/" in p
        }
        exclusive_json(self.block / "runtime_lock.json", synthetic_runtime())
        calls = []

        def factory(dest, data, plan, arm, remote, local, resume):
            calls.append(arm)

            class Trainer:
                callbacks = {}

                def add_callback(self, k, v):
                    self.callbacks[k] = v

                def train(self):
                    files, marker = self_outer.bundle(
                        arm=arm, local=local / "native", epoch=40, stop=True
                    )
                    self.best = files / "best.pt"
                    self.durable_local_marker = marker

            return Trainer()

        self_outer = self
        with patch("src.training.phase07_durable.runtime_identity", synthetic_runtime):
            preflight, _ = recovery_preflight(
                session,
                self.data,
                self.root / "spool",
                code_revision="new-code",
                probe=synthetic_probe,
            )
            result = run_recovery(
                session,
                self.data,
                preflight,
                audit,
                self.root / "spool",
                code_revision="new-code",
                training_approval="TRAIN A2 THEN R1 " + audit["audit_sha256"],
                a2_approval="RESTART A2 FROM EPOCH 0 " + audit["audit_sha256"],
                trainer_factory=factory,
                evaluator=lambda *a, **kw: {"SYNTHETIC": True},
            )
            again = run_recovery(
                session,
                self.data,
                preflight,
                audit,
                self.root / "spool",
                code_revision="new-code",
                training_approval="TRAIN A2 THEN R1 " + audit["audit_sha256"],
                trainer_factory=factory,
            )
        self.assertEqual(calls, ["P07-A2", "P07-R1"])
        self.assertEqual(result["P07-R1"], "complete")
        self.assertEqual(again["P07-A2"], "already_complete")
        self.assertEqual(protected, {p: file_digest(Path(p)) for p in protected})

    def test_final_eval_stripping_never_changes_sealed_sources(self):
        class Base:
            def __init__(self, **kw):
                pass

            def final_eval(self):
                self.last.write_bytes(b"STRIPPED")
                self.best.write_bytes(b"STRIPPED")

        local = self.root / "local"
        local.mkdir()
        last = local / "last.pt"
        best = local / "best.pt"
        last.write_bytes(b"KEEP LAST")
        best.write_bytes(b"KEEP BEST")
        with patch(
            "src.training.phase07_durable.controlled_trainer_class", return_value=Base
        ):
            trainer = _durable_trainer(
                local / "train",
                self.data,
                self.plan,
                "P07-A2",
                self.root / "remote",
                local,
                None,
            )
            trainer.last = last
            trainer.best = best
            trainer.final_eval()
        self.assertEqual(last.read_bytes(), b"KEEP LAST")
        self.assertEqual(best.read_bytes(), b"KEEP BEST")

    def test_certified_resume_restores_history_stopper_and_new_attempt_paths(self):
        original, marker = self.bundle()
        audit = audit_block(
            self.block,
            extra_roots=[self.root / "spool"],
            trusted_checkpoints=True,
            inspector=fake_state,
        )
        session = create_session(
            self.block,
            audit,
            code_revision="new-code",
            approval="MIGRATE STORAGE " + audit["audit_sha256"],
        )
        before = self.files(original)
        exclusive_json(self.block / "runtime_lock.json", synthetic_runtime())
        calls = []
        outer = self

        def factory(dest, data, plan, arm, remote, local, resume):
            calls.append((arm, resume))
            dest.mkdir(parents=True, exist_ok=True)

            class Trainer:
                def add_callback(self, key, callback):
                    self.callback = callback

                def train(self):
                    self.callback(self)
                    if resume:
                        outer.assertEqual(self.stopper.best_epoch, 2)
                        outer.assertEqual(
                            self.csv.read_text().splitlines()[1:], ["1,2.0", "2,1.0"]
                        )
                        outer.assertTrue(resume.is_relative_to(local / "resume_input"))
                        outer.assertEqual(
                            resume.read_bytes(), (original / "last.pt").read_bytes()
                        )
                    files, marker = outer.bundle(
                        arm=arm, local=local / "native", epoch=40, stop=True
                    )
                    self.best = files / "best.pt"
                    self.durable_local_marker = marker

            t = Trainer()
            t.csv = dest / "results.csv"
            t.stopper = SimpleNamespace(best_epoch=0, patience=10)
            t.optimizer = type("AdamW", (), {})()
            t.scheduler = type("LambdaLR", (), {})()
            t.accumulate = 16
            t.optimizer.param_groups = [
                {
                    "initial_lr": 0.002,
                    "lr": 0.002,
                    "betas": [0.9, 0.999],
                    "eps": 1e-8,
                    "weight_decay": d,
                }
                for d in (0.0, 0.0005, 0.0)
            ]
            return t

        with patch("src.training.phase07_durable.runtime_identity", synthetic_runtime):
            preflight, _ = recovery_preflight(
                session,
                self.data,
                self.root / "spool",
                code_revision="new-code",
                probe=synthetic_probe,
            )
            result = run_recovery(
                session,
                self.data,
                preflight,
                audit,
                self.root / "spool",
                code_revision="new-code",
                training_approval="TRAIN A2 THEN R1 " + audit["audit_sha256"],
                a2_approval="RESUME A2 FROM EPOCH 2 " + audit["audit_sha256"],
                inspector=fake_state,
                trainer_factory=factory,
                evaluator=lambda *a, **kw: {"SYNTHETIC": True},
            )
        self.assertEqual([a for a, r in calls], ["P07-A2", "P07-R1"])
        self.assertIsNone(calls[1][1])
        self.assertEqual(before, self.files(original))
        self.assertEqual(result["P07-A2"], "complete")

    def test_memory_failure_blocks_training_without_per_arm_batch_fallback(self):
        session, audit = self.session()
        exclusive_json(self.block / "runtime_lock.json", synthetic_runtime())

        def probe(*args):
            return {**synthetic_probe(*args), "passed": args[-1] != "P07-R1"}

        with patch("src.training.phase07_durable.runtime_identity", synthetic_runtime):
            preflight, record = recovery_preflight(
                session,
                self.data,
                self.root / "spool",
                code_revision="new-code",
                probe=probe,
            )
            self.assertEqual(record["status"], "blocked")
            with self.assertRaises(IntegrityError):
                run_recovery(
                    session,
                    self.data,
                    preflight,
                    audit,
                    self.root / "spool",
                    code_revision="new-code",
                    training_approval="TRAIN A2 THEN R1 " + audit["audit_sha256"],
                    a2_approval="RESTART A2 FROM EPOCH 0 " + audit["audit_sha256"],
                )
        self.assertEqual(
            json.loads((self.block / "frozen_plan.json").read_text())["common"][
                "batch"
            ],
            4,
        )

    def test_missing_state_never_certifies_epoch_from_csv_or_directory_name(self):
        path = self.block / "P07-A2/attempts/failure/snapshots/epoch_0015"
        path.mkdir(parents=True)
        (path / "results.csv").write_text("epoch,loss\n15,1\n")
        audit = audit_block(self.block, trusted_checkpoints=True, inspector=fake_state)
        self.assertEqual(audit["arms"]["P07-A2"]["last_logged_epoch"], 15)
        self.assertFalse([c for c in audit["candidates"] if c["status"] == "resumable"])

    def test_unknown_legacy_revision_and_plan_drift_are_not_bypassed(self):
        path = self.block / "frozen_plan.json"
        plan = json.loads(path.read_text())
        plan["git_commit"] = "unknown"
        plan["plan_sha256"] = fingerprint(
            {k: v for k, v in plan.items() if k != "plan_sha256"}
        )
        path.write_text(json.dumps(plan))
        audit = audit_block(self.block)
        with self.assertRaisesRegex(IntegrityError, "Unsupported legacy"):
            create_session(
                self.block,
                audit,
                code_revision="new-code",
                approval="MIGRATE STORAGE " + audit["audit_sha256"],
            )

    def test_discovery_lists_unassigned_local_checkpoint_without_following_drive(self):
        from src.training.phase07_recovery import discover_local_checkpoints

        root = self.root / "content"
        root.mkdir()
        (root / "unknown.pt").write_bytes(b"keep")
        (root / "drive").mkdir()
        (root / "drive/hidden.pt").write_bytes(b"not local")
        files = discover_local_checkpoints(root, exclude_roots=[root / "drive"])
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0]["ownership"], "not_inferred")

    def test_unassigned_local_last_requires_exact_snapshot_hash_and_native_state(self):
        local, _ = self.bundle(local=self.root / "generic/runs/detect/train/weights")
        marker = self.block / "P07-A2/attempts/old/snapshots/epoch_0002"
        marker.mkdir(parents=True)
        (marker / "stopper.json").write_bytes((local / "stopper.json").read_bytes())
        exclusive_json(
            marker / "complete.json",
            {
                "arm": "P07-A2",
                "epoch": 2,
                "plan_sha256": self.plan["plan_sha256"],
                "files": {
                    n: file_digest(local / n)
                    for n in ("last.pt", "best.pt", "stopper.json")
                },
            },
        )
        audit = audit_block(
            self.block,
            candidate_files=[local / "last.pt", local / "best.pt"],
            trusted_checkpoints=True,
            inspector=fake_state,
        )
        self.assertTrue(
            any(
                c["status"] == "resumable" and c["path"] == str(local / "last.pt")
                for c in audit["candidates"]
            )
        )

    def test_missing_cpu_package_is_unknown_validation_not_absent_checkpoint(self):
        self.bundle(local=self.block / "P07-A2/attempts/old/weights")

        def unavailable(*args):
            raise ModuleNotFoundError("ultralytics missing")

        audit = audit_block(self.block, trusted_checkpoints=True, inspector=unavailable)
        self.assertTrue(
            any(c["status"] == "validation_unavailable" for c in audit["candidates"])
        )
        self.assertFalse([c for c in audit["candidates"] if c["status"] == "resumable"])


if __name__ == "__main__":
    unittest.main()


class NativeIOSafetyTests(unittest.TestCase):
    """Pinned save_model/final_eval adaptation checked with a native-shaped fake base."""

    setUp = RecoveryTests.setUp

    def test_native_save_failure_leaves_local_bundle_stops_epoch_and_preserves_previous(
        self,
    ):
        class Base:
            def __init__(self, **kw):
                pass

            def save_model(self):
                for path in (self.last, self.best):
                    with zipfile.ZipFile(path, "w") as z:
                        z.writestr("native", "SYNTHETIC EPOCH " + str(self.epoch))

        local = self.root / "native"
        local.mkdir()
        old = local / "old.pt"
        old.write_bytes(b"OLD IMMUTABLE")
        (local / "results.csv").write_text("epoch,loss\n1,2\n")
        with patch(
            "src.training.phase07_durable.controlled_trainer_class", return_value=Base
        ):
            trainer = _durable_trainer(
                local / "train",
                self.data,
                self.plan,
                "P07-A2",
                self.root / "remote",
                local,
                None,
            )
            trainer.last = old
            trainer.best = old
            trainer.epoch = 0
            trainer.stop = False
            trainer.stopper = SimpleNamespace(
                best_epoch=1, best_fitness=0.5, patience=10
            )
            trainer.args = SimpleNamespace(
                **self.plan["arms"]["P07-A2"]["train_arguments"]
            )
            trainer.csv = local / "results.csv"
            with patch(
                "src.training.phase07_durable.publish_local",
                side_effect=OSError(28, "Drive full"),
            ):
                with self.assertRaises(OSError):
                    trainer.save_model()
        self.assertTrue(trainer.durable_local_marker.is_file())
        self.assertEqual(old.read_bytes(), b"OLD IMMUTABLE")
        self.assertEqual(trainer.args.save_period, 1)
        self.assertEqual(trainer.save_period, -1)
        self.assertFalse(list((self.root / "remote").glob("commits/**/*.json")))
