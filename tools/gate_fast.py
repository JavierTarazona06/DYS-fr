"""Fast gate, for before joining a change: at most 45 s. All the checks run at the same time.

- tests/v2 in Python, without the ones marked `slow`, and in JavaScript.
- src/dysfr/core and contracts.py import only the standard library.
- 12 sentences through the whole corrector, over the shared LanguageTool (it is started if nobody did).
"""
from __future__ import annotations

import ast
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dev_lt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GROUPS = 3
# (sentence, corrected sentence): the same twice when there is nothing to correct.
SENTENCES = (
    ("Je sui content de te voir.", "Je suis content de te voir."),
    ("Il ne vient jamai le lundi.", "Il ne vient jamais le lundi."),
    ("Nous avons mangé une pome rouge.", "Nous avons mangé une pomme rouge."),
    ("Les enfants joue dans la cour.", "Les enfants jouent dans la cour."),
    ("Elle a acheter du pain.", "Elle a acheté du pain."),
    ("Le chien dor sur le tapis.", "Le chien dort sur le tapis."),
    ("Ma seur habite à Lyon.", "Ma sœur habite à Lyon."),
    ("On va a la plage demain.", "On va à la plage demain."),
    ("J'ai oublié mon cahié à la maison.", "J'ai oublié mon cahier à la maison."),
    ("Le chat dort sur le canapé.",) * 2,
    ("Nous partons demain matin à huit heures.",) * 2,
    ("Paul et Marie habitent à Bordeaux.",) * 2,
)


def run(*command: str, empty_ok: bool = False) -> str:
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    # pytest ends with 5 when every test of the group is marked slow.
    return "" if done.returncode == 0 or (empty_ok and done.returncode == 5) else (done.stdout + done.stderr)[-6000:]


def python_tests(group: int) -> str:
    """The files dealt like cards, so a new one always falls into some group."""
    files = sorted(str(path.relative_to(ROOT)) for path in (ROOT / "tests/v2").rglob("test_*.py"))[group::GROUPS]
    if not files:
        return ""
    return run(sys.executable, "-m", "pytest", *files, "-q", "-x", "-m", "not slow", "-p", "no:cacheprovider", empty_ok=True)


def javascript_tests() -> str:
    return run("node", "--test", "--test-reporter=dot", "tests/v2/**/*.test.js")


def purity() -> str:
    allowed = sys.stdlib_module_names | {"dysfr"}
    wrong = []
    for path in [ROOT / "src/dysfr/contracts.py", *(ROOT / "src/dysfr/core").rglob("*.py")]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), str(path))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else [])
            for name in names:
                inside = name.split(".")[0] == "dysfr" and not name.startswith(("dysfr.core", "dysfr.contracts"))
                if name.split(".")[0] not in allowed or (inside and name != "dysfr"):
                    wrong.append(f"{path.relative_to(ROOT)}:{node.lineno} imports {name}")
    return "\n".join(wrong)


def corrector() -> str:
    dev_lt.start()
    os.environ |= {"DYSFR_LT_URL": dev_lt.URL, "DYSFR_ASSETS": str(dev_lt.ASSETS)}
    sys.path.insert(0, str(ROOT / "src"))
    from dysfr.app.build import ready
    from dysfr.core.render import render
    pipeline, wrong = ready(), []
    for text, right in SENTENCES:
        result = pipeline.base("gate", 1, text)
        got = render(text, result.applied)
        if got != right or result.doubtful:
            wrong.append(f"{text!r} -> {got!r}, doubts {[(e.original, e.replacement) for e in result.doubtful]}")
    return "\n".join(wrong)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    checks = {f"python_tests {n + 1}/{GROUPS}": partial(python_tests, n) for n in range(GROUPS)}
    checks |= {check.__name__: check for check in (javascript_tests, purity, corrector)}
    began = time.perf_counter()

    def timed(check):
        t = time.perf_counter()
        try:
            problem = check()
        except (Exception, SystemExit) as error:
            problem = f"{type(error).__name__}: {error}"
        return problem, time.perf_counter() - t

    with ThreadPoolExecutor(len(checks)) as pool:
        results = list(pool.map(timed, checks.values()))
    for name, (problem, seconds) in zip(checks, results):
        print(f"{'FAIL' if problem else 'ok':4} {name} ({seconds:.1f} s)")
        if problem:
            print(problem)
    print(f"gate: {time.perf_counter() - began:.1f} s")
    sys.exit(any(problem for problem, _ in results))


if __name__ == "__main__":
    main()
