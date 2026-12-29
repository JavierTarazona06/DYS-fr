"""Builds DYS-fr 2 for Windows.

    build.py freeze              dist/v2/DYS-fr/ with its engine, and its manifest
    build.py installer --test    dist/v2/DYS-fr-prueba-<version>-Setup.exe, a separate product for tests
    build.py installer           dist/v2/DYS-fr-<version>-Setup.exe

`freeze` needs a Python that has pywebview and PyInstaller, and the engine that
packaging/v2/engine/build_engine.py leaves in build/v2/engine (or --engine). Nothing is installed or downloaded:
if build/v2/vendor/MicrosoftEdgeWebview2Setup.exe exists, it travels inside the installer. If build/v2/vendor/llama/
holds the official build of llama.cpp for the processor (llama-…-bin-win-cpu-x64.zip, unpacked), the program can
run the optional AI; without it the window does not offer it. The model never travels: the person downloads it.
"""
from __future__ import annotations

import argparse
import json
import os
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
MANIFEST, FILE_LIST = "build-manifest.json", "installed-files.txt"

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
        if path.relative_to(bundle).parts[0] == "engine":       # its own recipe decides what goes in there
            continue
        first = path.name.split(".")[0].split("-")[0].lower()
        if first in wanted or first == "java":
            found.append(path.relative_to(bundle).as_posix())
    return sorted(found)


def size(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


def engine_manifest(engine: Path) -> dict:
    """Of a whole engine. Its answers are checked apart, with packaging/v2/engine/verify_engine.py."""
    if not (engine / "manifest.json").is_file():
        sys.exit(f"There is no engine in {engine}: run packaging/v2/engine/build_engine.py first, or pass --engine.")
    manifest = json.loads((engine / "manifest.json").read_text(encoding="utf-8"))
    wrong = [f["path"] for f in manifest["files"] if not (engine / f["path"]).is_file() or (engine / f["path"]).stat().st_size != f["bytes"]]
    if wrong or not (engine / "jre" / "bin" / "java.exe").is_file():
        sys.exit(f"The engine in {engine} is not whole: {', '.join(wrong[:5]) or 'no java.exe'}")
    return manifest


def add_llama(source: Path, target: Path, licences: str) -> bool:
    """llama-server, the libraries it needs and their licences. The other programs of the zip stay out."""
    if not (source / "llama-server.exe").is_file():
        return False
    if "The ggml authors" not in licences:          # the zip only holds the licence of OpenMP
        sys.exit(f"{source} gives no licence of llama.cpp: it is MIT, and its text has to travel with it.")
    target.mkdir(parents=True)
    for path in sorted(source.iterdir()):
        other = path.name.endswith("-impl.dll") and path.name != "llama-server-impl.dll" or path.name == "ggml-rpc.dll"
        if path.name == "llama-server.exe" or path.name.startswith("LICENSE") or path.suffix.lower() == ".dll" and not other:
            shutil.copy2(path, target)
    (target / "LICENSES.txt").write_text(licences, encoding="utf-8")
    return True


def llama_licences(source: Path) -> str:
    """The official program prints its own licence and those of everything built into it."""
    program = source / "llama.exe"
    return subprocess.run([str(program), "licenses"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=60, check=True).stdout if program.is_file() else ""


def freeze(engine: Path = BUILD / "engine") -> None:
    java = engine_manifest(engine)["java"]                  # before the long part
    began = time.perf_counter()
    write_version_info()
    if BUNDLE.exists():
        for path in BUNDLE.rglob("*"):          # the class archive of Java is read-only, and Windows does not delete it so
            path.chmod(0o666)
        shutil.rmtree(BUNDLE)
    # PyInstaller would keep the last DYS-fr.exe: it does not look inside the icon nor the version file.
    (BUILD / "pyinstaller" / "dysfr" / "EXE-00.toc").unlink(missing_ok=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", str(HERE / "dysfr.spec"), "--noconfirm", "--log-level", "WARN",
                    "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller")], check=True, cwd=ROOT)
    modules = bundled_modules(BUNDLE / "DYS-fr.exe")
    found = forbidden_in(BUNDLE, modules)
    if found:
        sys.exit(f"The bundle holds what it must not: {', '.join(found[:20])}")
    shutil.copytree(engine, BUNDLE / "engine")
    llama = BUILD / "vendor" / "llama"
    ai = add_llama(llama, BUNDLE / "engine" / "llama", llama_licences(llama))
    manifest = {"version": version(), "ai": ai, "java": {k: java[k] for k in ("vendor", "version", "distributable")}, "python": sys.version.split()[0], "seconds": round(time.perf_counter() - began),
                "bytes": size(BUNDLE), "modules": modules,
                "packages": {name: metadata.version(name) for name in ("pywebview", "pythonnet", "PyInstaller")}}
    (BUNDLE / MANIFEST).write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"{BUNDLE}: {manifest['bytes'] / 2**20:.1f} MiB in {manifest['seconds']} s")


