#!/usr/bin/env python3
"""Shared task board: hands out tasks, checks who may write where, and lands work on `v2`.

Run only the copy in agent-logs/dev-board/, from your own worktree (branch w/<agent>): the board
lives next to the script, so a copy per worktree would be a board per agent.

- `next`, `land`, `done` and `drop` refuse to run outside w/<agent>: they move branches.
- `next` does not hand out a task while an expired one has uncommitted changes, and says where it
  parked its commits.
- `land` without new commits does not count as an integration.
"""
import argparse, contextlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(os.environ.get("DYSFR_BOARD") or Path(__file__).resolve().parent)
LEASE_S = float(os.environ.get("DYSFR_LEASE", 3 * 3600))
P = {n: ROOT / n for n in ("tasks", "claims", "done", "inbox", "locks", "log")}


def norm_wt(path=None) -> str:
    return os.path.normcase(os.path.abspath(path or os.getcwd()))


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            return bool(ok and code.value == 259)
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def say(agent, text):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", agent)
    with open(P["log"] / f"{safe}.md", "a", encoding="utf-8") as f:
        f.write(f"- {time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")


@contextlib.contextmanager
def mutex(name, wait_s=60, stale_s=60):
    path, end, me = P["locks"] / f".{name}", time.time() + wait_s, os.getpid()
    holder = path / "holder.json"
    while True:
        try:
            path.mkdir()
            holder.write_text(json.dumps({"pid": me, "ts": time.time()}), encoding="utf-8")
            break
        except (FileExistsError, PermissionError):
            with contextlib.suppress(OSError, ValueError):
                if time.time() - path.stat().st_mtime > stale_s:
                    dead = True
                    if holder.is_file():
                        info = json.loads(holder.read_text(encoding="utf-8"))
                        dead = not pid_alive(int(info.get("pid", 0)))
                    if dead:
                        shutil.rmtree(path, ignore_errors=True)
            if time.time() > end:
                sys.exit(f"ERROR: {name} ocupado desde hace mas de {wait_s:.0f} s. Reintenta; no lo borres a mano.")
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError, ValueError):
            if not holder.is_file() or json.loads(holder.read_text(encoding="utf-8")).get("pid") == me:
                shutil.rmtree(path, ignore_errors=True)


def awake() -> float:
    if os.environ.get("DYSFR_AWAKE"):
        return float(os.environ["DYSFR_AWAKE"])
    if os.name == "nt":
        import ctypes
        t = ctypes.c_ulonglong()
        ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(t))
        return t.value / 1e7
    return time.monotonic()


def stamp(folder, **data):
    tmp = folder / "owner.tmp"
    tmp.write_text(json.dumps({**data, "beat": awake()}), encoding="utf-8")
    tmp.replace(folder / "owner.json")


def idle_s(owner: dict) -> float:
    now, beat = awake(), float(owner.get("beat", 0))
    return now - beat if now >= beat else now


def norm_touch(raw: str) -> str:
    neg = raw.strip().startswith("!")
    t = raw.strip().lstrip("!").replace("\\", "/").strip()
    while t.startswith("./"):
        t = t[2:]
    t = t.rstrip("/*")
    base = "" if t in {".", ""} else t
    return ("!" + base) if neg and base else base


def split_touches(touches: list[str]) -> tuple[list[str], list[str]]:
    pos = [t for t in touches if not t.startswith("!")] or [""]
    neg = [t[1:] for t in touches if t.startswith("!") and len(t) > 1]
    return pos, neg


def tasks():
    out = {}
    for f in sorted(P["tasks"].glob("*.md")):
        head = dict(re.findall(r"^(track|deps|touches|prio):[ \t]*(.*)$", f.read_text(encoding="utf-8-sig"), re.M))
        ls = lambda k: [x for x in re.split(r"[,\s]+", head.get(k, "")) if x and x != "-"]
        raw_touches = ls("touches")
        out[f.stem] = {
            "id": f.stem,
            "file": f,
            "track": head.get("track", "").strip().lower(),
            "deps": ls("deps"),
            "touches": [norm_touch(t) for t in raw_touches] if raw_touches else [""],
            "prio": int(head.get("prio") or 50),
        }
    return out


def claims():
    out = {}
    for d in P["claims"].iterdir():
        with contextlib.suppress(OSError, ValueError):
            oj = d / "owner.json"
            c = json.loads(oj.read_text(encoding="utf-8"))
            c["idle"] = idle_s(c)
            out[d.name] = c
    return out


def overlap(a, b):
    pa, na = split_touches(a)
    pb, nb = split_touches(b)
    for x in pa:
        for y in pb:
            if x == "" or y == "" or x == y:
                return True
            if x.startswith(y + "/") and not any(x == n or x.startswith(n + "/") for n in nb):
                return True
            if y.startswith(x + "/") and not any(y == n or y.startswith(n + "/") for n in na):
                return True
    return False


