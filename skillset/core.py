"""skillset core: a library of skills, named profiles, and agent targets.

Layout (default home: ~/.skillset, override with SKILLSET_HOME):
    library/<skill-name>/SKILL.md   every skill you own, active or not
    config.json                      profiles and targets
    state.json                       which skills skillset placed in which target

skillset only ever touches entries it created itself. Skills you installed
by hand in a target folder are left alone.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TARGETS = {
    "claude": "~/.claude/skills",
    "codex": "~/.codex/skills",
    "gemini": "~/.gemini/skills",
    "agents": "~/.agents/skills",
}
FRONT_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)


def home() -> Path:
    return Path(os.environ.get("SKILLSET_HOME", "~/.skillset")).expanduser()


def tokens(text: str) -> int:
    return round(len(text) / 4)


@dataclass
class SkillInfo:
    name: str
    description: str
    path: Path
    body_tokens: int

    @property
    def always_tokens(self) -> int:
        return tokens(self.name + self.description)


def read_skill(path: Path) -> SkillInfo | None:
    md = path / "SKILL.md"
    if not md.is_file():
        return None
    raw = md.read_text(encoding="utf-8", errors="replace")
    name, desc, body = path.name, "", raw
    m = FRONT_RE.match(raw)
    if m:
        body = m.group(2)
        lines = m.group(1).splitlines()
        i = 0
        while i < len(lines):
            mm = re.match(r"^(name|description)\s*:\s*(.*)$", lines[i])
            if mm:
                val = mm.group(2).strip()
                if val in ("|", ">", "|-", ">-", ""):
                    block = []
                    i += 1
                    while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                        block.append(lines[i].strip())
                        i += 1
                    val = " ".join(b for b in block if b)
                    i -= 1
                val = val.strip("\"'")
                if mm.group(1) == "name":
                    name = val or name
                else:
                    desc = val
            i += 1
    return SkillInfo(name=name, description=desc, path=path, body_tokens=tokens(body))


class Store:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else home()
        self.library = self.root / "library"
        self.config_file = self.root / "config.json"
        self.state_file = self.root / "state.json"
        self.library.mkdir(parents=True, exist_ok=True)
        self.config = self._load(self.config_file, {"profiles": {}, "targets": dict(DEFAULT_TARGETS)})
        self.state = self._load(self.state_file, {"placed": {}})

    @staticmethod
    def _load(path: Path, default: dict) -> dict:
        if path.is_file():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return default

    def save(self) -> None:
        self.config_file.write_text(json.dumps(self.config, indent=2) + "\n", encoding="utf-8")
        self.state_file.write_text(json.dumps(self.state, indent=2) + "\n", encoding="utf-8")

    # library -------------------------------------------------------------
    def skills(self) -> dict[str, SkillInfo]:
        out = {}
        for d in sorted(self.library.iterdir()):
            if d.is_dir():
                info = read_skill(d)
                if info:
                    out[d.name] = info
        return out

    def add(self, source: Path, force: bool = False) -> list[str]:
        """Copy every skill folder found under source into the library."""
        source = Path(source).expanduser()
        found = [source] if (source / "SKILL.md").is_file() else sorted(
            {p.parent for p in source.rglob("SKILL.md") if ".git" not in p.parts})
        added = []
        for src in found:
            dest = self.library / src.name
            if dest.exists():
                if not force:
                    continue
                shutil.rmtree(dest)
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git"))
            added.append(src.name)
        return added

    def remove(self, name: str) -> bool:
        d = self.library / name
        if not d.is_dir():
            return False
        for profile in self.config["profiles"].values():
            if name in profile:
                profile.remove(name)
        shutil.rmtree(d)
        return True

    # profiles ------------------------------------------------------------
    def set_profile(self, name: str, skills: list[str]) -> list[str]:
        lib = self.skills()
        missing = [s for s in skills if s not in lib]
        self.config["profiles"][name] = sorted(s for s in set(skills) if s in lib)
        return missing

    def resolve(self, profiles: list[str]) -> list[str]:
        names: set[str] = set()
        for p in profiles:
            if p == "all":
                names |= set(self.skills())
            elif p in self.config["profiles"]:
                names |= set(self.config["profiles"][p])
            else:
                raise KeyError(p)
        return sorted(names)

    # activation ----------------------------------------------------------
    def target_path(self, target: str, project: Path | None = None) -> Path:
        if project is not None:
            sub = {"claude": ".claude/skills", "codex": ".codex/skills",
                   "gemini": ".gemini/skills", "agents": ".agents/skills"}.get(target, f".{target}/skills")
            return (Path(project) / sub).resolve()
        return Path(self.config["targets"][target]).expanduser()

    def activate(self, names: list[str], target: str, project: Path | None = None,
                 copy: bool = False) -> tuple[list[str], list[str]]:
        """Make exactly `names` the skillset-managed skills in the target. Returns (added, removed)."""
        dest = self.target_path(target, project)
        dest.mkdir(parents=True, exist_ok=True)
        key = str(dest)
        placed: list[str] = self.state["placed"].get(key, [])
        removed = []
        for n in placed:
            if n not in names:
                p = dest / n
                if p.is_symlink() or p.is_file():
                    p.unlink()
                elif p.is_dir() and (p / ".skillset").exists():
                    shutil.rmtree(p)
                removed.append(n)
        added, now = [], [n for n in placed if n in names]
        for n in names:
            p = dest / n
            if n in now:
                continue
            if p.exists() or p.is_symlink():
                continue  # a skill the user installed by hand: never overwrite
            src = self.library / n
            if copy:
                shutil.copytree(src, p)
                (p / ".skillset").write_text("managed by skillset\n")
            else:
                try:
                    p.symlink_to(src, target_is_directory=True)
                except OSError:  # Windows without symlink rights
                    shutil.copytree(src, p)
                    (p / ".skillset").write_text("managed by skillset\n")
            added.append(n)
            now.append(n)
        self.state["placed"][key] = sorted(now)
        return added, removed

    def active(self, target: str, project: Path | None = None) -> list[str]:
        return self.state["placed"].get(str(self.target_path(target, project)), [])

    # suggestions -----------------------------------------------------------
    def suggest(self, project: Path, limit: int = 10) -> list[tuple[str, int]]:
        """Rank library skills by how well their description matches the project's files."""
        signals = project_signals(Path(project))
        scored = []
        for name, info in self.skills().items():
            words = set(re.findall(r"[a-z0-9+#.]+", (info.name + " " + info.description).lower()))
            score = sum(w in words for w in signals)
            if score:
                scored.append((name, score))
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored[:limit]


