"""Build a release: the mod zip, the apworld and the YAML template, in build/release/.

Usage (from the repo root, after `xmake` has built the DLL and scripts):
    python tools/package.py          # refuses if anything is stale or not releasable
    python tools/package.py --dev    # same checks, but problems are warnings; files are marked -dev
    python tools/package.py --version v1.0.0   # also refuse unless that is the version (the release workflow
                                               # passes the git tag; a leading "v" is ignored)

Refuses when:
- generated files are stale (tools/gen_tables.py --check);
- the DLL is older than any source it is built from, or a Papyrus script has no newer .pex;
- the DLL does not contain the apworld's DATA_HASH (built from other data);
- FO4Archipelago.esp has a master other than Fallout4.esm, or a DLC ESP has other masters than Fallout4.esm, its
  DLC and FO4Archipelago.esp (tools/xedit/FO4AP_SplitDLC.pas moves DLC references into the DLC ESPs);
- the git working tree has uncommitted changes (a release must match a commit);
- the DLL version (xmake.lua) and the apworld version (archipelago.json) differ, or differ from --version;
- the committed .pex files (esp/scripts/compiled/, used by the release workflow, which cannot compile Papyrus)
  were not compiled from the current .psc files (tools/papyrus.py).

The zip is a FOMOD installer: Core/ has the layout of the game's Data folder and is always installed; each DLC ESP
in DLC/ is installed only when its DLC is active (Mod Organizer 2 and Vortex do this by themselves). The file list mirrors
xmake.lua's add_installfiles (tools/tests/test_package.py checks they agree), plus the player docs
(DOCS_DIR): README.md (built from the apworld's docs pages and CREDITS.md), LICENSE.txt and CREDITS.md.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from plugin_file import Plugin  # noqa: E402
import papyrus  # noqa: E402

AP = ROOT / "refs" / "archipelago"
AP_PYTHON = AP / ".venv" / "Scripts" / "python.exe"
OUT = ROOT / "build" / "release"
ESP = Path("esp/FO4Archipelago.esp")
ALLOWED_MASTERS = ["Fallout4.esm"]
# Our ESP for each DLC -> the DLC master it goes with. Same list as tools/xedit/FO4AP_SplitDLC.pas (a test checks).
DLC_PLUGINS = {
    "FO4Archipelago - Far Harbor.esp": "DLCCoast.esm",
    "FO4Archipelago - Nuka-World.esp": "DLCNukaWorld.esm",
    "FO4Archipelago - Automatron.esp": "DLCRobot.esm",
    "FO4Archipelago - Wasteland Workshop.esp": "DLCworkshop01.esm",
    "FO4Archipelago - Contraptions Workshop.esp": "DLCworkshop02.esm",
    "FO4Archipelago - Vault-Tec Workshop.esp": "DLCworkshop03.esm",
}
DLL_NAME = "FO4Archipelago.dll"
BUILD_MODES = ("release", "releasedbg")  # debug builds are never packaged
# What the DLL is built from: newer than the DLL = the DLL is stale.
DLL_SOURCES = ["plugin/src", "xmake.lua", "data/deathlink/FO4Archipelago_DeathLink.json"]


@dataclass(frozen=True)
class Entry:
    """Files matching `pattern` in `source` go to `dest` inside the zip (paths are relative to the repo)."""
    source: str
    pattern: str
    dest: str


# Same files and places as xmake.lua's add_installfiles. The DLL is added separately (its folder depends on the
# build mode).
LAYOUT = [
    Entry("esp", "*.esp", ""),
    Entry("plugin/dist", "*.ini", "F4SE/Plugins"),
    Entry("data/deathlink", "FO4Archipelago_DeathLink.json", "F4SE/Plugins"),
    Entry("plugin/dist", "FO4Archipelago/*.pem", "F4SE/Plugins"),
    Entry("build/papyrus", "*.pex", "Scripts"),
    Entry("esp/scripts", "*.psc", "Scripts/Source/User"),
    Entry("mcm", "config.json", "MCM/Config/FO4Archipelago"),
]


DOCS_DIR = "F4SE/Plugins/FO4Archipelago"  # where the docs go inside the zip; out of the way of the game
APWORLD_DOCS = ["apworld/fallout4/docs/setup_en.md", "apworld/fallout4/docs/en_Fallout 4.md"]


class Problems:
    """Collects reasons not to release. In --dev mode they are only printed."""

    def __init__(self, dev: bool):
        self.dev = dev
        self.items: list[str] = []

    def add(self, text: str) -> None:
        self.items.append(text)
        print(("WARNING (dev): " if self.dev else "PROBLEM: ") + text)


# --- checks (pure where possible, so tests can call them) -----------------------------------------------------

def stray_masters(masters: list[str]) -> list[str]:
    allowed = {m.lower() for m in ALLOWED_MASTERS}
    return [m for m in masters if m.lower() not in allowed]


def esp_problems(name: str, masters: list[str]) -> list[str]:
    """What is wrong with an ESP's masters: ours needs only Fallout4.esm, a DLC ESP exactly its three."""
    if name == ESP.name:
        strays = stray_masters(masters)
        return [f"{name} has master(s) {', '.join(strays)}; only Fallout4.esm is allowed. Run "
                "tools/xedit/FO4AP_SplitDLC.pas (DLC references belong in the DLC ESPs)"] if strays else []
    if name not in DLC_PLUGINS:
        return [f"esp/{name} is neither {ESP.name} nor a known DLC ESP ({', '.join(DLC_PLUGINS)})"]
    want = {"fallout4.esm", DLC_PLUGINS[name].lower(), ESP.name.lower()}
    if {m.lower() for m in masters} != want:
        return [f"{name} has masters {masters}; it needs exactly Fallout4.esm, {DLC_PLUGINS[name]} and {ESP.name}"]
    return []


