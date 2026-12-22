# skillset

**Keep only the Agent Skills you need active. Switch them with profiles. See the tokens you save.**

Works with Claude Code, Codex, Gemini CLI and any agent that reads `SKILL.md` folders.
Zero dependencies. Never touches skills you installed by hand.

```
$ skillset add ~/src/MengTo-Skills
Added 310 skill(s) to the library

$ skillset list | tail -1
310 skill(s) in library. All active would cost ~31,935 tokens per session.

$ skillset profile set 3d 3d-cloth-material 3d-falling-leaves 3d-floorplan-intro ...
$ skillset use 3d
+ 6 added, - 0 removed, 6 active
Always-loaded cost: ~523 tokens (all 310 skills: ~31,935). Saved ~31,412 tokens per session.
```

## Why

Skill collections are the most-starred repos on GitHub right now, and installing one is one `cp -r` away.
Every installed skill puts its name and description into **every** session. Install a 310-skill collection and
~32,000 tokens are gone before you type, around a sixth of a 200k context window. The agent also has more
look-alike skills to pick from, so it picks the wrong one more often.

You rarely need more than a dozen skills for one task. skillset keeps the rest in a library and activates
only the set you choose.

## Install

```bash
pip install git+https://github.com/flaviusfulga/skillset
```

## Usage

```bash
skillset add <folder-or-repo-checkout>      # copy skills into your library (~/.skillset/library)
skillset list                               # every skill with its token cost, * = active
skillset profile set web react-ui tailwind playwright
skillset profile set docs pdf docx xlsx
skillset use web                            # make exactly these active in ~/.claude/skills
skillset use web docs                       # combine profiles
skillset use all                            # whole library
skillset use web --project .                # activate in ./.claude/skills for this repo only
skillset use web -t codex                   # other agents: claude, codex, gemini, agents
skillset suggest .                          # rank library skills against this repo's files
skillset status                             # what is active where, and its cost
skillset off                                # remove everything skillset activated
```

Skills are symlinked from the library. Use `--copy` where symlinks are not allowed. Set `SKILLSET_HOME` to move
the library.

## Safety

- skillset tracks what it placed in each target and only removes those entries.
- A folder with the same name that you created yourself is never overwritten.
- Pair it with [skillcheck](https://github.com/flaviusfulga/SkillCheck) to scan skills before they enter the library.

## Use it as a skill

Copy `skills/skillset/` into your agent's skills folder. Then ask "switch to my web profile" or "set up skills
for this repo" and the agent runs skillset for you.

## How it compares

| | skillset | Copying folders by hand | Installing a whole collection |
|---|---|---|---|
| Switch sets in one command | yes | no | no |
| Per-project activation | yes | manual | no |
| Token cost per skill and per profile | yes | no | no |
| Leaves hand-installed skills alone | yes | yes | n/a |
| Suggests skills from project files | yes | no | no |

## Roadmap

- `skillset add gh:owner/repo` straight from GitHub
- Auto-switch profile when you `cd` into a project
- Run skillcheck automatically on `add`

## Contributing

```bash
pip install -e ".[dev]"
pytest -q
```

## License

MIT
