"""Read-only Phase 07 audit and explicit, provenance-preserving recovery migration.

No GPU use, deserialization, lock removal, source write or training by default.
"""

from datetime import datetime, timezone
import csv
import json
import math
import os
from pathlib import Path
import socket
import subprocess
import sys
import zipfile

from src.data.audit import file_digest
from .checkpoint_store import (
    IntegrityError,
    describe_file,
    verify_file,
    exclusive_json,
    stamp,
)
from .phase07_plan import validate_plan, fingerprint, ARMS

LEGACY_REVISION = "78cc680e8e7fb87e4692e91ba73f71846dfd921d"
MUTABLE_ARMS = ("P07-A2", "P07-R1")


def read_json(path):
    try:
        value = json.loads(Path(path).read_text())
        if not isinstance(value, dict):
            raise IntegrityError("Expected a JSON mapping.")
        return value, None
    except (OSError, ValueError) as exc:
        return None, f"{type(exc).__name__}: {exc}"


def csv_epochs(path):
    with Path(path).open() as stream:
        rows = list(csv.DictReader(stream))
    values = [int(float(r["epoch"])) for r in rows]
    return {
        "rows": len(rows),
        "last_logged_epoch": max(values, default=0),
        "consecutive": values == list(range(1, len(values) + 1)),
    }


def inspect_trusted_checkpoint(path, plan, arm):
    """Explicit CPU-only unpickling of operator-trusted local checkpoints, never arbitrary uploads.

    A native EMA/FP16-optimizer resume is not bitwise equivalent to uninterrupted
    training. A CSV epoch or a directory name alone never establishes recoverability.
    """
    import torch

    try:
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise IntegrityError("Checkpoint ZIP CRC failure.")
    except zipfile.BadZipFile as exc:
        raise IntegrityError("Corrupt native checkpoint ZIP.") from exc
    checkpoint = torch.load(path, map_location="cpu", weights_only=False)
    if not isinstance(checkpoint, dict):
        raise IntegrityError("Checkpoint must be a native state mapping.")
    epoch = checkpoint.get("epoch")
    if type(epoch) is not int or epoch < 0:
        raise IntegrityError(
            "Inference-only/stripped or missing native epoch; cannot resume."
        )
    if epoch + 1 > plan["common"]["epochs"]:
        raise IntegrityError("Checkpoint exceeds frozen epochs.")
    if checkpoint.get("version") != "8.3.228":
        raise IntegrityError("Native checkpoint version mismatch.")
    args = checkpoint.get("train_args", {})
    for key, value in plan["arms"][arm]["train_arguments"].items():
        if key in ("resume", "exist_ok", "mode"):
            continue
        if args.get(key) != value:
            raise IntegrityError(f"Checkpoint argument differs from frozen plan: {key}")
    optimizer = checkpoint.get("optimizer")
    if (
        not isinstance(optimizer, dict)
        or not optimizer.get("state")
        or len(optimizer.get("param_groups", [])) != 3
    ):
        raise IntegrityError("Missing optimizer state; not a resumable checkpoint.")
    if (
        checkpoint.get("ema") is None
        or not isinstance(checkpoint.get("scaler"), dict)
        or checkpoint.get("updates") is None
    ):
        raise IntegrityError("Missing EMA/scaler/update state.")
    if not isinstance(
        checkpoint.get("best_fitness"), (int, float)
    ) or not math.isfinite(checkpoint["best_fitness"]):
        raise IntegrityError("Missing/invalid best fitness.")
    history = checkpoint.get("train_results", {})
    if not isinstance(history, dict) or list(history.get("epoch", [])) != list(
        range(1, epoch + 2)
    ):
        raise IntegrityError(
            "Native training history incomplete; do not invent lost epochs."
        )
    if any(len(v) != epoch + 1 for v in history.values()):
        raise IntegrityError("Native history column lengths disagree.")
    expected = plan["common"]
    decay = (
        expected["weight_decay"]
        * expected["batch"]
        * plan["nominal_accumulation"]
        / expected["nbs"]
    )
    for group, d in zip(optimizer["param_groups"], (0.0, decay, 0.0)):
        if (
            group.get("initial_lr") != expected["lr0"]
            or list(group.get("betas", [])) != [expected["momentum"], 0.999]
            or group.get("weight_decay") != d
            or group.get("eps") != 1e-8
        ):
            raise IntegrityError(
                "Checkpoint optimizer differs from frozen AdamW groups."
            )
    return {
        "completed_epoch": epoch + 1,
        "next_epoch": epoch + 2,
        "history": history,
        "history_columns": list(history),
        "best_fitness": checkpoint["best_fitness"],
        "training_finished": epoch + 1 == plan["common"]["epochs"],
    }