def newest(paths: list[Path]) -> tuple[float, Path | None]:
    """The newest modification time among the files (folders are searched), and which file it was."""
    best, which = 0.0, None
    for path in paths:
        files = [p for p in path.rglob("*") if p.is_file()] if path.is_dir() else [path] if path.exists() else []
        for f in files:
            if "__pycache__" in f.parts:
                continue
            t = f.stat().st_mtime
            if t > best:
                best, which = t, f
    return best, which


def stale_scripts(psc_dir: Path, pex_dir: Path) -> list[str]:
    """Scripts whose .pex is missing or older than the .psc."""
    out = []
    for psc in sorted(psc_dir.glob("*.psc")):
        pex = pex_dir / (psc.stem + ".pex")
        if not pex.exists():
            out.append(f"{psc.name} has no compiled {pex.name}")
        elif pex.stat().st_mtime < psc.stat().st_mtime:
            out.append(f"{pex.name} is older than {psc.name}")
    return out


def find_dll(root: Path) -> Path | None:
    candidates = [root / "build" / "windows" / "x64" / mode / DLL_NAME for mode in BUILD_MODES]
    existing = [c for c in candidates if c.exists()]
    return max(existing, key=lambda p: p.stat().st_mtime) if existing else None


def read_version(root: Path) -> str:
    match = re.search(r'set_version\("([^"]+)"\)', (root / "xmake.lua").read_text(encoding="utf-8"))
    if not match:
        raise SystemExit("xmake.lua has no set_version(...)")
    return match.group(1)


def apworld_version(root: Path) -> str:
    return json.loads((root / "apworld/fallout4/archipelago.json").read_text(encoding="utf-8"))["world_version"]


def player_readme(root: Path, version: str) -> str:
    """The README in the zip: the setup guide and game page that Archipelago's website shows, then the credits."""
    parts = [f"# Fallout 4 Archipelago {version}\n\nSource and issues: https://github.com/Spongeater/fo4-archipelago"]
    for doc in APWORLD_DOCS + ["CREDITS.md"]:
        text = (root / doc).read_text(encoding="utf-8").strip()
        parts.append("#" + text.replace("\n#", "\n##"))  # one heading level down, under the title
    return "\n\n".join(parts) + "\n"


