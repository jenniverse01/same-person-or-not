"""system/run matches python -m spon run, twice, with no third-party packages."""
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "system" / "run"
DATA = ROOT / "tests" / "fixtures" / "dev"

# The dev machine has numpy installed. A fresh interpreter must not.
BLOCKED = ("numpy", "pandas", "sklearn", "lightgbm")


def _clean_python(folder):
    venv.create(folder, with_pip=False, clear=True)
    py = folder / "bin" / "python3"
    script = (
        "import importlib.util, sys\n"
        f"mods = {list(BLOCKED)!r}\n"
        "found = [name for name in mods if importlib.util.find_spec(name)]\n"
        "sys.exit('found ' + ','.join(found) if found else 0)\n"
    )
    probe = subprocess.run([str(py), "-I", "-c", script], capture_output=True, text=True)
    assert probe.returncode == 0, probe.stdout + probe.stderr
    return py


def test_system_run_matches_the_pipeline_and_repeats(tmp_path):
    assert RUN.is_file()
    assert os.access(RUN, os.X_OK)
    py = _clean_python(tmp_path / "clean-py")
    first = tmp_path / "nested" / "dev.jsonl"
    second = tmp_path / "again.jsonl"
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    env = os.environ.copy()
    env["PATH"] = str(py.parent) + os.pathsep + env.get("PATH", "")
    for name in ("PYTHONPATH", "PYTHONHOME", "SPON_DATA", "SPON_OUT"):
        env.pop(name, None)

    data_before = sorted(p.name for p in DATA.iterdir())
    submitted = ROOT / "output" / "dev.jsonl"
    submitted_before = submitted.read_bytes() if submitted.exists() else None

    # The shebang, from a directory that is not the repository.
    subprocess.run([str(RUN), str(DATA), str(first)], cwd=elsewhere, env=env, check=True)
    # Isolated mode, so the script directory and user site-packages are ignored.
    subprocess.run(
        [str(py), "-I", str(RUN), str(DATA), str(second)],
        cwd=elsewhere,
        env=env,
        check=True,
    )

    assert first.is_file()
    first_bytes = first.read_bytes()
    assert first_bytes == second.read_bytes()
    assert first_bytes.endswith(b"\n")

    work = tmp_path / "pipeline"
    subprocess.run(
        [sys.executable, "-m", "spon", "run", "--data", str(DATA), "--workdir", str(work)],
        cwd=ROOT,
        check=True,
    )
    assert first_bytes == (work / "output" / "dev.jsonl").read_bytes()

    assert sorted(p.name for p in DATA.iterdir()) == data_before
    assert not (ROOT / "joined.jsonl").exists()
    assert not (ROOT / "clean.jsonl").exists()
    assert not (ROOT / "features.csv").exists()
    # The run writes to the path it was given, not over the submitted predictions.
    if submitted_before is None:
        assert not submitted.exists()
    else:
        assert submitted.read_bytes() == submitted_before
    for name in ("joined.jsonl", "clean.jsonl", "features.csv", "rules_decisions.csv"):
        assert not (elsewhere / name).exists()
        assert not (DATA / name).exists()