def process_evidence():
    """Local evidence only. Other Colab VMs cannot be ruled out without operator attestation."""
    own = os.getpid()
    processes = []
    frames = []
    proc = Path("/proc")
    if not proc.exists():
        return {
            "clear": False,
            "reason": "Linux process inspection unavailable",
            "scope": "local host only",
        }
    for pid in proc.iterdir():
        if not pid.name.isdigit() or int(pid.name) == own:
            continue
        try:
            command = (
                (pid / "cmdline")
                .read_bytes()
                .replace(b"\0", b" ")
                .decode(errors="replace")
            )
            if any(
                token in command
                for token in (
                    "ipykernel_launcher",
                    "torchrun",
                    "ultralytics/engine/trainer",
                    "train.py",
                )
            ):
                processes.append({"pid": int(pid.name), "command": command[:240]})
        except OSError:
            continue
    for ident, frame in sys._current_frames().items():
        while frame:
            filename = frame.f_code.co_filename.replace("\\", "/")
            if "ultralytics/" in filename and frame.f_code.co_name in (
                "train",
                "_do_train",
            ):
                frames.append({"thread": ident, "function": frame.f_code.co_name})
                break
            frame = frame.f_back
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode:
            gpu_ok = False
            gpu = []
        else:
            gpu = [
                int(x.strip())
                for x in result.stdout.splitlines()
                if x.strip().isdigit() and int(x.strip()) != own
            ]
            gpu_ok = True
    except FileNotFoundError:
        gpu_ok = not list(Path("/dev").glob("nvidia*"))
        gpu = []
    except (OSError, subprocess.TimeoutExpired):
        gpu_ok = False
        gpu = []
    return {
        "clear": not processes and not frames and gpu_ok and not gpu,
        "host": socket.gethostname(),
        "pid": own,
        "other_training_processes": processes,
        "training_frames": frames,
        "other_gpu_pids": gpu,
        "gpu_probe_known": gpu_ok,
        "scope": "local host only; active sessions on other machines require explicit operator verification",
        "checked_utc": datetime.now(timezone.utc).isoformat(),
    }


def _legacy_proof(checkpoint, inventory, plan, arm):
    """Find a matching sealed hash, even when the snapshot's own .pt copy is missing."""
    digest = file_digest(checkpoint)
    for marker in inventory:
        if marker.name != "complete.json":
            continue
        data, error = read_json(marker)
        if (
            error
            or data.get("plan_sha256") != plan["plan_sha256"]
            or data.get("arm") != arm
        ):
            continue
        files = data.get("files", {})
        if files.get("last.pt") != digest:
            continue
        try:
            stopper = marker.parent / "stopper.json"
            verify_file(stopper, describe_file(stopper))
            if file_digest(stopper) != files.get("stopper.json"):
                continue
            best_candidates = [
                p
                for p in inventory
                if p.suffix == ".pt" and file_digest(p) == files.get("best.pt")
            ]
            if not best_candidates:
                continue
            return {
                "marker": str(marker),
                "marker_sha256": file_digest(marker),
                "epoch": data["epoch"],
                "stopper": str(stopper),
                "stopper_sha256": file_digest(stopper),
                "best": str(best_candidates[0]),
                "best_sha256": files["best.pt"],
                "training_stop_requested": bool(
                    data.get("training_stop_requested", False)
                ),
            }
        except (OSError, ValueError, KeyError):
            continue
    return None