def data_hash(root: Path) -> str:
    match = re.search(r"DATA_HASH = '(\w+)'", (root / "apworld/fallout4/data/generated.py").read_text(encoding="utf-8"))
    if not match:
        raise SystemExit("apworld/fallout4/data/generated.py has no DATA_HASH")
    return match.group(1)


def zip_files(root: Path, dll: Path) -> list[tuple[Path, str]]:
    """(file on disk, path inside the zip) for everything the mod installs: DLC ESPs in DLC/, the rest in Core/."""
    out = [(dll, f"Core/F4SE/Plugins/{DLL_NAME}")]
    for e in LAYOUT:
        matches = sorted((root / e.source).glob(e.pattern))
        if not matches:
            raise SystemExit(f"nothing matches {e.source}/{e.pattern}; build first (xmake)")
        for f in matches:
            inner = f.relative_to(root / e.source).as_posix()  # keeps a sub-folder of the pattern (FO4Archipelago/)
            if f.name in DLC_PLUGINS:
                out.append((f, f"DLC/{f.name}"))
            else:
                out.append((f, f"Core/{e.dest}/{inner}" if e.dest else f"Core/{inner}"))
    return out


def fomod_info(version: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<fomod>
  <Name>Fallout 4 Archipelago</Name>
  <Author>Spongeater</Author>
  <Version>{version}</Version>
  <Website>https://github.com/Spongeater/fo4-archipelago</Website>
  <Description>Archipelago multiworld randomizer for Fallout 4.</Description>
</fomod>
"""


def fomod_config(dlc_esps: list[str]) -> str:
    """Core is always installed; each DLC ESP only when its DLC is active (no questions asked)."""
    patterns = "".join(f"""
      <pattern>
        <dependencies operator="And"><fileDependency file="{DLC_PLUGINS[name]}" state="Active"/></dependencies>
        <files><file source="DLC/{name}" destination="{name}" priority="0"/></files>
      </pattern>""" for name in dlc_esps)
    conditional = f"""
  <conditionalFileInstalls>
    <patterns>{patterns}
    </patterns>
  </conditionalFileInstalls>""" if dlc_esps else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://qconsulting.ca/fo3/ModConfig5.0.xsd">
  <moduleName>Fallout 4 Archipelago</moduleName>
  <requiredInstallFiles>
    <folder source="Core" destination="" priority="0"/>
  </requiredInstallFiles>{conditional}
</config>
"""


def tag_version(tag: str) -> str:
    """"v1.0.0" -> "1.0.0" (git tags carry a v, xmake.lua does not)."""
    return tag[1:] if tag[:1] in ("v", "V") else tag


def run_checks(root: Path, problems: Problems, expected_version: str | None = None) -> Path | None:
    if subprocess.run([sys.executable, str(root / "tools/gen_tables.py"), "--check"], cwd=root).returncode != 0:
        problems.add("generated files are stale: run tools/gen_tables.py (or xmake) and commit the result")

    dll = find_dll(root)
    if dll is None:
        problems.add(f"no {DLL_NAME} in build/windows/x64/{{{','.join(BUILD_MODES)}}}: run xmake")
        return None
    src_time, src_file = newest([root / p for p in DLL_SOURCES])
    if src_time > dll.stat().st_mtime:
        problems.add(f"{DLL_NAME} is older than {src_file.relative_to(root)}: run xmake")
    if data_hash(root).encode() not in dll.read_bytes():
        problems.add(f"{DLL_NAME} does not contain the apworld's DATA_HASH {data_hash(root)}: it was built from other data")

    for text in stale_scripts(root / "esp/scripts", root / "build/papyrus"):
        problems.add(f"Papyrus: {text} (run xmake with the Creation Kit compiler installed)")
    for text in papyrus.committed_is_current(root / "esp/scripts", root / "esp/scripts/compiled"):
        problems.add(f"Papyrus: {text} (run tools/papyrus.py with the compiler, then commit esp/scripts/compiled/)")

    for esp in sorted((root / "esp").glob("*.esp")):
        for text in esp_problems(esp.name, Plugin(esp).masters):
            problems.add(text)

    if read_version(root) != apworld_version(root):
        problems.add(f"versions differ: xmake.lua {read_version(root)}, archipelago.json {apworld_version(root)}")
    if expected_version is not None and tag_version(expected_version) != read_version(root):
        problems.add(f"--version {expected_version} does not match xmake.lua's {read_version(root)}: "
                     "bump set_version and archipelago.json's world_version, or tag the right version")

    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True).stdout.strip()
    if dirty:
        problems.add("the git working tree has uncommitted changes:\n    " + "\n    ".join(dirty.splitlines()[:10]))
    return dll


