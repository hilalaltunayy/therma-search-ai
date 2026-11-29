"""Opt-in recovery runner. Legacy attempts/C0/A1 are read-only; all new training writes locally."""

from contextlib import contextmanager
import csv
import gc
import json
import os
from pathlib import Path
import socket
import time
import zipfile

from src.data.audit import file_digest
from .checkpoint_store import (
    IntegrityError,
    describe_file,
    verify_file,
    exclusive_json,
    verified_copy,
    seal_local,
    publish_local,
    validate_commit,
    stamp,
    require_space,
)
from .phase07_plan import fingerprint
from .phase07_runtime import (
    load_block,
    runtime_identity,
    optimizer_snapshot,
    verify_optimizer,
    controlled_trainer_class,
    probe_training_memory,
    evaluate_arm,
)
from .phase07_recovery import (
    validate_session,
    inspect_trusted_checkpoint,
)


def event(directory, *, remote=None, **value):
    path = exclusive_json(Path(directory) / "events" / (stamp() + ".json"), value)
    if remote is not None:
        verified_copy(
            path,
            Path(remote) / "events" / value["arm"] / Path(directory).name / path.name,
        )
    return path


@contextmanager
def recovery_lease(block):
    """Create our own JSON lease; only OUR unchanged lease is archived on normal/error exit.

    Existing timestamp-only locks are never automatically cleared. If release I/O
    fails, the original active lock stays for the explicit stale-lock procedure.
    """
    block = Path(block)
    if list(block.glob("*/active.lock")):
        raise RuntimeError("Existing arm locks require explicit archival first.")
    path = block / "active.lock"
    value = {
        "owner": stamp(),
        "host": socket.gethostname(),
        "pid": os.getpid(),
        "kind": "durable_recovery_lease",
    }
    # Exclusive create prevents another process acquiring a legacy training lock.
    with path.open("x") as stream:
        json.dump(value, stream)
        stream.flush()
        os.fsync(stream.fileno())
    digest = file_digest(path)

    def release():
        if file_digest(path) != digest:
            raise IntegrityError("Our lease changed; not released.")
        target = (
            block / "recovery_lock_archive" / ("released_" + value["owner"] + ".lock")
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        os.rename(path, target)

    try:
        yield
    except BaseException:
        try:
            release()
        except (OSError, ValueError):
            pass
        raise
    else:
        release()


def recovery_preflight(session, dataset, local_root, *, code_revision, probe=None):
    block, plan, _ = validate_session(session, code_revision)
    if str(Path(local_root).resolve()).startswith("/content/drive/") or Path(
        local_root
    ).resolve().is_relative_to(block):
        raise IntegrityError(
            "Preflight spool must be local, outside Drive/source block."
        )
    load_block(block, dataset)
    if (block / "active.lock").exists() or list(block.glob("*/active.lock")):
        raise RuntimeError("Resolve locks explicitly before preflight.")
    runtime = runtime_identity()
    if runtime != json.loads((block / "runtime_lock.json").read_text()):
        raise IntegrityError(
            "Original GPU/software identity differs; no silent override."
        )
    local = (
        Path(local_root) / block.name / Path(session).name / ("preflight_" + stamp())
    )
    local.mkdir(parents=True, exist_ok=False)
    results = [
        (probe or probe_training_memory)(local / arm, Path(dataset), plan, arm)
        for arm in ("P07-A2", "P07-R1")
    ]
    record = {
        "status": "passed" if all(r["passed"] for r in results) else "blocked",
        "plan_sha256": plan["plan_sha256"],
        "runtime": runtime,
        "results": results,
        "recovery_git_commit": code_revision,
        "training_executed": False,
    }
    exclusive_json(local / "memory_preflight.json", record)
    remote = Path(session) / "preflights" / ("preflight_" + stamp() + ".json")
    verified_copy(local / "memory_preflight.json", remote)
    return remote, record


def _check_preflight(session, plan, preflight, revision):
    path = Path(preflight).resolve()
    if not path.is_relative_to(Path(session).resolve() / "preflights"):
        raise IntegrityError("Preflight outside this recovery session.")
    record = json.loads(path.read_text())
    runtime = runtime_identity()
    if (
        record.get("status") != "passed"
        or record.get("plan_sha256") != plan["plan_sha256"]
        or record.get("recovery_git_commit") != revision
        or record.get("runtime") != runtime
    ):
        raise IntegrityError("Recovery preflight identity/status mismatch.")
    if {r["arm"] for r in record["results"] if r["passed"]} != {"P07-A2", "P07-R1"}:
        raise IntegrityError("Both 640/A2 and 960/R1 must pass common-batch preflight.")
    return runtime


def memory_statistics():
    try:
        import torch

        if torch.cuda.is_available():
            return {
                "available": True,
                "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
                "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
            }
    except ImportError:
        pass
    return {
        "available": False,
        "reason": "No CUDA memory measurement (CPU/synthetic context).",
    }


def _history(path, state):
    # Native checkpoint train_results are parsed historical CSV values, not invented rows.
    fields = state["history_columns"]
    with Path(path).open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(
            {k: state["history"][k][i] for k in fields}
            for i in range(state["completed_epoch"])
        )


def _durable_trainer(destination, data, plan, arm, session, local_attempt, resume):
    """Pinned native trainer, changed IO only. Training hyperparameters remain frozen."""
    settings = plan["arms"][arm]["train_arguments"]
    base = controlled_trainer_class(destination, settings, data / "data.yaml")

    class DurableTrainer(base):
        def save_model(self):
            old_last, old_best = self.last, self.best
            require_space(
                local_attempt,
                512 * 1024**2
                + 4 * (old_last.stat().st_size if old_last.is_file() else 64 * 1024**2),
            )
            pending = (
                Path(local_attempt)
                / "pending"
                / ("epoch_" + str(self.epoch + 1) + "_" + stamp())
            )
            pending.mkdir(parents=True, exist_ok=False)
            self.last = pending / "last.pt"
            self.best = pending / "best.pt"
            self.save_period = (
                -1
            )  # IO policy only: args.save_period stays frozen; no periodic duplicate files.
            try:
                super().save_model()
            except BaseException:
                self.last, self.best = old_last, old_best
                raise
            if not self.best.is_file():
                self.best = old_best
            for file in (self.last, self.best):
                with file.open("rb") as stream:
                    os.fsync(stream.fileno())
                with zipfile.ZipFile(file) as z:
                    if z.testzip() is not None:
                        raise IntegrityError("Locally written checkpoint CRC failed.")
            exclusive_json(pending / "stopper.json", self.stopper.__dict__)
            verified_copy(self.csv, pending / "results.csv")
            exclusive_json(pending / "effective_args.json", vars(self.args))
            exclusive_json(pending / "gpu_memory.json", memory_statistics())
            payloads = {
                "last.pt": self.last,
                "best.pt": self.best,
                "stopper.json": pending / "stopper.json",
                "results.csv": pending / "results.csv",
                "effective_args.json": pending / "effective_args.json",
                "gpu_memory.json": pending / "gpu_memory.json",
            }
            if (Path(local_attempt) / "optimizer_effective.json").is_file():
                payloads["optimizer_effective.json"] = (
                    Path(local_attempt) / "optimizer_effective.json"
                )
            marker = seal_local(
                payloads,
                pending / "bundle",
                {
                    "arm": arm,
                    "attempt_id": Path(local_attempt).name,
                    "original_git_commit": plan["git_commit"],
                    "epoch": self.epoch + 1,
                    "plan_sha256": plan["plan_sha256"],
                    "kind": "epoch",
                    "training_stop_requested": bool(self.stop),
                    "native_resume": "EMA + FP16 optimizer; not bitwise uninterrupted-equivalent",
                },
            )
            # An upload/verification error propagates and STOPS further epochs. Local bytes survive.
            self.durable_local_marker = marker
            self.durable_remote_marker = publish_local(marker, session)

        def final_eval(self):
            # Native final_eval strips optimizer IN PLACE. Work on new copies, not sealed sources!
            old_last, old_best = self.last, self.best
            work = Path(local_attempt) / ("final_eval_" + stamp())
            work.mkdir()
            verified_copy(old_last, work / "last.pt")
            verified_copy(old_best, work / "best.pt")
            self.last, self.best = work / "last.pt", work / "best.pt"
            try:
                return super().final_eval()
            finally:
                self.last, self.best = old_last, old_best

    return DurableTrainer(
        overrides={
            **settings,
            "data": str(data / "data.yaml"),
            "model": str(resume or plan["initial_weights"]),
            "resume": str(resume) if resume else False,
            "project": str(destination.parent),
            "name": destination.name,
            "exist_ok": False,
        }
    )


def _completed_v2(session, plan, arm):
    finals = []
    for path in (Path(session) / "commits" / arm).glob("*.json"):
        record = validate_commit(path, session)
        if record["plan_sha256"] != plan["plan_sha256"] or record["arm"] != arm:
            raise IntegrityError("Foreign durable commit.")
        if (
            record.get("kind") == "final"
            and "validation_metrics.json" in record["files"]
        ):
            finals.append(path)
    return finals


def run_recovery(
    session,
    dataset,
    preflight,
    audit,
    local_root,
    *,
    code_revision,
    training_approval="",
    a2_approval="",
    inspector=None,
    trainer_factory=None,
    evaluator=None,
):
    """Only A2 then R1, after explicit hash-bound training AND resume/restart approval.

    C0/A1 cannot enter this training dispatcher, even if their files are missing.
    """
    if training_approval != "TRAIN A2 THEN R1 " + audit.get("audit_sha256", ""):
        raise PermissionError(
            "GPU training is disabled; explicit subsequent approval required."
        )
    block, plan, _ = validate_session(session, code_revision)
    if fingerprint({k: v for k, v in audit.items() if k != "audit_sha256"}) != audit[
        "audit_sha256"
    ] or audit.get("block") != str(block):
        raise IntegrityError("Audit is stale/modified/foreign.")
    if not audit.get("trusted_checkpoint_validation") and any(
        c["arm"] in ("P07-A2", "P07-R1") for c in audit["candidates"]
    ):
        raise IntegrityError(
            "Existing checkpoint candidates require explicit trusted CPU audit before any restart."
        )
    if audit.get("frozen_file_sha256") != file_digest(block / "frozen_plan.json"):
        raise IntegrityError("Frozen source changed after audit.")
    for arm in ("P07-C0", "P07-A1"):
        if not audit["arms"][arm]["completed_claims"]:
            raise IntegrityError(
                "Completed C0/A1 evidence required; never train them through recovery."
            )
    local_root = Path(local_root).resolve()
    if local_root.is_relative_to(block) or str(local_root).startswith(
        "/content/drive/"
    ):
        raise IntegrityError(
            "Local spool must be outside Drive and outside original block."
        )
    runtime = _check_preflight(session, plan, preflight, code_revision)
    load_block(block, dataset)
    results = {"P07-C0": "protected_not_retrained", "P07-A1": "protected_not_retrained"}
    with recovery_lease(block):
        for arm in ("P07-A2", "P07-R1"):
            if audit["arms"][arm].get("blocking_failures"):
                raise IntegrityError(
                    "Recorded OOM; no automatic resume or per-arm batch change. Review a new common block."
                )
            if _completed_v2(session, plan, arm):
                results[arm] = "already_complete"
                continue
            if audit["arms"][arm]["completed_claims"]:
                if not audit["arms"][arm]["verified_completed_attempts"]:
                    raise IntegrityError(
                        "Completed arm has missing artifacts; no retraining fallback."
                    )
                results[arm] = "already_complete"
                continue
            if any(
                c["arm"] == arm and c["status"] == "validation_unavailable"
                for c in audit["candidates"]
            ):
                raise IntegrityError(
                    "Checkpoint validation unavailable; fix CPU/runtime/read access, never infer restart from a technical failure."
                )
            candidates = [
                c
                for c in audit["candidates"]
                if c["arm"] == arm and c["status"] in ("resumable", "evaluation_only")
            ]
            chosen = max(
                candidates, key=lambda c: c["state"]["completed_epoch"], default=None
            )
            # Durable epoch commits can recover a previous upload-complete interrupted attempt.
            from .phase07_recovery import durable_candidates

            fresh = durable_candidates(Path(session), plan, arm, inspector=inspector)
            if any(c["status"] == "validation_unavailable" for c in fresh):
                raise IntegrityError(
                    "Durable checkpoint validation unavailable; no restart fallback."
                )
            candidates += [
                c for c in fresh if c["status"] in ("resumable", "evaluation_only")
            ]
            chosen = max(
                candidates, key=lambda c: c["state"]["completed_epoch"], default=None
            )
            if arm == "P07-A2":
                expected = (
                    (
                        "RESUME A2 FROM EPOCH "
                        + str(chosen["state"]["completed_epoch"])
                        if chosen
                        else "RESTART A2 FROM EPOCH 0"
                    )
                    + " "
                    + audit["audit_sha256"]
                )
                if a2_approval != expected:
                    raise PermissionError(
                        "Explicit selected-epoch/restart approval required: " + expected
                    )
            if (
                arm == "P07-R1"
                and not chosen
                and audit["arms"][arm]["last_logged_epoch"]
            ):
                raise IntegrityError(
                    "R1 has interrupted history without resumable state; separate restart approval required."
                )
            if arm == "P07-R1" and results.get("P07-A2") not in (
                "complete",
                "already_complete",
            ):
                raise IntegrityError("A2 must finish before R1.")
            local = (
                local_root
                / block.name
                / Path(session).name
                / arm
                / ("attempt_" + stamp())
            )
            local.mkdir(parents=True, exist_ok=False)
            status = {
                "arm": arm,
                "plan_sha256": plan["plan_sha256"],
                "original_git_commit": plan["git_commit"],
                "recovery_git_commit": code_revision,
                "runtime": runtime,
                "status": "initializing",
                "source": chosen["path"] if chosen else None,
                "restart_from_zero": chosen is None,
                "logged_epoch_before": audit["arms"][arm]["last_logged_epoch"],
            }
            event(local, remote=session, **status)
            resume = None
            state = None
            stopper = None
            if chosen:
                verify_file(chosen["path"], {k: chosen[k] for k in ("bytes", "sha256")})
                state = (inspector or inspect_trusted_checkpoint)(
                    chosen["path"], plan, arm
                )
                if state["completed_epoch"] != chosen["state"]["completed_epoch"]:
                    raise IntegrityError("Resume epoch changed.")
                proof = chosen["proof"]
                if file_digest(proof["marker"]) != proof["marker_sha256"]:
                    raise IntegrityError("Resume manifest changed after audit.")
                for field in ("best", "stopper"):
                    verify_file(proof[field], describe_file(proof[field]))
                if (
                    file_digest(proof["best"]) != proof["best_sha256"]
                    or file_digest(proof["stopper"]) != proof["stopper_sha256"]
                ):
                    raise IntegrityError("Resume companion state changed.")
                resume = local / "resume_input/last.pt"
                verified_copy(chosen["path"], resume)
                (local / "train/weights").mkdir(parents=True)
                verified_copy(proof["best"], local / "train/weights/best.pt")
                stopper = json.loads(Path(proof["stopper"]).read_text())
            started = time.monotonic()
            try:
                if chosen and chosen["status"] == "evaluation_only":
                    best = local / "train/weights/best.pt"
                    marker = Path(chosen["proof"]["marker"])
                    # Copy the already verified native state into a local v2 marker for final publication.
                    exclusive_json(local / "stopper.json", stopper)
                    _history(local / "results.csv", state)
                    local_marker = seal_local(
                        {
                            "last.pt": resume,
                            "best.pt": best,
                            "stopper.json": local / "stopper.json",
                            "results.csv": local / "results.csv",
                        },
                        local / "evaluation_bundle",
                        {
                            "arm": arm,
                            "epoch": state["completed_epoch"],
                            "plan_sha256": plan["plan_sha256"],
                            "kind": "epoch",
                        },
                    )
                else:
                    require_space(
                        local,
                        512 * 1024**2
                        + 4 * (chosen["bytes"] if chosen else 64 * 1024**2),
                    )
                    if trainer_factory is None:
                        import torch

                        torch.cuda.reset_peak_memory_stats()
                    trainer = (trainer_factory or _durable_trainer)(
                        local / "train",
                        Path(dataset),
                        plan,
                        arm,
                        Path(session),
                        local,
                        resume,
                    )
                    if state:
                        _history(trainer.csv, state)

                    def verify(t):
                        value = optimizer_snapshot(t)
                        verify_optimizer(value, plan)
                        exclusive_json(local / "optimizer_effective.json", value)
                        if stopper:
                            t.stopper.__dict__.update(stopper)

                    trainer.add_callback("on_pretrain_routine_end", verify)
                    event(local, remote=session, **{**status, "status": "training"})
                    trainer.train()
                    best = Path(trainer.best)
                    local_marker = trainer.durable_local_marker
                    del trainer
                    gc.collect()
                terminal = json.loads(Path(local_marker).read_text())
                if not (chosen and chosen["status"] == "evaluation_only"):
                    if terminal["epoch"] != plan["common"][
                        "epochs"
                    ] and not terminal.get("training_stop_requested"):
                        raise IntegrityError(
                            "Training returned without frozen completion/early-stop proof; no final commit."
                        )
                from .phase07_recovery import csv_epochs

                logged = csv_epochs(terminal["files"]["results.csv"]["source"])
                if (
                    not logged["consecutive"]
                    or logged["last_logged_epoch"] != terminal["epoch"]
                ):
                    raise IntegrityError(
                        "Final native history differs from sealed epoch; no final commit."
                    )
                output = local / "evaluation"
                output.mkdir()
                metrics = (evaluator or evaluate_arm)(
                    best,
                    Path(dataset),
                    json.loads((Path(dataset) / "dataset_manifest.json").read_text()),
                    output,
                    imgsz=plan["arms"][arm]["train_arguments"]["imgsz"],
                )
                metrics["recovery_execution"] = {
                    "elapsed_seconds_including_evaluation": time.monotonic() - started,
                    "memory": memory_statistics(),
                    "source_checkpoint": chosen["path"] if chosen else None,
                    "resume_start_completed_epoch": (
                        state["completed_epoch"] if state else 0
                    ),
                    "final_completed_epoch": terminal["epoch"],
                    "memory_scope": "This attempt including final validation/evaluation; CUDA peaks reset before training, not for evaluation-only recovery.",
                    "resumed": chosen is not None,
                }
                exclusive_json(output / "validation_metrics.json", metrics)
                base = json.loads(Path(local_marker).read_text())
                files = {n: e["source"] for n, e in base["files"].items()}
                files["validation_metrics.json"] = output / "validation_metrics.json"
                for path in output.rglob("*"):
                    if path.is_file() and path.name != "validation_metrics.json":
                        files[
                            "validation__"
                            + str(path.relative_to(output)).replace("/", "__")
                        ] = path
                for path in (local / "train").rglob("*"):
                    if path.is_file() and path.suffix not in (".pt", ".cache"):
                        files[
                            "training__"
                            + str(path.relative_to(local / "train")).replace("/", "__")
                        ] = path
                final = seal_local(
                    files,
                    local / "final_bundle",
                    {
                        "arm": arm,
                        "epoch": base["epoch"],
                        "plan_sha256": plan["plan_sha256"],
                        "kind": "final",
                        "original_git_commit": plan["git_commit"],
                        "recovery_git_commit": code_revision,
                        "runtime": runtime,
                    },
                )
                final_remote = publish_local(final, session)
                event(
                    local,
                    remote=session,
                    **{
                        **status,
                        "status": "complete",
                        "remote_commit": str(final_remote),
                    },
                )
                results[arm] = "complete"
            except BaseException as exc:
                # Status remains locally recoverable even if Drive is unavailable/full.
                try:
                    event(
                        local,
                        remote=session,
                        **{
                            **status,
                            "status": "interrupted_or_failed",
                            "error": f"{type(exc).__name__}: {exc}",
                        },
                    )
                except (OSError, ValueError):
                    pass  # retain original ENOSPC/disconnect exception
                raise
    return results
