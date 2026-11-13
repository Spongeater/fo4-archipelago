"""Compile the Papyrus shim scripts in esp/scripts with the Creation Kit's compiler.

Usage (from the repo root):
    python tools/papyrus.py          # compile scripts whose .psc is newer than its .pex
    python tools/papyrus.py --all    # compile every script

Output: build/papyrus/*.pex (xmake install copies them to Scripts/, and the .psc to Scripts/Source/User).
Needs XSE_FO4_GAME_PATH (the Fallout 4 folder) with the CK's "Papyrus Compiler" and the vanilla sources
extracted to Data/Scripts/Source/Base. Without them this prints a note and exits 0, so builds still work.
Imports, in order: esp/scripts, Data/Scripts/Source (F4SE's script additions), Data/Scripts/Source/Base.
Data/Scripts/Source/User is left out on purpose, so stray scripts there cannot shadow ours.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "esp" / "scripts"
OUT = ROOT / "build" / "papyrus"
FLAGS = "Institute_Papyrus_Flags.flg"


def stale(scripts: list[Path]) -> list[Path]:
    def pex(psc: Path) -> Path:
        return OUT / (psc.stem + ".pex")
    # A changed native declaration (FO4AP.psc) can change every caller, so any change rebuilds all.
    newest = max((p.stat().st_mtime for p in scripts), default=0)
    return [p for p in scripts if not pex(p).exists() or pex(p).stat().st_mtime < newest]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--all", action="store_true", help="compile every script")
    args = ap.parse_args()

    game = Path(os.environ.get("XSE_FO4_GAME_PATH", ""))
    compiler = game / "Papyrus Compiler" / "PapyrusCompiler.exe"
    source_root = game / "Data" / "Scripts" / "Source"
    if not game.parts or not compiler.exists() or not (source_root / "Base" / FLAGS).exists():
        print("papyrus: compiler or vanilla sources not found (set XSE_FO4_GAME_PATH); scripts not compiled")
        return 0

    scripts = sorted(SOURCES.glob("*.psc"))
    todo = scripts if args.all else stale(scripts)
    if not todo:
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    imports = ";".join(str(p) for p in (SOURCES, source_root, source_root / "Base"))
    failed = 0
    for psc in todo:
        # Bare file name, run from the scripts folder: the FO4 compiler turns sub-folders into
        # namespaces ("esp:scripts:FO4AP"), which would not match the ScriptName line.
        cmd = [str(compiler), psc.name, f"-f={FLAGS}", f"-i={imports}", f"-o={OUT}", "-optimize"]
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=SOURCES)
        if result.returncode != 0:
            failed += 1
            print(f"papyrus: {psc.name} FAILED")
            print(result.stdout + result.stderr)
        else:
            print(f"papyrus: compiled {psc.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
