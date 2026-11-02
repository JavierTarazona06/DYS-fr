# PyInstaller recipe of DYS-fr 2 (onedir, no console). Run it through build.py.
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parents[2]
HERE = Path(SPECPATH).resolve()

a = Analysis(
    [str(HERE / "entry.py")],
    pathex=[str(ROOT / "src")],
    datas=[(str(ROOT / "ui"), "ui")],
    hiddenimports=["webview.platforms.edgechromium", "webview.platforms.winforms"],
    # The stand-in engine, and everything the application does not use and some dependency would drag along.
    excludes=["dysfr.fakes", "streamlit", "pyarrow", "pandas", "numpy", "spacy", "thinc", "llama_cpp", "ollama",
              "language_tool_python", "bench", "tests", "pytest", "PIL", "cryptography", "tkinter",
              "unittest", "pydoc", "pydoc_data", "test", "setuptools", "pip", "pkg_resources", "lib2to3"],
)


def wanted(entry):
    """Drop the Android bridge and Tcl. pywebview does need its win-x86 and win-arm64 folders to exist."""
    name = entry[0].replace("\\", "/").lower()
    return not any(x in name for x in ("pywebview-android.jar", "_tkinter", "tcl86", "tk86"))


a.datas = [e for e in a.datas if wanted(e)]
a.binaries = [e for e in a.binaries if wanted(e)]
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="DYS-fr", console=False, upx=False,
          icon=str(HERE / "logo.ico"), version=str(ROOT / "build" / "v2" / "version_info.txt"))
COLLECT(exe, a.binaries, a.datas, upx=False, name="DYS-fr")
