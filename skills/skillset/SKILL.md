---
name: skillset
description: Switches which Agent Skills are active, using named profiles, and reports the token cost of each choice. Use when the user asks to enable, disable or swap skills, set up skills for a project, or cut the context used by installed skills.
---

# skillset

Activate only the skills a task needs. Every installed skill puts its name and description in every session, so fewer active skills leave more context for the work.

## Setup

`pip install git+https://github.com/flaviusfulga/skillset`

## Common requests

- "Which skills cost the most?" Run `skillset list`. Report the total and the largest entries.
- "Add these skills." Run `skillset add <folder-or-checkout>`. Skills go to the library, not live.
- "Make a profile." Run `skillset profile set <name> <skill> <skill> ...`.
- "Switch to profile X." Run `skillset use <profile>`. For one project only, add `--project <path>`.
- "Set up skills for this repo." Run `skillset suggest <path>`, show the ranked list, then run the `use-skills` command it prints after the user agrees.
- "Turn them all off." Run `skillset off`.
- "What is on?" Run `skillset status`.

## Rules

- skillset never touches skills the user installed by hand. Say so if the user worries about losing them.
- Report the token numbers the command prints. Do not estimate them yourself.
- Skills activated with `use` take effect in a new agent session.
