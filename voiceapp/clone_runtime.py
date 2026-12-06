"""Install optional local voice engine separately from meeting dependencies."""
import os
import subprocess
import sys
from pathlib import Path
from .config import DATA

CLONE_ENV=DATA/"clone-runtime"
CLONE_PY=CLONE_ENV/("Scripts/python.exe" if os.name=="nt" else "bin/python")
ROOT=Path(__file__).resolve().parent.parent

def console_python():
    path=Path(sys.executable)
    if path.name.lower()=="pythonw.exe":
        return path.with_name("python.exe")
    return path

def install_clone(notify, device="cpu"):
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    def run(args):
        with subprocess.Popen([str(a) for a in args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,encoding="utf-8",errors="replace",creationflags=flags,
                cwd=str(ROOT),env={**os.environ,"PYTHONUTF8":"1"}) as p:
            for line in p.stdout:
                notify(line.rstrip()[-260:])
            if p.wait()!=0:
                raise RuntimeError("Voice engine installation failed. See the message above.")
    if not CLONE_PY.exists():
        run([console_python(),"-m","venv","--system-site-packages",CLONE_ENV])
    if device=="cuda":
        run([CLONE_PY,"-m","pip","install","--upgrade","torch","torchaudio",
             "--index-url","https://download.pytorch.org/whl/cu128"])
    run([CLONE_PY,"-m","pip","install","voxcpm"])
    run([CLONE_PY,"-c","from voxcpm import VoxCPM; print('Voice engine import verified')"])
    (CLONE_ENV/"ready").touch()

def clone_python():
    if CLONE_PY.exists() and (CLONE_ENV/"ready").is_file():
        return CLONE_PY
    import importlib.util
    if importlib.util.find_spec("voxcpm"):
        return console_python()
    raise RuntimeError("Install the optional voice cloning engine from Voice Studio first.")
