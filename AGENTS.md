# Working on School Parent Assistant

Read PRODUCT_ROADMAP.md and PROGRESS.md before changing circulars. Update the pilot status and test evidence after each milestone. Keep public demo mode read-only and preserve the production checks in app/main.py.

Use synthetic fixtures. Derive the school and role from a verified session. Test another school and another section for any change to the audience. Never publish model output automatically. Parent acknowledgement, task completion, payment and formal consent are separate actions.

Run the focused test command in PROGRESS.md and the existing project tests when available. Record skipped checks explicitly.

The full test command is `python -m pytest -q` (Python 3.12, after `python -m pip install -r requirements.txt`).

## Git

- Work on a branch and open a pull request. Do not push to `main`.
- Commit in the repo owner's name only, with no co-author or tool attribution lines.
- Never commit `.env` files, keys, local databases or build output.

## Handoff between AI tools

This project is worked on from more than one coding agent (Claude Code, Codex). `HANDOFF.md` in the repo root is how one picks up where the other stopped. It is git-ignored: never commit it.

**When you start:** if `HANDOFF.md` exists, read it, then run `git status`, `git diff` and `git log --oneline -5`. If the notes and the code disagree, trust the code and say so. Continue from "Next steps" unless the user asks for something else.

**While you work:** rewrite `HANDOFF.md` after each finished step, and before any long-running task. Do not wait for the end: a usage limit can stop the session without warning. Keep it under 60 lines, replace old notes instead of appending, and never put secrets or personal data in it.

Use this layout:

```markdown
# Handoff
Updated: <date, time, tool> | Branch: <branch>

## Goal
## Done
## In progress (files touched, what is half-finished)
## Decisions (and why)
## Checks run (command and result; say what was not run)
## Next steps (first one specific enough to start at once)
## Blockers or questions for the owner
```
