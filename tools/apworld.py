"""Work with the apworld inside the Archipelago checkout in refs/archipelago.

Usage (from the repo root):
    python tools/apworld.py link     # junction refs/archipelago/worlds/fallout4 -> apworld/fallout4
    python tools/apworld.py test     # link, then run the apworld tests with Archipelago's venv
    python tools/apworld.py build    # write build/fallout4.apworld (a zip) for other Archipelago installs
    python tools/apworld.py install  # build, then copy it into Archipelago's custom_worlds folder
                                     # (AP_CUSTOM_WORLDS, default C:/ProgramData/Archipelago/custom_worlds)

Needs refs/archipelago (release 0.6.8) with its venv in refs/archipelago/.venv.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AP = ROOT / "refs" / "archipelago"
SRC = ROOT / "apworld" / "fallout4"
LINK = AP / "worlds" / "fallout4"
PYTHON = AP / ".venv" / "Scripts" / "python.exe"


def link() -> None:
    if LINK.exists():
        return
    # A directory junction needs no admin rights, unlike a symlink.
    subprocess.run(["cmd", "/c", "mklink", "/J", str(LINK), str(SRC)], check=True, capture_output=True)
    print(f"linked {LINK} -> {SRC}")


def test() -> int:
    link()
    # -t . makes the Archipelago root importable, so "from test.bases import ..." works.
    cmd = [str(PYTHON), "-m", "unittest", "discover", "-s", "worlds/fallout4/test", "-t", ".", "-v"]
    return subprocess.run(cmd, cwd=AP).returncode


def build() -> Path:
    out = ROOT / "build" / "fallout4.apworld"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(SRC.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                z.write(path, Path("fallout4") / path.relative_to(SRC))
    print(f"wrote {out}")
    return out


def install() -> None:
    # os.environ.get reads an environment variable, with a fallback when it is unset.
    folder = Path(os.environ.get("AP_CUSTOM_WORLDS", "C:/ProgramData/Archipelago/custom_worlds"))
    out = build()
    if not folder.is_dir():
        print(f"apworld not installed: no Archipelago custom_worlds folder at {folder} (set AP_CUSTOM_WORLDS)")
        return
    shutil.copyfile(out, folder / out.name)
    print(f"installed {folder / out.name} (restart the Archipelago Launcher to load it)")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "test"
    if action == "link":
        link()
    elif action == "test":
        sys.exit(test())
    elif action == "build":
        build()
    elif action == "install":
        install()
    else:
        sys.exit(__doc__)
