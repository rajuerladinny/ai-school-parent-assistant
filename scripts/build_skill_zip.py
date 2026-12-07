#!/usr/bin/env python3
"""Build the agent-skill zip (SKILL.md at the zip root) for skill marketplaces.

Usage: python scripts/build_skill_zip.py [--out dist/school-parent-assistant-skill.zip]

The zip contains skill/school-parent-assistant/ plus a copy of the app source
(app/, requirements files, LICENSE, README) under app_src/ and the fictional
demo documents under examples/. Only files tracked by git are bundled, so local
databases, keys and caches can never end up in the package.
"""
import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skill" / "school-parent-assistant"
APP_FILES = ["app", "requirements.txt", "requirements-demo.txt", "requirements-rag.txt",
             "LICENSE", "README.md"]
EXAMPLES = ["docs/demo/sunrise-valley-handbook.md", "docs/demo/fee-policy-2026.md"]
MAX_BYTES = 50 * 1024 * 1024


def tracked(paths):
    result = subprocess.run(["git", "ls-files", "-z", "--", *paths], cwd=ROOT,
                            capture_output=True, check=True)
    return [p for p in result.stdout.decode().split("\0") if p]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "dist" / "school-parent-assistant-skill.zip"))
    args = parser.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    entries = []
    for rel in tracked([str(SKILL.relative_to(ROOT))]):
        entries.append((ROOT / rel, Path(rel).relative_to(SKILL.relative_to(ROOT)).as_posix()))
    for rel in tracked(APP_FILES):
        entries.append((ROOT / rel, "app_src/" + rel))
    for rel in tracked(EXAMPLES):
        entries.append((ROOT / rel, "examples/" + Path(rel).name))
    names = {name for _, name in entries}
    if "SKILL.md" not in names:
        sys.exit("SKILL.md is not tracked by git; commit the skill folder first")
    if "app_src/app/main.py" not in names:
        sys.exit("app/main.py missing from the bundle")

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for src, name in sorted(entries, key=lambda e: e[1]):
            zf.write(src, name)
    size = out.stat().st_size
    if size > MAX_BYTES:
        sys.exit(f"{out} is {size} bytes, over the 50 MB limit")
    print(f"Wrote {out} ({len(entries)} files, {size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