def path_allowed(rel_path: str, touches: list[str]) -> bool:
    p = norm_touch(rel_path)
    pos, neg = split_touches(touches)
    if any(p == n or p.startswith(n + "/") for n in neg):
        return False
    return any(t == "" or p == t or p.startswith(t + "/") for t in pos)


def finished():
    return {f.stem for f in P["done"].glob("*.json")}


def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        sys.exit(f"ERROR git {' '.join(args)}:\n{r.stderr.strip()}")
    return r


def inside_git_worktree() -> bool:
    return git("rev-parse", "--is-inside-work-tree", check=False).returncode == 0


def own_branch(agent: str):
    """Lo que mueve ramas solo se permite en el worktree propio: nunca en la copia principal."""
    b = git("symbolic-ref", "--short", "-q", "HEAD", check=False).stdout.strip()
    if b != f"w/{agent}":
        sys.exit(f"ERROR: esta carpeta es otro worktree o rama ({b or 'HEAD desacoplado, o fuera de Git'}), no 'w/{agent}'. Entra en tu worktree y repite. No se ha tocado nada.")


def cmd_next(a):
    own_branch(a.agent)
    # Si este worktree tenia commits huerfanos de una tarea caducada previamente, apartarlos antes de empezar otra
    parked_orphan = ""
    if inside_git_worktree() and git("rev-parse", "--verify", a.base, check=False).returncode == 0:
        with mutex("board"):
            C_pre = claims()
            still_has = any(c.get("agent") == a.agent and c["idle"] <= LEASE_S for c in C_pre.values())
        if not still_has:
            if git("status", "--porcelain").stdout.strip():
                sys.exit("ERROR: hay cambios sin confirmar de una tarea que ya no es tuya. Confirmalos con git commit y repite next: los apartare en una rama.")
            orphan_commits = git("log", "--format=%h", f"{a.base}..HEAD").stdout.split()
            if orphan_commits:
                parked_orphan = f"parked/orphan-{a.agent}-{time.strftime('%m%d%H%M%S')}"
                git("branch", parked_orphan)
                git("reset", "--hard", a.base)

    with mutex("board"):
        T, C, D = tasks(), claims(), finished()
        for tid, c in list(C.items()):
            if c["idle"] > LEASE_S:
                shutil.rmtree(P["claims"] / tid, ignore_errors=True)
                C.pop(tid)
                say(a.agent, f"RECUPERA {tid}, abandonada por {c['agent']} (revisa su rama antes de rehacer)")
        mine = [(t, c) for t, c in C.items() if c["agent"] == a.agent]
        if mine:
            tid, c = mine[0]
            wt_note = f" en {c.get('worktree')}" if c.get("worktree") and c.get("worktree") != norm_wt() else ""
            sys.exit(f"Ya tienes {tid}{wt_note}. Cierrala con done o sueltala con drop antes de coger otra.")
        busy = [T[t]["touches"] for t in C if t in T]
        want_track = (a.track or "").strip().lower()
        ready = [
            t for t in T.values()
            if t["id"] not in D and t["id"] not in C and set(t["deps"]) <= D
            and (not want_track or t["track"] == want_track)
            and not any(overlap(t["touches"], b) for b in busy)
        ]
        if not ready:
            print("NADA LISTO" + (f" en {want_track}: prueba sin --track para ayudar en otro" if want_track else ""))
            return
        t = min(ready, key=lambda t: (t["prio"], t["id"]))
        d = P["claims"] / t["id"]
        d.mkdir()
        stamp(d, agent=a.agent, worktree=norm_wt(), since=time.time(), landed=0)
    if parked_orphan:
        say(a.agent, f"APARTA commits huerfanos previos en {parked_orphan}")
        print(f"Tus commits anteriores estan en {parked_orphan} (recuperalos con git cherry-pick si sirven para esta tarea).")
    say(a.agent, f"COGE {t['id']}")
    shown = [x or "." for x in t["touches"]]
    print(f"TAREA {t['id']}\nLee: {t['file']}\nPuedes escribir en: {', '.join(shown)}")


def owned(agent: str, task_id: str | None = None, check_wt: bool = False):
    C = claims()
    if task_id is None:
        matches = [tid for tid, c in C.items() if c.get("agent") == agent]
        if not matches:
            sys.exit(f"ERROR: {agent} no tiene ninguna tarea activa en el tablero.")
        task_id = matches[0]
    f = P["claims"] / task_id / "owner.json"
    if not f.is_file():
        sys.exit(f"ERROR: {task_id} no esta asignada (pudo caducar o cerrarse).")
    info = json.loads(f.read_text(encoding="utf-8"))
    if info.get("agent") != agent:
        sys.exit(f"ERROR: {task_id} pertenece a {info.get('agent')}, no a {agent}.")
    if check_wt and info.get("worktree") and info["worktree"] != norm_wt():
        sys.exit(f"ERROR: {task_id} fue reclamada desde otro worktree ({info['worktree']}). Usa un nombre --agent unico por worktree.")
    return task_id, f


