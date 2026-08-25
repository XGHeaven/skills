# Skills Repository Guide

This repository is a personal collection of hand-maintained Agent Skills. Do not add vendored repositories, generated documentation mirrors, or Git submodules.

## Creating a skill

1. Use a unique `kebab-case` directory name under `skills/`.
2. Add `SKILL.md` with YAML frontmatter containing concise `name` and trigger-oriented `description` fields.
3. Keep `SKILL.md` focused on routing and the essential workflow. Move optional or detailed knowledge into `references/`.
4. Add scripts only when deterministic automation is more reliable than prose. Keep assets and templates in `assets/`.
5. Add the skill to the inventory table in `README.md`.
6. Keep the skill self-contained and avoid dependencies on files outside its directory.

## Validation

Run `pnpm check` before committing. It validates all skills and checks formatting.

For every changed skill, also verify:

- `SKILL.md` frontmatter is valid and its `name` matches the directory.
- The description states what the skill does and when it should trigger.
- All relative links resolve.
- Bundled scripts run successfully and examples are accurate.
- `agents/openai.yaml`, when present, still matches the skill and invokes the correct `$skill-name`.
