"""One Git worktree per agent, on branch w/<agent> cut from v2. Existing ones are left alone.

    python tools/make_worktrees.py [agent ...]
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

MAIN = Path(os.environ.get("DYSFR_MAIN", "Z:/Proyectos/Data/DYS-fr"))
AGENTS = ("coord", "motor", "calidad", "escritorio")


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(MAIN), *args], capture_output=True, text=True, encoding="utf-8")


def main() -> None:
    # `board.py land` pushes to v2, and Git refuses while any worktree has it checked out.
    if "branch refs/heads/v2" in git("worktree", "list", "--porcelain").stdout.splitlines():
        sys.exit("v2 is checked out somewhere: run `git checkout --detach` there first.")
    for agent in sys.argv[1:] or AGENTS:
        folder, branch = MAIN.parent / "DYS-fr-wt" / agent, f"w/{agent}"
        if folder.exists():
            print(f"{agent}: already in {folder}")
            continue
        known = git("rev-parse", "--verify", "-q", f"refs/heads/{branch}").returncode == 0
        made = git("worktree", "add", *([str(folder), branch] if known else ["-b", branch, str(folder), "v2"]))
        if made.returncode:
            sys.exit(f"{agent}: {made.stderr.strip()}")
        print(f"{agent}: {folder} on {branch}")


if __name__ == "__main__":
    main()
