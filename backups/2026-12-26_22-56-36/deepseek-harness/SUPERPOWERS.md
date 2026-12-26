# Superpowers (installed globally)

- Upstream: https://github.com/obra/superpowers
- Version: v7.1.0 (installed 2026-12-12)
- Location: ~/.dsh/skills/<skill>/SKILL.md — 15 skills, discovered by @deepseek-ai/dsh-skill-filesystem
  (user root, rank 400; available in every project)
- Bootstrap: the "Superpowers" section of ~/.dsh/AGENTS.md
- Companion: darcy-plan-skill lives beside them in the same root

## Harness mapping (DSH)

Superpowers skills are mostly harness-agnostic; where a skill names a generic capability, use:

| Skill wording | DSH tool |
|---|---|
| dispatch a subagent / Task | `subagent` / `subagent_fork`, `send_message`, `list_agents` |
| todo list / TodoWrite / TaskCreate / TaskUpdate | `todo_write` |
| run a command / shell | `pwsh` |
| read / grep / glob a file | `read`, `grep`, `glob` |
| load a skill | `skill` (names are flat: `brainstorming`, not `superpowers:brainstorming`) |

## Update

Download https://codeload.github.com/obra/superpowers/tar.gz/refs/tags/v<X.Y.Z>, extract, then
copy `superpowers-<X.Y.Z>/skills/*` over `~/.dsh/skills/`.

## Uninstall

Delete the 15 Superpowers bundles from `~/.dsh/skills/` and the "Superpowers" section of
`~/.dsh/AGENTS.md`. Keep `darcy-plan-skill` unless you want it gone too.