def audit_block(
    block,
    *,
    extra_roots=(),
    candidate_files=(),
    trusted_checkpoints=False,
    inspector=None,
    progress=None,
):
    """No files created. Hash all regular files; explicitly report unreadable/incomplete evidence."""
    block = Path(block).resolve()
    plan, error = read_json(block / "frozen_plan.json")
    report = {
        "block": str(block),
        "read_only": True,
        "files": [],
        "issues": [],
        "locks": [],
        "arms": {},
        "candidates": [],
        "processes": None,
        "plan_valid": False,
        "trusted_checkpoint_validation": trusted_checkpoints,
    }
    try:
        if error:
            raise IntegrityError(error)
        validate_plan(plan)
        report.update(
            plan_valid=True,
            plan_sha256=plan["plan_sha256"],
            frozen_file_sha256=file_digest(block / "frozen_plan.json"),
            original_git_commit=plan["git_commit"],
        )
    except (OSError, ValueError, KeyError) as exc:
        report["issues"].append(str(exc))
        plan = None
    inventory = []
    roots = [block, *map(lambda p: Path(p).resolve(), (*extra_roots, *candidate_files))]
    seen = set()
    for root in roots:
        if not root.exists():
            report["issues"].append(f"Optional search root unavailable: {root}")
            continue
        walk = (
            [(str(root.parent), [], [root.name])]
            if root.is_file()
            else os.walk(root, followlinks=False)
        )
        for directory, dirs, names in walk:
            dirs[:] = [d for d in dirs if not (Path(directory) / d).is_symlink()]
            for name in names:
                path = Path(directory) / name
                if path in seen:
                    continue
                seen.add(path)
                try:
                    info = describe_file(path)
                    inventory.append(path)
                    report["files"].append({"path": str(path), **info})
                    if name == "active.lock":
                        report["locks"].append({"path": str(path), **info})
                    if progress and len(inventory) % 20 == 0:
                        progress(f"Audit: {len(inventory)} files hashed")
                except (OSError, ValueError) as exc:
                    report["issues"].append(f"{path}: {exc}")
    for marker in [p for p in inventory if p.name == "complete.json"]:
        data, error = read_json(marker)
        if error:
            report["issues"].append(f"{marker}: {error}")
            continue
        for name, digest in data.get("files", {}).items():
            path = marker.parent / name
            if Path(name).name != name:
                report["issues"].append(f"Unsafe manifest entry: {marker}")
                continue
            try:
                if describe_file(path)["sha256"] != digest:
                    raise IntegrityError("Bad SHA256")
            except (OSError, ValueError) as exc:
                report["issues"].append(f"Incomplete snapshot {path}: {exc}")
    file_info = {
        entry["path"]: {k: entry[k] for k in ("bytes", "sha256")}
        for entry in report["files"]
    }
    if plan:
        for arm in ARMS:
            # Local extras must be explicitly rooted under this block name AND arm.
            owned = [
                p
                for p in inventory
                if (
                    p.is_relative_to(block / arm)
                    or block.name in p.parts
                    and arm in p.parts
                )
            ]
            # Unassigned local files may join ONLY via an exact sealed payload hash.
            # Native args/state are still checked before any resume certification.
            linked = set()
            for marker in [p for p in owned if p.name == "complete.json"]:
                value, error = read_json(marker)
                if (
                    not error
                    and value.get("plan_sha256") == plan["plan_sha256"]
                    and value.get("arm") == arm
                ):
                    linked.update(
                        d
                        for n, d in value.get("files", {}).items()
                        if n in ("last.pt", "best.pt")
                    )
            owned += [
                p
                for p in inventory
                if p not in owned
                and p.suffix == ".pt"
                and file_info[str(p)]["sha256"] in linked
            ]
            statuses = []
            logs = []
            failures = []
            events = []
            for path in owned:
                if (
                    "events" in path.parts
                    and path.suffix == ".json"
                    or path.name == "attempt_status.json"
                ):
                    event, error = read_json(path)
                    if event is not None and "events" in path.parts:
                        events.append({"path": str(path), **event})
                    message = str((event or {}).get("error", "")).lower()
                    if "outofmemoryerror" in message or "out of memory" in message:
                        failures.append({"path": str(path), "error": message})
                if path.name == "attempt_status.json":
                    value, err = read_json(path)
                    if not err:
                        statuses.append({"path": str(path), **value})
                    else:
                        report["issues"].append(f"{path}: {err}")
                if path.name == "results.csv":
                    try:
                        logs.append({"path": str(path), **csv_epochs(path)})
                    except (OSError, ValueError, KeyError) as exc:
                        report["issues"].append(f"{path}: {exc}")
            completed = [s for s in statuses if s.get("status") == "complete"]
            verified = []
            for status in completed:
                best = Path(status["path"]).parent / "best.pt"
                metrics = best.parent / "validation_metrics.json"
                if (
                    best.is_file()
                    and describe_file(best)["sha256"] == status.get("best_sha256")
                    and metrics.is_file()
                ):
                    value, error = read_json(metrics)
                    if not error:
                        verified.append(status["path"])
                if status["path"] not in verified:
                    report["issues"].append(
                        f"Completed attempt missing verified final best/metrics: {status['path']} — protected, never retrain automatically."
                    )
            report["arms"][arm] = {
                "completed_claims": len(completed),
                "verified_completed_attempts": verified,
                "blocking_failures": failures,
                "recovery_events": events,
                "policy": (
                    "protected_never_retrain"
                    if arm in ("P07-C0", "P07-A1")
                    else "explicit_recovery_only"
                ),
                "last_logged_epoch": max(
                    (v["last_logged_epoch"] for v in logs), default=0
                ),
                "logs": logs,
                "checkpoint_files": len([p for p in owned if p.suffix == ".pt"]),
                "disposition": (
                    "completed_protected" if completed else "not_certified_complete"
                ),
            }
            for path in [p for p in owned if p.suffix == ".pt"]:
                item = {
                    "arm": arm,
                    "path": str(path),
                    **file_info[str(path)],
                    "status": "unverified_not_deserialized",
                }
                if trusted_checkpoints and arm in MUTABLE_ARMS:
                    try:
                        state = (inspector or inspect_trusted_checkpoint)(
                            path, plan, arm
                        )
                        proof = _legacy_proof(path, owned, plan, arm)
                        if not proof or proof["epoch"] != state["completed_epoch"]:
                            raise IntegrityError(
                                "Missing exact-hash-linked best/stopper state; cannot certify resume."
                            )
                        check_stopper(proof, state, plan)
                        item.update(
                            status=(
                                "evaluation_only"
                                if state.get("training_finished")
                                or proof.get("training_stop_requested")
                                else "resumable"
                            ),
                            state=state,
                            proof=proof,
                        )
                    except Exception as exc:
                        item.update(
                            status=(
                                "validation_unavailable"
                                if isinstance(exc, (ImportError, MemoryError, OSError))
                                else "not_resumable"
                            ),
                            reason=f"{type(exc).__name__}: {exc}",
                        )
                report["candidates"].append(item)
    if plan:
        for arm in MUTABLE_ARMS:
            try:
                report["candidates"] += durable_candidates(
                    block,
                    plan,
                    arm,
                    inspector=inspector,
                    trusted=trusted_checkpoints,
                    extra_roots=extra_roots,
                )
            except (OSError, ValueError, KeyError) as exc:
                report["issues"].append(f"Durable {arm}: {exc}")
    report["processes"] = process_evidence()
    report["audit_sha256"] = fingerprint(report)
    return report


