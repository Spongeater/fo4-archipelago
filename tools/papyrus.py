"""Compile the Papyrus shim scripts in esp/scripts with the Creation Kit's compiler.

Usage (from the repo root):
    python tools/papyrus.py          # compile scripts whose .psc is newer than its .pex
    python tools/papyrus.py --all    # compile every script

Output: build/papyrus/*.pex (xmake install copies them to Scripts/, and the .psc to Scripts/Source/User).
Needs XSE_FO4_GAME_PATH (the Fallout 4 folder) with the CK's "Papyrus Compiler" and the vanilla sources
extracted to Data/Scripts/Source/Base. Without them this prints a note and exits 0, so builds still work.
Imports, in order: esp/scripts, Data/Scripts/Source (F4SE's script additions), Data/Scripts/Source/Base.
Data/Scripts/Source/User is left out on purpose, so stray scripts there cannot shadow ours.

Compiled scripts are also committed (COMPILED, esp/scripts/compiled/) with a manifest holding a hash of every .psc
they were built from, because GitHub's release machines have no Creation Kit. After a clean compile the .pex files
are copied there; without a compiler (CI) they are copied back to build/papyrus, but only if the hash still matches
the sources. tools/package.py refuses a release when the committed copies are stale.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "esp" / "scripts"
OUT = ROOT / "build" / "papyrus"
FLAGS = "Institute_Papyrus_Flags.flg"
COMPILED = SOURCES / "compiled"
MANIFEST = COMPILED / "manifest.json"


# The compiler writes the Windows user and computer name into every .pex header. They are debug info only, and the
# files are committed and shipped, so they are replaced with these.
PEX_USER = "FO4AP"
PEX_MACHINE = "build"
PEX_MAGIC = b"\xde\xc0\x57\xfa"  # 0xFA57C0DE, little-endian (Fallout 4)


def scrub_header(data: bytes, user: str = PEX_USER, machine: str = PEX_MACHINE) -> bytes:
    """Replace the user and computer name in a .pex header. Layout: magic (4), version (2), game (2), compile
    time (8), then three strings (u16 length + bytes): source file, user, computer. Everything after is unchanged."""
    if data[:4] != PEX_MAGIC:
        raise ValueError("not a Fallout 4 .pex file")
    (n,) = struct.unpack_from("<H", data, 16)  # "<H": little-endian unsigned 16-bit, like a GDScript decode_u16
    start = 18 + n  # just past the source file name: the user name starts here
    end = start
    for _ in range(2):  # user, then computer
        (n,) = struct.unpack_from("<H", data, end)
        end += 2 + n
    names = b"".join(struct.pack("<H", len(t)) + t.encode("ascii") for t in (user, machine))
    return data[:start] + names + data[end:]


def scrub_folder(folder: Path) -> None:
    for pex in folder.glob("*.pex"):
        data = pex.read_bytes()
        clean = scrub_header(data)
        if clean != data:
            pex.write_bytes(clean)


def sources_hash(src: Path = SOURCES) -> str:
    """One hash over every .psc (name and text). Any change recompiles everything (see stale), so one hash is
    enough. Line endings are normalised: a Windows checkout may turn LF into CRLF."""
    h = hashlib.sha256()
    for psc in sorted(src.glob("*.psc")):
        h.update(psc.name.encode("utf-8") + b"\0")
        h.update(psc.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def committed_is_current(src: Path = SOURCES, compiled: Path = COMPILED) -> list[str]:
    """Why the committed .pex files do not match the sources; empty when they do."""
    manifest = compiled / "manifest.json"
    if not manifest.exists():
        return [f"{manifest.relative_to(ROOT) if manifest.is_relative_to(ROOT) else manifest} is missing"]
    data = json.loads(manifest.read_text(encoding="utf-8"))
    problems = []
    if data.get("sources_sha256") != sources_hash(src):
        problems.append("the .psc files changed since the committed .pex files were compiled")
    for psc in sorted(src.glob("*.psc")):
        if not (compiled / (psc.stem + ".pex")).exists():
            problems.append(f"no committed {psc.stem}.pex")
    return problems


def publish(src: Path = SOURCES, out: Path = OUT, compiled: Path = COMPILED) -> bool:
    """Copy freshly compiled .pex files to the committed folder and write the manifest. False if a .pex is missing."""
    scripts = sorted(src.glob("*.psc"))
    if any(not (out / (p.stem + ".pex")).exists() for p in scripts):
        return False
    compiled.mkdir(parents=True, exist_ok=True)
    for old in compiled.glob("*.pex"):
        old.unlink()  # a deleted script must not linger
    for p in scripts:
        shutil.copy2(out / (p.stem + ".pex"), compiled / (p.stem + ".pex"))
    scrub_folder(compiled)
    manifest = {"sources_sha256": sources_hash(src), "scripts": [p.stem + ".pex" for p in scripts]}
    (compiled / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return True


def restore(src: Path = SOURCES, out: Path = OUT, compiled: Path = COMPILED) -> list[str]:
    """No compiler: copy the committed .pex files to build/papyrus if they match the sources. Returns problems."""
    problems = committed_is_current(src, compiled)
    if problems:
        return problems
    out.mkdir(parents=True, exist_ok=True)
    for pex in compiled.glob("*.pex"):
        shutil.copyfile(pex, out / pex.name)  # copyfile, not copy2: a fresh mtime keeps the .pex newer than its .psc
    return []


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
        problems = restore()
        if problems:
            print("papyrus: no compiler (set XSE_FO4_GAME_PATH) and the committed .pex files cannot be used: " + "; ".join(problems))
        else:
            print(f"papyrus: no compiler; using the committed .pex files from {COMPILED.relative_to(ROOT)}")
        return 0

    scripts = sorted(SOURCES.glob("*.psc"))
    todo = scripts if args.all else stale(scripts)
    if not todo:
        if committed_is_current() and publish():  # compiled earlier, never copied to the committed folder
            print(f"papyrus: copied the compiled scripts to {COMPILED.relative_to(ROOT)} (commit them)")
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
    scrub_folder(OUT)
    if failed:
        return 1
    if publish():
        print(f"papyrus: copied the compiled scripts to {COMPILED.relative_to(ROOT)} (commit them)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
