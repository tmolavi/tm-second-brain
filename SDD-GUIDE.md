# Spec-Driven Development (SDD) Guide — TM Second Brain

This repository enforces **Spec-Driven Development (SDD)** with [OpenSpec](https://github.com/Fission-AI/OpenSpec).

## SDD Protocol
1. **No Code Without Spec**: Any modification to database schemas, memory indices, or adapter contracts requires a change proposal under `openspec/changes/<change-name>/`.
2. **Four-Artifact Gate**: Every proposal requires `proposal.md`, `specs/`, `design.md`, and `tasks.md`.
3. **Automated Verification**: Run `python3 -m pytest tests/` and `openspec validate <change-name>`.
4. **Promotion**: Once all tasks are complete, execute `openspec archive <change-name> --yes` to promote requirements to `openspec/specs/`.