def cmd_beat(a):
    with mutex("board"):
        _, f = owned(a.agent, a.task)
        stamp(f.parent, **json.loads(f.read_text(encoding="utf-8")))
    print("ok")


def pending(base) -> list[str]:
    if git("status", "--porcelain").stdout.strip():
        sys.exit("ERROR: hay cambios sin confirmar en este worktree. Confirmalos antes de cerrar o soltar.")
    return git("log", "--format=%h", f"{base}..HEAD").stdout.split()


def cmd_done(a):
    own_branch(a.agent)
    with mutex("board"):
        tid, claim_file = owned(a.agent, a.task, check_wt=True)
        info = json.loads(claim_file.read_text(encoding="utf-8"))
        if pending(a.base):
            sys.exit(f"ERROR: tienes trabajo sin integrar en '{a.base}'. Ejecuta land antes de cerrar {tid}.")
        if not a.no_code and int(info.get("landed", 0)) < 1:
            sys.exit(f"ERROR: no has integrado ningun commit con `land` en {tid}. Usa `--no-code` solo si la tarea no cambia archivos.")
        tmp = P["done"] / f"{tid}.tmp"
        tmp.write_text(json.dumps({"agent": a.agent, "at": time.time(), "note": a.note}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(P["done"] / f"{tid}.json")
        shutil.rmtree(P["claims"] / tid, ignore_errors=True)
    say(a.agent, f"TERMINA {a.task}: {a.note}")
    print("Cerrada. Pide otra con next.")


def cmd_drop(a):
    own_branch(a.agent)
    with mutex("board"):
        tid, _ = owned(a.agent, a.task, check_wt=True)
        parked = ""
        if pending(a.base):
            parked = f"parked/{tid}-{a.agent}-{time.strftime('%m%d%H%M%S')}"
            git("branch", parked)
            git("reset", "--hard", a.base)
        shutil.rmtree(P["claims"] / tid, ignore_errors=True)
    say(a.agent, f"SUELTA {tid}: {a.note}" + (f" (trabajo a medias en {parked})" if parked else ""))
    print("Devuelta al tablero." + (f" Tu trabajo a medias esta en {parked}." if parked else ""))


def cmd_ask(a):
    to = a.to.strip().lower()
    f = P["inbox"] / to / f"{time.strftime('%m%d-%H%M%S')}-{a.agent}-{os.getpid()}.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"# De {a.agent} para {to}\n\n{a.q}\n\n**Mientras tanto hago:** {a.meanwhile}\n\nRespuesta:\n", encoding="utf-8")
    say(a.agent, f"PREGUNTA a {to}: {a.q}")
    print(f"{f}\nNo esperes la respuesta: sigue con tu supuesto.")


def cmd_inbox(a):
    track = a.track.strip().lower()
    for f in sorted((P["inbox"] / track).glob("*.md")):
        print(("[ ] " if f.read_text(encoding="utf-8").rstrip().endswith("Respuesta:") else "[x] ") + str(f))


def cmd_lock(a):
    d = P["locks"] / a.name
    with mutex("board"):
        if d.exists():
            who = json.loads((d / "owner.json").read_text(encoding="utf-8"))
            if idle_s(who) < LEASE_S:
                sys.exit(f"OCUPADO por {who['agent']}. No esperes: haz otra parte de tu tarea y vuelve.")
            shutil.rmtree(d, ignore_errors=True)
        d.mkdir()
        stamp(d, agent=a.agent, worktree=norm_wt())
    print("TUYO. Sueltalo con unlock en cuanto acabes.")


def cmd_unlock(a):
    d = P["locks"] / a.name
    with mutex("board"):
        if d.exists() and json.loads((d / "owner.json").read_text(encoding="utf-8"))["agent"] == a.agent:
            shutil.rmtree(d, ignore_errors=True)
            print("libre")
        else:
            sys.exit("ERROR: no era tuyo.")


def ensure_base_not_checked_out(base: str):
    target_ref = f"refs/heads/{base}"
    cur_wt = None
    for line in git("worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            cur_wt = line[len("worktree "):].strip()
        elif line.startswith("branch ") and line[len("branch "):].strip() == target_ref:
            if norm_wt(cur_wt) != norm_wt():
                sys.exit(
                    f"ERROR: la rama base '{base}' esta activa (checked out) en {cur_wt}.\n"
                    f"Ejecuta alli `git checkout --detach` para que los worktrees puedan integrar en '{base}'."
                )


def cmd_land(a):
    own_branch(a.agent)
    with mutex("board"):
        tid, claim_file = owned(a.agent, a.task, check_wt=True)
        T = tasks()
        if tid not in T:
            sys.exit(f"ERROR: la tarea {tid} no existe en tasks/.")
        allowed_touches = T[tid]["touches"]
        stamp(claim_file.parent, **json.loads(claim_file.read_text(encoding="utf-8")))

    git_dir = Path(git("rev-parse", "--git-dir").stdout.strip())
    if (git_dir / "rebase-merge").exists() or (git_dir / "rebase-apply").exists():
        git("rebase", "--abort", check=False)

    if git("status", "--porcelain").stdout.strip():
        sys.exit("ERROR: hay cambios sin confirmar o archivos sin seguimiento no ignorados en este worktree.")

    ensure_base_not_checked_out(a.base)
    orig_head = git("rev-parse", "HEAD").stdout.strip()

    with mutex("land", wait_s=a.wait, stale_s=900):
        owned(a.agent, tid, check_wt=True)
        if git("rebase", a.base, check=False).returncode:
            files = git("diff", "--name-only", "--diff-filter=U").stdout.split()
            git("rebase", "--abort", check=False)
            sys.exit(f"CONFLICTO en {files}. Rebasa tu rama sobre {a.base}, resuelvelo y repite. No se integro nada.")

        if not git("log", "--format=%h", f"{a.base}..HEAD").stdout.strip():
            sys.exit(f"NADA QUE INTEGRAR: no hay commits nuevos sobre {a.base}.")
        changed = [f for f in git("diff", "--name-only", "--no-renames", "-z", f"{a.base}...HEAD").stdout.split("\0") if f.strip()]
        forbidden = [f for f in changed if not path_allowed(f, allowed_touches)]
        if forbidden:
            git("reset", "--hard", orig_head, check=False)
            sys.exit(
                f"VIOLACION DE PROPIEDAD en {tid}: modificaste {forbidden}, fuera de touches={[x or '.' for x in allowed_touches]}. "
                "Revierte esos archivos y usa `ask` si necesitas un cambio en otro track."
            )

        if a.gate and subprocess.run(a.gate, shell=True).returncode:
            sys.exit("LA PRUEBA FALLA tras juntar tu trabajo con el de los demas. No se integro nada.")

        git("push", ".", f"HEAD:refs/heads/{a.base}")
        with mutex("board"):
            _, cf = owned(a.agent, tid, check_wt=True)
            info = json.loads(cf.read_text(encoding="utf-8"))
            info["landed"] = int(info.get("landed", 0)) + 1
            stamp(cf.parent, **info)
    say(a.agent, f"INTEGRA ({tid}) {git('log', '-1', '--format=%h %s').stdout.strip()}")
    print("Integrado.")


def cmd_status(a):
    with mutex("board"):
        T, C, D = tasks(), claims(), finished()
    print(f"{len(D)} hechas, {len(C)} en curso, {len(T) - len(D) - len(C)} por hacer")
    for t, c in sorted(C.items()):
        print(f"  EN CURSO {t} -> {c['agent']} (ultimo latido hace {c['idle'] / 60:.0f} min)")
    for t in sorted(T.values(), key=lambda t: (t["prio"], t["id"])):
        if t["id"] not in D and t["id"] not in C:
            miss = sorted(set(t["deps"]) - D)
            print(f"  {'ESPERA ' + ','.join(miss) if miss else 'LISTA'}  {t['id']} [{t['track']}]")


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    for d in P.values():
        d.mkdir(parents=True, exist_ok=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    spec = {
        "next": ["agent", "track?"],
        "beat": ["agent", "task?"],
        "done": ["agent", "task", "note"],
        "drop": ["agent", "task", "note"],
        "ask": ["agent", "to", "q", "meanwhile"],
        "inbox": ["track"],
        "lock": ["agent", "name"],
        "unlock": ["agent", "name"],
        "land": ["agent", "task?", "gate?"],
        "status": [],
    }
    for name, opts in spec.items():
        p = sub.add_parser(name)
        p.set_defaults(run=globals()[f"cmd_{name}"])
        for o in opts:
            p.add_argument(f"--{o.rstrip('?')}", required=not o.endswith("?"))
    for c in ("next", "land", "done", "drop"):
        sub.choices[c].add_argument("--base", default="v2")
    sub.choices["done"].add_argument("--no-code", action="store_true")
    sub.choices["land"].add_argument("--wait", type=float, default=600)
    a = ap.parse_args()
    a.run(a)


if __name__ == "__main__":
    main()
