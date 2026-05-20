#!/usr/bin/env bash
# Install the Databricks Asset Bundle skill suite for Claude Code.
# Safe to re-run: idempotent symlinks and hook registration.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILLS_DIR="$HOME/.claude/skills"
HOOKS_DIR="$HOME/.claude/dab-hooks"
SETTINGS="$HOME/.claude/settings.json"

echo "Installing DAB skill suite from: $REPO_DIR"
echo ""

# ── 1. Symlink skills ─────────────────────────────────────────────────────────
mkdir -p "$SKILLS_DIR"

for skill in dab-doctor dab-deploy dab-scaffold; do
  src="$REPO_DIR/skills/$skill"
  target="$SKILLS_DIR/$skill"

  if [ ! -d "$src" ]; then
    echo "  WARN: skill source not found: $src — skipping"
    continue
  fi

  if [ -L "$target" ]; then
    rm "$target"
  elif [ -e "$target" ]; then
    echo "  WARN: $target exists and is not a symlink — skipping. Remove it manually to install."
    continue
  fi

  ln -s "$src" "$target"
  echo "  Linked: ~/.claude/skills/$skill"
done

# ── 2. Install hook script ────────────────────────────────────────────────────
mkdir -p "$HOOKS_DIR"
cp "$REPO_DIR/hooks/validate-on-save.py" "$HOOKS_DIR/validate-on-save.py"
chmod +x "$HOOKS_DIR/validate-on-save.py"
echo "  Hook installed: ~/.claude/dab-hooks/validate-on-save.py"

# ── 3. Register hook in settings.json ────────────────────────────────────────
python3 - <<PYEOF
import json
import os
import sys

settings_path = os.path.expanduser("~/.claude/settings.json")
hooks_dir = os.path.expanduser("~/.claude/dab-hooks")
hook_script = os.path.join(hooks_dir, "validate-on-save.py")

new_hook_entry = {
    "matcher": "Edit|Write|MultiEdit",
    "hooks": [{
        "type": "command",
        "command": f"python3 {hook_script}",
        "timeout": 20
    }]
}

if os.path.exists(settings_path):
    with open(settings_path) as f:
        try:
            settings = json.load(f)
        except json.JSONDecodeError:
            print(f"  WARN: {settings_path} is not valid JSON — skipping hook registration.")
            sys.exit(0)
else:
    settings = {}

settings.setdefault("hooks", {})
settings["hooks"].setdefault("PostToolUse", [])

# Idempotent: only add if validate-on-save.py is not already registered
existing_cmds = [
    h.get("command", "")
    for entry in settings["hooks"]["PostToolUse"]
    for h in entry.get("hooks", [])
]
if any("validate-on-save.py" in c for c in existing_cmds):
    print("  Hook already registered in settings.json — skipping.")
else:
    settings["hooks"]["PostToolUse"].append(new_hook_entry)
    with open(settings_path, "w") as f:
        json.dump(settings, f, indent=4)
        f.write("\n")
    print("  Hook registered in ~/.claude/settings.json")
PYEOF

# ── 4. Done ───────────────────────────────────────────────────────────────────
echo ""
echo "Installation complete."
echo ""
echo "Skills installed:"
echo "  dab-doctor  — validate and fix bundle errors"
echo "  dab-deploy  — safe deploy with prod confirmation gate"
echo "  dab-scaffold — guided resource scaffolding"
echo ""
echo "Hook:"
echo "  Auto-validates databricks.yml and resources/*.yml after every Claude edit"
echo ""
echo "To add DAB authoring rules to a project:"
echo "  cp $REPO_DIR/project-rules/CLAUDE.md.template <your-bundle-project>/CLAUDE.md"
echo ""
echo "Trigger examples:"
echo "  'validate my bundle'       → dab-doctor"
echo "  'deploy to dev'            → dab-deploy"
echo "  'add a job to my bundle'   → dab-scaffold"
