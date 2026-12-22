from pathlib import Path

from skillset.cli import main
from skillset.core import Store


def make_skill(root: Path, name: str, desc: str, body: str = "# Body\n") -> Path:
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {desc}\n---\n{body}")
    return d


def setup(tmp_path):
    src = tmp_path / "src"
    make_skill(src, "pdf-tools", "Fill and merge PDF files. Use when the user works with pdf documents.")
    make_skill(src, "react-ui", "Build React and TypeScript UI components. Use for frontend work.")
    make_skill(src, "sql-helper", "Write and tune SQL queries for postgres databases.")
    st = Store(tmp_path / "home")
    st.config["targets"]["claude"] = str(tmp_path / "claude-skills")
    return st, src


def test_add_and_list(tmp_path):
    st, src = setup(tmp_path)
    assert sorted(st.add(src)) == ["pdf-tools", "react-ui", "sql-helper"]
    assert st.add(src) == []  # no duplicates without --force
    assert set(st.skills()) == {"pdf-tools", "react-ui", "sql-helper"}


def test_profiles_switch_and_leave_manual_skills_alone(tmp_path):
    st, src = setup(tmp_path)
    st.add(src)
    target = Path(st.config["targets"]["claude"])
    make_skill(target, "my-own-skill", "Installed by hand.")
    st.set_profile("web", ["react-ui"])
    st.set_profile("data", ["sql-helper", "pdf-tools"])

    st.activate(st.resolve(["web"]), "claude")
    assert {p.name for p in target.iterdir()} == {"my-own-skill", "react-ui"}

    added, removed = st.activate(st.resolve(["data"]), "claude")
    assert sorted(added) == ["pdf-tools", "sql-helper"] and removed == ["react-ui"]
    assert {p.name for p in target.iterdir()} == {"my-own-skill", "pdf-tools", "sql-helper"}

    st.activate([], "claude")
    assert {p.name for p in target.iterdir()} == {"my-own-skill"}


def test_never_overwrites_existing_folder(tmp_path):
    st, src = setup(tmp_path)
    st.add(src)
    target = Path(st.config["targets"]["claude"])
    make_skill(target, "react-ui", "My own fork.")
    added, _ = st.activate(["react-ui"], "claude")
    assert added == []
    assert "My own fork." in (target / "react-ui" / "SKILL.md").read_text()


def test_project_target_and_copy_mode(tmp_path):
    st, src = setup(tmp_path)
    st.add(src)
    proj = tmp_path / "proj"
    proj.mkdir()
    st.activate(["pdf-tools"], "claude", project=proj, copy=True)
    dest = proj / ".claude" / "skills" / "pdf-tools"
    assert dest.is_dir() and not dest.is_symlink() and (dest / ".skillset").exists()
    st.activate([], "claude", project=proj)
    assert not dest.exists()


def test_suggest_matches_project_files(tmp_path):
    st, src = setup(tmp_path)
    st.add(src)
    proj = tmp_path / "app"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "App.tsx").write_text("export {}")
    (proj / "package.json").write_text("{}")
    names = [n for n, _ in st.suggest(proj)]
    assert names[0] == "react-ui" and "sql-helper" not in names


def test_cli_end_to_end(tmp_path, capsys):
    st, src = setup(tmp_path)
    st.save()
    h = str(tmp_path / "home")
    assert main(["--home", h, "add", str(src)]) == 0
    assert main(["--home", h, "profile", "set", "web", "react-ui", "nope"]) == 0
    assert "skipped: nope" in capsys.readouterr().out
    assert main(["--home", h, "use", "web"]) == 0
    out = capsys.readouterr().out
    assert "1 active" in out and "Saved ~" in out
    assert main(["--home", h, "use", "missing"]) == 1
    assert main(["--home", h, "off"]) == 0