def iscc() -> Path:
    for base in ("LOCALAPPDATA", "ProgramFiles(x86)", "ProgramFiles"):
        folder = Path(os.environ.get(base, "")) / ("Programs" if base == "LOCALAPPDATA" else "")
        if (folder / "Inno Setup 6" / "ISCC.exe").is_file():
            return folder / "Inno Setup 6" / "ISCC.exe"
    sys.exit("Inno Setup 6.3 or newer is needed.")


def write_file_list(bundle: Path) -> None:
    """The next version deletes these files, and only these, before copying its own."""
    names = sorted(p.relative_to(bundle).as_posix().replace("/", "\\") for p in bundle.rglob("*") if p.is_file())
    names = [n for n in names if n != FILE_LIST] + [FILE_LIST]
    strange = [n for n in names if not n.isascii()]
    if strange:
        sys.exit(f"Inno Setup reads this list as ANSI, rename: {strange}")
    (bundle / FILE_LIST).write_text("\n".join(names) + "\n", encoding="ascii", newline="\r\n")


def installer(test: bool = False) -> None:
    if not (BUNDLE / "DYS-fr.exe").is_file():
        sys.exit("Run `build.py freeze` first.")
    java = json.loads((BUNDLE / MANIFEST).read_text(encoding="utf-8")).get("java", {})
    if not test and not java.get("distributable"):
        sys.exit(f"This bundle carries the Java of {java.get('vendor')}, which may not be distributed. Build the engine "
                 "with Eclipse Temurin 21 (build_engine.py --release) and freeze again, or use --test.")
    began = time.perf_counter()
    write_file_list(BUNDLE)
    name = f"DYS-fr-{'prueba-' if test else ''}{version()}-Setup"
    defines = {"AppVersion": version(), "NumericVersion": numeric(version()), "BundleDir": BUNDLE,
               "OutputDir": DIST, "OutputName": name}
    if test:
        defines["TestBuild"] = "1"
    vendor = BUILD / "vendor" / "MicrosoftEdgeWebview2Setup.exe"
    if vendor.is_file():
        defines["WebView2Setup"] = vendor
    subprocess.run([str(iscc()), "/Q", *(f"/D{k}={v}" for k, v in defines.items()), str(HERE / "installer.iss")], check=True)
    setup = DIST / f"{name}.exe"
    print(f"{setup}: {setup.stat().st_size / 2**20:.1f} MiB in {time.perf_counter() - began:.0f} s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("freeze", "installer"))
    parser.add_argument("--test", action="store_true", help="a separate product, safe to install and remove")
    parser.add_argument("--engine", type=Path, default=BUILD / "engine", help="folder left by build_engine.py")
    options = parser.parse_args()
    installer(options.test) if options.step == "installer" else freeze(options.engine)


if __name__ == "__main__":
    main()