# --- outputs ---------------------------------------------------------------------------------------------------

def write_zip(path: Path, files: list[tuple[Path, str]], texts: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for src, inner in files:
            z.write(src, inner)
        for inner, text in texts.items():
            z.writestr(inner, text)


def doc_texts(root: Path, version: str) -> dict[str, str]:
    """Docs by file name: shipped in the zip (under DOCS_DIR) and next to it."""
    return {"README.md": player_readme(root, version),
            "LICENSE.txt": (root / "LICENSE").read_text(encoding="utf-8"),
            "CREDITS.md": (root / "CREDITS.md").read_text(encoding="utf-8")}


def write_apworld(path: Path, root: Path) -> None:
    src = root / "apworld" / "fallout4"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, Path("fallout4") / f.relative_to(src))
        z.write(root / "LICENSE", "fallout4/LICENSE")


def write_yaml_template(out_dir: Path, root: Path) -> Path:
    """Archipelago's own template generator, run in its venv with our apworld linked in (tools/apworld.py link)."""
    subprocess.run([sys.executable, str(root / "tools/apworld.py"), "link"], check=True, cwd=root)
    with tempfile.TemporaryDirectory() as tmp:  # every game's template lands here; only ours is kept
        code = "import sys, worlds, Options; Options.generate_yaml_templates(sys.argv[1], False)"
        subprocess.run([str(AP_PYTHON), "-c", code, tmp], check=True, cwd=AP, capture_output=True)
        target = out_dir / "Fallout 4.yaml"
        shutil.copyfile(Path(tmp) / "Fallout 4.yaml", target)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dev", action="store_true", help="warn instead of refusing; mark the files -dev")
    parser.add_argument("--version", help="the version this release must be, e.g. the git tag v1.0.0")
    args = parser.parse_args()

    problems = Problems(args.dev)
    dll = run_checks(ROOT, problems, args.version)
    if problems.items and not args.dev:
        print(f"\nNot packaged: {len(problems.items)} problem(s). Fix them, or use --dev for a test build.")
        return 1
    if dll is None:
        return 1

    version = read_version(ROOT) + ("-dev" if args.dev else "")
    OUT.mkdir(parents=True, exist_ok=True)
    files = zip_files(ROOT, dll)
    mod_zip = OUT / f"FO4Archipelago-{version}.zip"
    docs = doc_texts(ROOT, version)
    texts = {f"Core/{DOCS_DIR}/{name}": text for name, text in docs.items()}
    texts["fomod/info.xml"] = fomod_info(version)
    texts["fomod/ModuleConfig.xml"] = fomod_config([Path(inner).name for _, inner in files if inner.startswith("DLC/")])
    write_zip(mod_zip, files, texts)
    for name, text in docs.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    apworld = OUT / "fallout4.apworld"
    write_apworld(apworld, ROOT)
    yaml = write_yaml_template(OUT, ROOT)

    print(f"\nBuilt from {dll.relative_to(ROOT)}, data hash {data_hash(ROOT)}:")
    for f in (mod_zip, apworld, yaml):
        print(f"  {f.relative_to(ROOT)}  ({f.stat().st_size // 1024} KB)")
    print(f"\n{mod_zip.name} contains:")
    for _, inner in files:
        print(f"  {inner}")
    for name in texts:
        print(f"  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
