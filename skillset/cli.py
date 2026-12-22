from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import Store


def _fmt_tokens(n: int) -> str:
    return f"{n:,}"


def cmd_add(st: Store, a) -> int:
    added = st.add(Path(a.source), force=a.force)
    st.save()
    print(f"Added {len(added)} skill(s) to the library" + (": " + ", ".join(added) if added else ""))
    if not added:
        print("Nothing new. Use --force to replace skills with the same name.")
    return 0


def cmd_list(st: Store, a) -> int:
    lib = st.skills()
    active = set(st.active(a.target, Path(a.project) if a.project else None))
    total = 0
    for name, info in lib.items():
        mark = "*" if name in active else " "
        total += info.always_tokens
        print(f"{mark} {name:<34} ~{info.always_tokens:>4} tok always  ~{info.body_tokens:>6} on trigger")
    print(f"\n{len(lib)} skill(s) in library. All active would cost ~{_fmt_tokens(total)} tokens per session.")
    return 0


def cmd_profile(st: Store, a) -> int:
    if a.action == "list":
        if not st.config["profiles"]:
            print("No profiles yet. Create one: skillset profile set NAME skill1 skill2 ...")
        lib = st.skills()
        for name, skills in sorted(st.config["profiles"].items()):
            cost = sum(lib[s].always_tokens for s in skills if s in lib)
            print(f"{name:<20} {len(skills):>3} skills  ~{cost:>5} tok   {', '.join(skills)}")
        return 0
    if a.action == "set":
        if not a.skills:
            print("Give at least one skill name.", file=sys.stderr)
            return 2
        missing = st.set_profile(a.name, a.skills)
        st.save()
        print(f"Profile '{a.name}' saved with {len(st.config['profiles'][a.name])} skill(s).")
        if missing:
            print("Not in library, skipped: " + ", ".join(missing))
        return 0
    if a.action == "delete":
        if st.config["profiles"].pop(a.name, None) is None:
            print(f"No profile '{a.name}'.", file=sys.stderr)
            return 1
        st.save()
        print(f"Deleted profile '{a.name}'.")
        return 0
    return 2


def cmd_use(st: Store, a) -> int:
    try:
        names = st.resolve(a.profiles)
    except KeyError as e:
        print(f"Unknown profile: {e.args[0]}. See: skillset profile list", file=sys.stderr)
        return 1
    project = Path(a.project) if a.project else None
    added, removed = st.activate(names, a.target, project, copy=a.copy)
    st.save()
    lib = st.skills()
    now = st.active(a.target, project)
    cost = sum(lib[n].always_tokens for n in now if n in lib)
    full = sum(i.always_tokens for i in lib.values())
    print(f"Target: {st.target_path(a.target, project)}")
    print(f"+ {len(added)} added, - {len(removed)} removed, {len(now)} active")
    print(f"Always-loaded cost: ~{_fmt_tokens(cost)} tokens (all {len(lib)} skills: ~{_fmt_tokens(full)}). "
          f"Saved ~{_fmt_tokens(full - cost)} tokens per session.")
    return 0


def cmd_off(st: Store, a) -> int:
    project = Path(a.project) if a.project else None
    _, removed = st.activate([], a.target, project)
    st.save()
    print(f"Removed {len(removed)} skillset-managed skill(s). Skills you installed by hand are untouched.")
    return 0


def cmd_status(st: Store, a) -> int:
    lib = st.skills()
    for target in st.config["targets"]:
        now = st.active(target)
        if now:
            cost = sum(lib[n].always_tokens for n in now if n in lib)
            print(f"{target:<8} {len(now):>3} active  ~{_fmt_tokens(cost)} tok   {', '.join(now)}")
    for key, names in st.state["placed"].items():
        if names and not any(key == str(st.target_path(t)) for t in st.config["targets"]):
            print(f"project  {len(names):>3} active  {key}")
    if not any(st.state["placed"].values()):
        print("No skills activated by skillset yet. Try: skillset use all")
    return 0


def cmd_suggest(st: Store, a) -> int:
    ranked = st.suggest(Path(a.project), a.limit)
    if not ranked:
        print("No library skill matches this project's files.")
        return 0
    for name, score in ranked:
        print(f"{score:>3}  {name}")
    print("\nActivate them: skillset use-skills " + " ".join(n for n, _ in ranked) + f" --project {a.project}")
    return 0


def cmd_use_skills(st: Store, a) -> int:
    lib = st.skills()
    names = [n for n in a.skills if n in lib]
    project = Path(a.project) if a.project else None
    added, removed = st.activate(sorted(set(names)), a.target, project, copy=a.copy)
    st.save()
    print(f"+ {len(added)} added, - {len(removed)} removed in {st.target_path(a.target, project)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="skillset", description=(
        "Keep only the skills you need active. Profiles of Agent Skills for Claude Code, "
        "Codex, Gemini CLI and other agents, with the token cost of each choice."))
    p.add_argument("--version", action="version", version=f"skillset {__version__}")
    p.add_argument("--home", help="Library folder (default ~/.skillset or $SKILLSET_HOME)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def target_opts(sp):
        sp.add_argument("-t", "--target", default="claude", help="claude, codex, gemini, agents (default claude)")
        sp.add_argument("-p", "--project", help="Activate in this project's folder instead of your home folder")

    s = sub.add_parser("add", help="Copy skills from a folder or repo checkout into the library")
    s.add_argument("source")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_add)

    s = sub.add_parser("list", help="Show library skills and their token cost")
    target_opts(s)
    s.set_defaults(fn=cmd_list)

    s = sub.add_parser("profile", help="Create, list or delete profiles")
    s.add_argument("action", choices=["set", "list", "delete"])
    s.add_argument("name", nargs="?")
    s.add_argument("skills", nargs="*")
    s.set_defaults(fn=cmd_profile)

    s = sub.add_parser("use", help="Activate one or more profiles ('all' = whole library)")
    s.add_argument("profiles", nargs="+")
    target_opts(s)
    s.add_argument("--copy", action="store_true", help="Copy instead of symlink")
    s.set_defaults(fn=cmd_use)

    s = sub.add_parser("use-skills", help="Activate exactly these skills")
    s.add_argument("skills", nargs="+")
    target_opts(s)
    s.add_argument("--copy", action="store_true")
    s.set_defaults(fn=cmd_use_skills)

    s = sub.add_parser("off", help="Remove every skill skillset activated in a target")
    target_opts(s)
    s.set_defaults(fn=cmd_off)

    s = sub.add_parser("status", help="Show what is active where")
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("suggest", help="Suggest library skills that fit a project's files")
    s.add_argument("project", nargs="?", default=".")
    s.add_argument("-n", "--limit", type=int, default=10)
    s.set_defaults(fn=cmd_suggest)

    a = p.parse_args(argv)
    if a.cmd == "profile" and a.action in ("set", "delete") and not a.name:
        p.error("profile set/delete needs a NAME")
    st = Store(Path(a.home).expanduser() if a.home else None)
    if getattr(a, "target", None) and a.target not in st.config["targets"]:
        p.error(f"unknown target '{a.target}'. Known: {', '.join(st.config['targets'])}")
    return a.fn(st, a)
