"""Append-only local-first checkpoints and verified content-addressed Drive publication.

Never deletes an old file or replaces an existing object/manifest. Failed transfers
leave local sources and partial uploads for audit. Read-back verifies filesystem
acknowledgement; an ephemeral Colab VM still cannot guarantee cloud persistence.
"""

from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import uuid

from src.data.audit import file_digest


class IntegrityError(ValueError):
    pass


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_") + uuid.uuid4().hex


def describe_file(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise IntegrityError(f"Not a regular file: {path}")
    before = path.stat()
    digest = file_digest(path)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise IntegrityError("Source changed while hashing.")
    return {"bytes": after.st_size, "sha256": digest}


def verify_file(path, expected):
    actual = describe_file(path)
    if actual != expected:
        raise IntegrityError(f"Size/SHA256 verification failed: {path}")
    return actual


def require_space(directory, needed, reserve=64 * 1024**2):
    """Best-effort filesystem free-space gate; Drive quota can still fail during write."""
    directory = Path(directory)
    while not directory.exists():
        directory = directory.parent
    if shutil.disk_usage(directory).free < needed + reserve:
        raise OSError(
            28, "Insufficient free space; existing files retained", str(directory)
        )


def exclusive_json(path, value):
    """Exclusive create; a torn marker is invalid, never repaired/overwritten automatically."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()
    require_space(path.parent, len(payload))
    with path.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    verify_file(
        path, {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
    )
    return path


def verified_copy(source, destination, *, expected=None):
    """Exclusive objects are invisible to consumers until a verified commit references them.

    A torn object remains for audit and blocks reuse. Never overwrite it; use a new
    explicitly approved recovery session if the previous store cannot be repaired.
    """
    source, destination = Path(source), Path(destination)
    expected = expected or describe_file(source)
    if expected["bytes"] <= 0:
        raise IntegrityError("Empty checkpoint/artifact cannot be committed.")
    verify_file(source, expected)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        verify_file(destination, expected)
        return expected
    require_space(destination.parent, expected["bytes"])
    with source.open("rb") as src, destination.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=1024 * 1024)
        dst.flush()
        os.fsync(dst.fileno())
    verify_file(source, expected)
    verify_file(destination, expected)
    return expected


def seal_local(files, directory, metadata):
    """Sources must already be closed, unique local files. CSV/JSON snapshots must be immutable too."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    entries = {
        name: {"source": str(Path(source).resolve()), **describe_file(source)}
        for name, source in files.items()
    }
    if not {"last.pt", "best.pt", "stopper.json", "results.csv"} <= entries.keys():
        raise IntegrityError("Incomplete local training state.")
    if any(e["bytes"] <= 0 for e in entries.values()):
        raise IntegrityError("Empty local artifact.")
    record = {
        "schema_version": 2,
        **metadata,
        "files": entries,
        "local_only_until_published": True,
    }
    validate_record(record)
    exclusive_json(directory / "complete.local.json", record)
    return directory / "complete.local.json"


def validate_record(record):
    """Validate identities and filenames before any payload writes or complete claims."""
    if not isinstance(record, dict) or record.get("schema_version") != 2:
        raise IntegrityError("Unknown checkpoint manifest schema.")
    if record.get("arm") not in ("P07-A2", "P07-R1") or record.get("kind") not in (
        "epoch",
        "final",
    ):
        raise IntegrityError("Invalid recovery arm/kind.")
    if type(record.get("epoch")) is not int or record["epoch"] < 1:
        raise IntegrityError("Invalid manifest epoch.")
    if (
        not isinstance(record.get("files"), dict)
        or not {"last.pt", "best.pt", "stopper.json", "results.csv"}
        <= record["files"].keys()
    ):
        raise IntegrityError("Incomplete checkpoint manifest.")
    for name, entry in record["files"].items():
        if not name or Path(name).name != name or "\\" in name:
            raise IntegrityError("Unsafe artifact name.")
        if (
            not isinstance(entry, dict)
            or type(entry.get("bytes")) is not int
            or entry["bytes"] <= 0
            or not re.fullmatch("[0-9a-f]{64}", str(entry.get("sha256", "")))
        ):
            raise IntegrityError("Invalid artifact size/SHA256.")
    return record


def publish_local(local_marker, remote_session):
    """Content-addressed objects deduplicate last/best/unchanged files; no retention deletion.

    Local marker and every source survive ENOSPC, disconnect, bad read-back or a
    half-written marker. A failed operation MUST stop training, not continue epochs.
    """
    local_marker = Path(local_marker)
    record = validate_record(json.loads(local_marker.read_text()))
    remote = Path(remote_session)
    if record.get("schema_version") != 2:
        raise IntegrityError("Unknown local checkpoint schema.")
    objects = {}
    for name, entry in record["files"].items():
        if Path(name).name != name:
            raise IntegrityError("Unsafe artifact name.")
        expected = {k: entry[k] for k in ("bytes", "sha256")}
        target = remote / "objects" / entry["sha256"]
        verified_copy(entry["source"], target, expected=expected)
        objects[name] = {**expected, "object": str(target.relative_to(remote))}
    # Re-read every payload immediately before committing the remote marker.
    for entry in objects.values():
        verify_file(
            remote / entry["object"], {k: entry[k] for k in ("bytes", "sha256")}
        )
    public = {
        k: v
        for k, v in record.items()
        if k not in ("files", "local_only_until_published")
    }
    public["files"] = objects
    public["local_marker_sha256"] = file_digest(local_marker)
    marker = (
        remote
        / "commits"
        / record["arm"]
        / (f"epoch_{record['epoch']:04d}_" + stamp() + ".json")
    )
    exclusive_json(marker, public)
    validate_commit(marker, remote)
    return marker


def validate_commit(marker, session):
    marker, session = Path(marker).resolve(), Path(session).resolve()
    if not marker.is_relative_to(session / "commits"):
        raise IntegrityError("Commit outside recovery session.")
    record = validate_record(json.loads(marker.read_text()))
    for entry in record["files"].values():
        if entry.get("object") != "objects/" + entry["sha256"]:
            raise IntegrityError("Non-content-addressed object reference.")
        path = (session / entry["object"]).resolve()
        if not path.is_relative_to(session / "objects"):
            raise IntegrityError("Object escapes store.")
        verify_file(path, {k: entry[k] for k in ("bytes", "sha256")})
    return record


def materialize_commit(marker, session, destination):
    record = validate_commit(marker, session)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    for name, entry in record["files"].items():
        verified_copy(
            Path(session) / entry["object"],
            destination / name,
            expected={k: entry[k] for k in ("bytes", "sha256")},
        )
    return destination, record
