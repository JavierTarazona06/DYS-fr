"""Build `engine/`: a minimal Java plus a French-only LanguageTool. No downloads.

    python packaging/v2/engine/build_engine.py --jdk "C:/Program Files/Java/jdk-25" --out build/v2/engine
    python packaging/v2/engine/verify_engine.py build/v2/engine

The recipe and its measurements are in docs/adr/ADR-002-P2.md. The source folders are never
modified. `manifest.json` records the vendor of the JDK: only Eclipse Temurin may be distributed,
and `--release` refuses anything else.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

MAX_BYTES = 165_000_000
DISTRIBUTABLE = "Eclipse Adoptium"

# English is kept whole: IsEnglishWordFilter, used by 11 French rules, looks words up in it.
LANGUAGES = {"fr", "en"}
OTHER_LANGUAGES = {
    "asturian-pos-dict.jar", "catalan-pos-dict.jar", "dutch-pos-dict.jar", "german-pos-dict.jar", "hanlp.jar",
    "icu4j.jar", "jwordsplitter.jar", "languagetool-ga-dicts.jar", "linguistics.grammardb.spell.languagetool.jar",
    "lucene-gosen-ipadic.jar", "morfologik-crh-lt.jar", "morfologik-ukrainian-lt.jar", "morphology-el.jar",
    "portuguese-pos-dict.jar", "spanish-pos-dict.jar",
}
# Cloud deployment (Redis, SQL, remote rules), the English chunker, command line and tests.
NOT_FOR_A_LOCAL_SERVER = {
    "grpc-netty-shaded.jar", "lettuce-core.jar", "mariadb-java-client.jar", "netty-buffer.jar", "netty-codec-dns.jar",
    "netty-codec.jar", "netty-common.jar", "netty-handler.jar", "netty-resolver-dns.jar", "netty-resolver.jar",
    "netty-transport-native-unix-common.jar", "netty-transport.jar", "reactive-streams.jar", "reactor-core.jar",
    "redis-authx-core.jar", "waffle-jna.jar",
    "opennlp-chunk-models.jar", "opennlp-postag-models.jar", "opennlp-tokenize-models.jar",
    "hamcrest-core.jar", "jcommander.jar", "junit.jar", "languagetool-core-tests.jar", "languagetool-tools.jar",
    "morfologik-tools.jar",
}
DROPPED_JARS = OTHER_LANGUAGES | NOT_FOR_A_LOCAL_SERVER
DROPPED_FILES = {"languagetool.jar", "testrules.bat", "testrules.sh"}      # desktop program and its scripts

# jdk.localedata: LanguageTool writes French day and month names in its suggestions about dates.
MODULES = ("java.base", "java.desktop", "java.logging", "java.management", "java.naming", "java.sql", "java.xml",
           "jdk.httpserver", "jdk.localedata", "jdk.management", "jdk.unsupported")


def keep(path: Path) -> bool:
    """Is this file, relative to the LanguageTool folder, needed for French?

    Jars go by a closed list: an unknown one, from another version, stays. Other languages leave
    their classes and `common_words.txt`: `language-module.properties` creates every language at
    start-up, and the language detector reads the word lists.
    """
    parts = path.parts
    if len(parts) == 1:
        return path.name not in DROPPED_FILES
    if parts[0] == "libs":
        return path.name not in DROPPED_JARS
    if parts[:2] == ("org", "languagetool") and parts[2] in ("rules", "resource") and len(parts) > 4:
        return parts[3] in LANGUAGES or path.suffix == ".class" or path.name == "common_words.txt"
    return True


def slim_languagetool(source: Path, out: Path) -> list[dict[str, Any]]:
    if not (source / "languagetool-server.jar").is_file():
        sys.exit(f"no LanguageTool in {source}")
    missing = sorted(jar for jar in DROPPED_JARS if not (source / "libs" / jar).is_file())
    if missing:
        print("warning: another version of LanguageTool? Not in the source:", ", ".join(missing))
    files = []
    for path in sorted(p for p in source.rglob("*") if p.is_file()):
        relative = path.relative_to(source)
        if keep(relative):
            target = out / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            content = path.read_bytes()
            target.write_bytes(content)
            files.append({"path": f"lt/{relative.as_posix()}", "bytes": len(content),
                          "sha256": hashlib.sha256(content).hexdigest()})
    return files


def jdk_release(jdk: Path) -> dict[str, str]:
    lines = (jdk / "release").read_text(encoding="utf-8").splitlines()
    return {key: value.strip('"') for key, _, value in (line.partition("=") for line in lines) if value}


def minimal_java(jdk: Path, out: Path) -> None:
    major = int(jdk_release(jdk)["JAVA_VERSION"].split(".")[0])
    subprocess.run([str(jdk / "bin" / "jlink.exe"), "-J-Xmx512m", "--add-modules", ",".join(MODULES),
                    "--output", str(out), "--strip-debug", "--no-header-files", "--no-man-pages",
                    "--compress", "zip-6" if major >= 21 else "2", "--include-locales=fr,en"], check=True)
    # The archive of Java's own classes, which jlink leaves out: about 1 s less to start, for 15 MB. LanguageTool's
    # classes cannot be in it, because its class path holds a folder.
    subprocess.run([str(out / "bin" / "java.exe"), "-Xmx512m", "-Xshare:dump"], check=True, stdout=subprocess.DEVNULL)
    if not (out / "bin" / "server" / "classes.jsa").is_file():
        sys.exit("Java did not write its class archive")


def size(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lt", type=Path, default=Path(os.environ.get("DYSFR_ASSETS", "resources")) / "languagetool")
    parser.add_argument("--jdk", type=Path, required=True, help="a full JDK 21 or newer, with jlink")
    parser.add_argument("--out", type=Path, default=Path("build/v2/engine"))
    parser.add_argument("--release", action="store_true", help="refuse a JDK that may not be distributed")
    args = parser.parse_args()
    out, source = args.out.resolve(), args.lt.resolve()
    if source == out or source in out.parents or out in source.parents:
        sys.exit("the output cannot be inside the source, nor the other way round")
    if out.exists():
        if any(out.iterdir()) and not (out / "manifest.json").is_file():
            sys.exit(f"{out} exists and is not an engine: choose another folder")

    release = jdk_release(args.jdk)
    vendor = release.get("IMPLEMENTOR", "unknown")
    if vendor != DISTRIBUTABLE:
        print(f"WARNING: Java by {vendor}: for local tests only, it may NOT be distributed. "
              f"A release needs Eclipse Temurin 21.")
        if args.release:
            sys.exit(1)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    files = slim_languagetool(source, out / "lt")
    minimal_java(args.jdk, out / "jre")
    total = {"lt": size(out / "lt"), "jre": size(out / "jre")}
    (out / "manifest.json").write_text(json.dumps({
        "java": {"vendor": vendor, "version": release["JAVA_VERSION"], "modules": MODULES,
                 "distributable": vendor == DISTRIBUTABLE},
        "bytes": total, "files": files}, indent=1), encoding="utf-8")
    print(f"LanguageTool {total['lt'] / 1e6:.1f} MB + Java {total['jre'] / 1e6:.1f} MB = {sum(total.values()) / 1e6:.1f} MB")
    if sum(total.values()) > MAX_BYTES:
        sys.exit(f"over the limit of {MAX_BYTES / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
