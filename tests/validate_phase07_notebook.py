"""Execute Notebook 07 top-to-bottom on CPU: read-only, trusted fixture, missing block.

No GPU/model, real checkpoints, training, lock changes, or network installation.
"""

import json
from pathlib import Path
import sys
import tempfile
import nbformat
from nbclient.exceptions import CellExecutionError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_phase07 import make_phase07_baseline
from src.training.phase07_plan import prepare_phase07
from src.training.phase07_recovery import LEGACY_REVISION
from src.data.audit import file_digest
from validate_notebook import execute


def validate():
    source = nbformat.read(
        ROOT / "notebooks/07_hit_uav_controlled_training.ipynb", as_version=4
    )
    nbformat.validate(source)
    assert all(
        not c.get("outputs") and c.get("execution_count") is None
        for c in source.cells
        if c.cell_type == "code"
    )
    out = ROOT / "outputs/validation/phase07"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        baseline, archive = make_phase07_baseline(root)
        block, status = prepare_phase07(
            baseline,
            archive,
            root / "blocks",
            root / "work",
            git_commit=LEGACY_REVISION,
            batch=4,
        )
        (block / "active.lock").write_text("SYNTHETIC stale lock; do not clear")
        for mode in ("read_only_default", "trusted_cpu_empty", "missing_block"):
            nb = nbformat.reads(nbformat.writes(source), as_version=4)
            target = root / "absent" if mode == "missing_block" else block
            env = nbformat.v4.new_code_cell(f"""import os,sys
os.environ['THERMA_CODE_ROOT']={str(ROOT)!r}
os.environ['THERMA_PHASE07_OUTPUT']={str(root/'blocks')!r}
os.environ['THERMA_PHASE07_BLOCK']={str(target)!r}
os.environ['THERMA_PHASE07_HIT_ZIP']={str(archive)!r}
os.environ['THERMA_PHASE07_WORK']={str(root/'work')!r}
os.environ['THERMA_PHASE07_SPOOL']={str(root/'spool')!r}
os.environ['THERMA_PHASE07_LOCAL_DISCOVERY']={str(root/'spool')!r}
os.environ.pop('THERMA_PHASE07_RECOVERY_SESSION',None)
sys.path.insert(0,{str(ROOT/'tests')!r})""")
            nb.cells.insert(0, env)
            if mode == "trusted_cpu_empty":
                for c in nb.cells:
                    if c.cell_type == "code" and c.source.startswith(
                        "if TRUSTED_CHECKPOINTS:"
                    ):
                        c.source = c.source.replace(
                            "TRUSTED_CHECKPOINTS=False", "TRUSTED_CHECKPOINTS=True", 1
                        )
            nb.cells.append(
                nbformat.v4.new_code_cell(f"""assert ENABLE_TRAINING is False
assert RUN_GPU_PREFLIGHT is False and ARCHIVE_LOCKS is False and MIGRATE_STORAGE is False
assert AUDIT['read_only'] and not RECOVERY_SESSION
assert AUDIT['plan_valid'] is {mode!='missing_block'!r}
print('SYNTHETIC_READ_ONLY_RECOVERY_PASSED')""")
            )
            before = {str(p): file_digest(p) for p in root.rglob("*") if p.is_file()}
            execute(nb)
            after = {str(p): file_digest(p) for p in root.rglob("*") if p.is_file()}
            assert (
                before == after
            ), "Default notebook must not write source blocks/locks/spool"
            nbformat.write(nb, out / f"{mode}.executed.ipynb")
            print("PASS: Notebook 07", mode)
    print("No actual GPU, training or native model validation executed.")


if __name__ == "__main__":
    validate()
