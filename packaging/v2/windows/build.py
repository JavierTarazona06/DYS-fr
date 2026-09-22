"""Builds DYS-fr 2 for Windows.

    python packaging/v2/windows/build.py freeze      dist/v2/DYS-fr/ and its manifest

Use a Python that has pywebview and PyInstaller. Nothing is installed or downloaded.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUILD, DIST = ROOT / "build" / "v2", ROOT / "dist" / "v2"
BUNDLE = DIST / "DYS-fr"
MANIFEST = "build-manifest.json"

# None of these may travel with the product: their names are looked up in modules and in files.
FORBIDDEN = ("streamlit", "pyarrow", "pandas", "numpy", "spacy", "thinc", "llama_cpp", "ollama",
             "language_tool_python", "tornado", "bench", "pytest", "PyInstaller", "tkinter")


def version() -> str:
    return re.search(r'__version__ = "([^"]+)"', (ROOT / "src/dysfr/__init__.py").read_text(encoding="utf-8")).group(1)


def numeric(text: str) -> str:
    """2.0.0.dev0 -> 2.0.0.0, the only form Windows accepts."""
    return ".".join((re.findall(r"\d+", re.split(r"\.?(?:dev|a|b|rc)", text)[0]) + ["0"] * 4)[:4])


def write_version_info() -> None:
    numbers = numeric(version())
    fields = {"CompanyName": "DYS-fr", "FileDescription": "DYS-fr", "FileVersion": version(),
              "ProductName": "DYS-fr", "ProductVersion": version(), "OriginalFilename": "DYS-fr.exe"}
    strings = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in fields.items())
    tuple_ = "(" + ", ".join(numbers.split(".")) + ")"
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "version_info.txt").write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={tuple_}, prodvers={tuple_}), kids=["
        f"StringFileInfo([StringTable('040C04B0', [{strings}])]), "
        f"VarFileInfo([VarStruct('Translation', [0x040C, 1200])])])", encoding="utf-8")


def bundled_modules(exe: Path) -> list[str]:
    """Top-level Python modules inside the .exe."""
    from PyInstaller.archive.readers import CArchiveReader

    archive = CArchiveReader(str(exe))
    names = {n for part in archive.toc if part.startswith("PYZ") for n in archive.open_embedded_archive(part).toc}
    return sorted({n.split(".")[0] for n in names})


def forbidden_in(bundle: Path, modules: list[str]) -> list[str]:
    wanted = {name.lower() for name in FORBIDDEN}
    found = [m for m in modules if m.lower() in wanted]
    for path in bundle.rglob("*"):
        first = path.name.split(".")[0].split("-")[0].lower()
        if first in wanted or first == "java":
            found.append(path.relative_to(bundle).as_posix())
    return sorted(found)


def size(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


def freeze() -> None:
    began = time.perf_counter()
    write_version_info()
    shutil.rmtree(BUNDLE, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", str(HERE / "dysfr.spec"), "--noconfirm", "--log-level", "WARN",
                    "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller")], check=True, cwd=ROOT)
    modules = bundled_modules(BUNDLE / "DYS-fr.exe")
    found = forbidden_in(BUNDLE, modules)
    if found:
        sys.exit(f"The bundle holds what it must not: {', '.join(found[:20])}")
    manifest = {"version": version(), "python": sys.version.split()[0], "seconds": round(time.perf_counter() - began),
                "bytes": size(BUNDLE), "modules": modules,
                "packages": {name: metadata.version(name) for name in ("pywebview", "pythonnet", "PyInstaller")}}
    (BUNDLE / MANIFEST).write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"{BUNDLE}: {manifest['bytes'] / 2**20:.1f} MiB in {manifest['seconds']} s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("freeze",))
    globals()[parser.parse_args().step]()


if __name__ == "__main__":
    main()