EXT_SIGNALS = {
    ".py": ["python", "pytest", "django", "flask", "fastapi"], ".ts": ["typescript", "node", "react"],
    ".tsx": ["react", "typescript", "frontend", "ui"], ".js": ["javascript", "node"], ".go": ["go", "golang"],
    ".rs": ["rust", "cargo"], ".java": ["java", "spring"], ".kt": ["kotlin", "android"], ".swift": ["swift", "ios"],
    ".rb": ["ruby", "rails"], ".php": ["php", "laravel"], ".sql": ["sql", "database", "postgres"],
    ".md": ["docs", "markdown", "writing"], ".ipynb": ["jupyter", "notebook", "data"], ".tf": ["terraform", "aws", "infra"],
    ".css": ["css", "design", "ui"], ".html": ["html", "web", "frontend"], ".xlsx": ["excel", "xlsx", "spreadsheet"],
    ".pdf": ["pdf"], ".docx": ["docx", "word"], ".pptx": ["pptx", "slides", "presentation"],
}
FILE_SIGNALS = {
    "package.json": ["node", "npm", "javascript"], "Dockerfile": ["docker", "container"],
    "pyproject.toml": ["python"], "Cargo.toml": ["rust"], "go.mod": ["go"], ".github": ["github", "ci", "actions"],
    "next.config.js": ["next.js", "nextjs", "react"], "playwright.config.ts": ["playwright", "testing", "browser"],
}


def project_signals(project: Path, max_files: int = 5000) -> set[str]:
    signals: set[str] = set()
    for i, p in enumerate(project.rglob("*")):
        if i > max_files:
            break
        if any(part in (".git", "node_modules", ".venv", "venv", "dist", "build") for part in p.parts):
            continue
        signals.update(FILE_SIGNALS.get(p.name, []))
        signals.update(EXT_SIGNALS.get(p.suffix.lower(), []))
    return signals