def audit_all(root, **kwargs):
    return {
        "read_only": True,
        "blocks": [
            audit_block(p, **kwargs)
            for p in sorted(Path(root).glob("run_phase07_*"))
            if p.is_dir()
        ],
    }


def save_audit(report, output):
    """Explicit export to NEW output directory, never to an old attempt/report path."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    exclusive_json(output / "recovery_audit.json", report)
    blocks = report.get("blocks", [report])
    lines = [
        "# Phase 07 read-only recovery audit",
        "Logs are not checkpoint proof; no training or lock changes were performed.",
    ]
    for block in blocks:
        lines.append(f"## {block['block']}")
        for arm, state in block["arms"].items():
            lines.append(
                f"- {arm}: logged={state['last_logged_epoch']}; .pt={state['checkpoint_files']}; completed claims={state['completed_claims']}; verified completed={len(state['verified_completed_attempts'])}"
            )
        lines.append(f"Issues: {len(block['issues'])}; locks: {len(block['locks'])}")
    (output / "recovery_audit.md").write_text("\n\n".join(lines) + "\n")
    return output


def archive_stale_locks(report, *, approval, other_sessions_stopped=False):
    """Explicit archival (never deletion), after fresh local process checks + global attestation."""
    unsigned = {k: v for k, v in report.items() if k != "audit_sha256"}
    if fingerprint(unsigned) != report["audit_sha256"]:
        raise IntegrityError("Audit was modified.")
    if (
        approval != "ARCHIVE LOCKS " + report["audit_sha256"]
        or not other_sessions_stopped
    ):
        raise PermissionError(
            "Explicit hash-bound approval and verification of ALL other Colab sessions are required."
        )
    if not process_evidence()["clear"]:
        raise RuntimeError(
            "Local training/GPU activity is present or unknown; no locks changed."
        )
    block = Path(report["block"])
    archived = []
    # Validate ALL locks before changing any; never clear unrelated/new locks.
    for lock in report["locks"]:
        if not Path(lock["path"]).resolve().is_relative_to(block):
            raise IntegrityError("Lock outside selected block.")
        verify_file(lock["path"], {k: lock[k] for k in ("bytes", "sha256")})
    for lock in report["locks"]:
        path = Path(lock["path"])
        if not path.is_relative_to(block):
            raise IntegrityError("Lock outside selected block.")
        target = block / "recovery_lock_archive" / stamp() / path.relative_to(block)
        target.parent.mkdir(parents=True, exist_ok=False)
        verify_file(path, {k: lock[k] for k in ("bytes", "sha256")})
        os.rename(path, target)
        verify_file(target, {k: lock[k] for k in ("bytes", "sha256")})
        archived.append(
            {"original": str(path), "archived": str(target), "sha256": lock["sha256"]}
        )
    exclusive_json(
        block / "recovery_lock_archive" / ("approval_" + stamp() + ".json"),
        {
            "audit_sha256": report["audit_sha256"],
            "processes": process_evidence(),
            "locks": archived,
            "other_sessions_stopped": True,
        },
    )
    return archived


def create_session(block, audit, *, code_revision, approval):
    """Storage-only v1->v2 transition. Original frozen bytes/hash/Git identity never change."""
    block = Path(block).resolve()
    plan = validate_plan(json.loads((block / "frozen_plan.json").read_text()))
    if plan["git_commit"] not in (LEGACY_REVISION, code_revision):
        raise IntegrityError(
            "Unsupported legacy code revision; no generic mismatch bypass."
        )
    if (
        audit.get("block") != str(block)
        or not audit.get("plan_valid")
        or audit.get("frozen_file_sha256") != file_digest(block / "frozen_plan.json")
    ):
        raise IntegrityError("Audit does not match frozen source.")
    if fingerprint(
        {k: v for k, v in audit.items() if k != "audit_sha256"}
    ) != audit.get("audit_sha256"):
        raise IntegrityError("Modified audit.")
    if approval != "MIGRATE STORAGE " + audit["audit_sha256"]:
        raise PermissionError("Storage migration needs explicit approval.")
    session = block / "recovery_sessions" / ("recovery_" + stamp())
    session.mkdir(parents=True, exist_ok=False)
    transition = {
        "schema_version": 2,
        "original_plan_sha256": plan["plan_sha256"],
        "original_frozen_file_sha256": file_digest(block / "frozen_plan.json"),
        "original_git_commit": plan["git_commit"],
        "recovery_git_commit": code_revision,
        "audit_sha256": audit["audit_sha256"],
        "training_signature": fingerprint(
            {
                "arms": plan["arms"],
                "common": plan["common"],
                "evaluation": plan["evaluation"],
                "data": plan["train_val_identity_sha256"],
                "initial": plan["baseline_hashes"]["initial_weights"],
            }
        ),
        "changes": [
            "local-first unique checkpoint files",
            "verified content-addressed upload",
            "append-only events",
            "no periodic Drive duplicates",
        ],
        "unchanged": [
            "optimizer/LR/scheduler/decay",
            "batch/seed/augmentation/imgsz",
            "source splits",
            "checkpoint selection",
            "original plan/Git/hash",
        ],
        "training_authorized": False,
    }
    exclusive_json(session / "transition.json", transition)
    return session


def validate_session(session, code_revision):
    session = Path(session).resolve()
    block = session.parent.parent
    if session.parent.name != "recovery_sessions":
        raise IntegrityError("Session must be under original block/recovery_sessions.")
    transition = json.loads((session / "transition.json").read_text())
    plan = validate_plan(json.loads((block / "frozen_plan.json").read_text()))
    if (
        transition["recovery_git_commit"] != code_revision
        or transition["original_plan_sha256"] != plan["plan_sha256"]
        or transition["original_frozen_file_sha256"]
        != file_digest(block / "frozen_plan.json")
    ):
        raise IntegrityError("Recovery/original code or frozen identity changed.")
    signature = fingerprint(
        {
            "arms": plan["arms"],
            "common": plan["common"],
            "evaluation": plan["evaluation"],
            "data": plan["train_val_identity_sha256"],
            "initial": plan["baseline_hashes"]["initial_weights"],
        }
    )
    if signature != transition["training_signature"]:
        raise IntegrityError("Scientific parameters changed.")
    return block, plan, transition


def check_stopper(proof, state, plan):
    stopper = json.loads(Path(proof["stopper"]).read_text())
    if (
        stopper.get("patience") != plan["common"]["patience"]
        or not isinstance(stopper.get("best_epoch"), int)
        or not 0 <= stopper["best_epoch"] <= state["completed_epoch"]
    ):
        raise IntegrityError("Early-stopper epoch/patience inconsistent.")
    if stopper.get("best_fitness") != state["best_fitness"]:
        raise IntegrityError("Early-stopper fitness differs from native checkpoint.")


def durable_candidates(
    root, plan, arm, *, inspector=None, trusted=True, extra_roots=()
):
    """Read v2 local and remote manifests, including an upload interrupted before commit.

    No filename epoch inference, no cross-block reuse, no unpickling by default audit.
    Invalid markers explicitly appear as rejected candidates instead of disappearing.
    """
    from .checkpoint_store import validate_commit

    root = Path(root).resolve()
    block = root.parent.parent if root.parent.name == "recovery_sessions" else root
    markers = list(root.rglob("complete.local.json")) + list(
        root.glob("commits/" + arm + "/*.json")
    )
    if root == block:
        markers += list(root.glob("recovery_sessions/*/commits/" + arm + "/*.json"))
    for extra in extra_roots:
        markers += [
            p
            for p in Path(extra).rglob("complete.local.json")
            if block.name in p.parts and arm in p.parts
        ]
    output = []
    for marker in sorted(set(markers)):
        item = {"arm": arm, "path": str(marker), "status": "not_resumable"}
        try:
            if marker.name == "complete.local.json":
                record = json.loads(marker.read_text())
                if record.get("arm") != arm:
                    continue
                if record.get("schema_version") != 2:
                    raise IntegrityError("Unknown local schema.")
                refs = record["files"]
                paths = {n: Path(v["source"]) for n, v in refs.items()}
            else:
                session = marker.parent.parent.parent
                record = validate_commit(marker, session)
                refs = record["files"]
                paths = {n: session / v["object"] for n, v in refs.items()}
            if (
                record.get("arm") != arm
                or record.get("plan_sha256") != plan["plan_sha256"]
            ):
                raise IntegrityError("Foreign durable plan/arm.")
            if (
                not {"last.pt", "best.pt", "stopper.json", "results.csv"}
                <= paths.keys()
            ):
                raise IntegrityError("Incomplete local marker.")
            for name, path in paths.items():
                verify_file(path, {k: refs[name][k] for k in ("bytes", "sha256")})
            item.update(
                path=str(paths["last.pt"]),
                **describe_file(paths["last.pt"]),
                status="unverified_not_deserialized",
                marker=str(marker),
            )
            proof = {
                "marker": str(marker),
                "marker_sha256": file_digest(marker),
                "epoch": record["epoch"],
                "best": str(paths["best.pt"]),
                "best_sha256": refs["best.pt"]["sha256"],
                "stopper": str(paths["stopper.json"]),
                "stopper_sha256": refs["stopper.json"]["sha256"],
            }
            if trusted:
                state = (inspector or inspect_trusted_checkpoint)(
                    paths["last.pt"], plan, arm
                )
                if state["completed_epoch"] != record["epoch"]:
                    raise IntegrityError("Native epoch differs from manifest.")
                check_stopper(proof, state, plan)
                item.update(
                    state=state,
                    proof=proof,
                    status=(
                        "evaluation_only"
                        if record.get("kind") == "final"
                        or state.get("training_finished")
                        or record.get("training_stop_requested")
                        else "resumable"
                    ),
                )
        except Exception as exc:
            item.update(
                status=(
                    "validation_unavailable"
                    if isinstance(exc, (ImportError, MemoryError, OSError))
                    else "not_resumable"
                ),
                reason=f"{type(exc).__name__}: {exc}",
            )
        output.append(item)
    return output


def discover_local_checkpoints(root, *, exclude_roots=()):
    """Hash even unassigned local .pt files; never infer their arm from epoch/filename.

    Explicit excludes prevent following the mounted Drive during local rescue.
    Unknown ownership is evidence for manual provenance review, never a resume grant.
    """
    root = Path(root).resolve()
    excluded = [Path(p).resolve() for p in exclude_roots]
    result = []
    if any(root.is_relative_to(p) for p in excluded):
        return result
    if not root.exists():
        return result
    for directory, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [
            d
            for d in dirs
            if not (Path(directory) / d).is_symlink()
            and not any(
                (Path(directory) / d).resolve().is_relative_to(p) for p in excluded
            )
        ]
        for name in names:
            if not name.endswith(".pt"):
                continue
            path = Path(directory) / name
            try:
                result.append(
                    {
                        "path": str(path),
                        "ownership": "not_inferred",
                        **describe_file(path),
                    }
                )
            except (OSError, ValueError) as exc:
                result.append({"path": str(path), "error": str(exc)})
    return result
