"""Provision the compact runtime from the Windows demo folder or the original offline trial ZIP."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
ARCHIVE = "841c780f384b1d297a706be599cc2fbbc2a1139dfb8f0bb21d5850d85f70795a"
MODEL = "67acfe63c6047a3320232299d376dca1023240f3bc45fa893d7d90cabd2e0c0d"
WEIGHTS = Path("models/kaggle-nano-v3/nano/best.onnx")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, help="Optional original offline trial ZIP")
    args = parser.parse_args()
    if sys.platform != "win32" or sys.version_info[:2] != (3,13) or platform.machine() != "AMD64":
        parser.error("Use 64-bit CPython 3.13 on Windows x64. For other systems use review.py.")
    if ROOT.drive.upper() != "D:":
        parser.error("Use a working directory on D: for this Windows trial.")
    dest = ROOT / WEIGHTS
    if args.archive is None and not dest.is_file():
        parser.error("The model is missing. Extract Recall-Windows-demo.zip from GitHub Releases "
                     "and run setup in that folder. For the source-only check run review.py.")
    if args.archive is not None and (not args.archive.is_file() or digest(args.archive) != ARCHIVE):
        parser.error("Expected the matching Recall-Windows-trial.zip. Use review.py without a kit.")
    tmp = ROOT / "tmp"
    tmp.mkdir(exist_ok=True)
    os.environ.update(TMP=str(tmp), TEMP=str(tmp), TMPDIR=str(tmp),
                      PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONNOUSERSITE="1",
                      PIP_CACHE_DIR=str(ROOT/"cache/pip"), PYTHONPYCACHEPREFIX=str(ROOT/"cache/python"))
    if dest.exists() and digest(dest) != MODEL:
        parser.error("A different model is present. Use a fresh checkout.")
    python = ROOT / ".compact/Scripts/python.exe"
    if not python.exists():
        subprocess.run([sys.executable, "-m", "venv", ROOT/".compact"], check=True)
    install = [python, "-m", "pip", "install", "--only-binary=:all:", "--require-hashes",
               "-r", ROOT/"requirements-compact.txt"]
    if args.archive is None:
        print("Installing the six pinned Windows packages from PyPI.", flush=True)
        subprocess.run(install + ["--index-url", "https://pypi.org/simple"], check=True)
    else:
        with tempfile.TemporaryDirectory(dir=tmp) as scratch, zipfile.ZipFile(args.archive) as archive:
            wheels = Path(scratch)
            for name in archive.namelist():
                if name.startswith("Recall/wheels/") and name.endswith(".whl"):
                    (wheels / Path(name).name).write_bytes(archive.read(name))
            subprocess.run(install + ["--no-index", "--find-links", wheels], check=True)
            if not dest.exists():
                staged = wheels / "trial.onnx"
                staged.write_bytes(archive.read("Recall/"+WEIGHTS.as_posix()))
                if digest(staged) != MODEL:
                    parser.error("Unexpected model digest")
                staged.rename(dest)
    subprocess.run([python, ROOT/"tests/test_recall.py"],check=True)
    subprocess.run([python, ROOT/"src/run_local.py","--compact", ROOT/"samples/original.png"],check=True)
    print("Compact trial installed. Inspect the saved image locally. Automatic upload is disabled.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        raise SystemExit(f"Installation or smoke test failed ({type(exc).__name__}). Check the trial prerequisites.") from None
