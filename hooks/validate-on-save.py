#!/usr/bin/env python3
"""
PostToolUse hook for Databricks Asset Bundles.

After Claude edits databricks.yml or resources/*.yml, runs 'databricks bundle validate'
and injects errors as a systemMessage so Claude self-corrects in the same turn.
"""
import json
import os
import re
import subprocess
import sys


def is_bundle_file(file_path: str) -> bool:
    name = os.path.basename(file_path)
    if name == "databricks.yml":
        return True
    if re.search(r"/resources/[^/]+\.yml$", file_path):
        return True
    return False


def find_bundle_root(start_path: str) -> str | None:
    d = os.path.dirname(os.path.abspath(start_path))
    for _ in range(6):
        if os.path.isfile(os.path.join(d, "databricks.yml")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def is_auth_error(text: str) -> bool:
    keywords = ("token", "oidc", "oauth", "authentication", "unauthorized", "401", "403",
                 "credentials", "invalid_client", "login")
    return any(k in text.lower() for k in keywords)


def main() -> None:
    try:
        input_data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)

    tool_name = input_data.get("tool_name", "")
    if tool_name not in ("Edit", "Write", "MultiEdit"):
        sys.exit(0)

    tool_input = input_data.get("tool_input", {})
    file_path = tool_input.get("file_path", "")

    if not file_path or not is_bundle_file(file_path):
        sys.exit(0)

    bundle_root = find_bundle_root(file_path)
    if not bundle_root:
        sys.exit(0)

    try:
        result = subprocess.run(
            ["databricks", "bundle", "validate", "--output", "json"],
            capture_output=True,
            text=True,
            cwd=bundle_root,
            timeout=15,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        # databricks CLI not installed or timed out — silently skip
        sys.exit(0)

    combined = (result.stdout + result.stderr).strip()
    if not combined:
        sys.exit(0)

    # Skip pure auth errors — expected in offline/unauthenticated environments
    if is_auth_error(combined) and result.returncode != 0:
        # Check if there are also schema errors mixed in
        has_schema_errors = re.search(r'"(error|Error)"', combined) and not all(
            is_auth_error(line) for line in combined.splitlines() if line.strip()
        )
        if not has_schema_errors:
            sys.exit(0)

    # Only emit a message if validate reported actual errors (non-zero exit or error keyword)
    has_errors = result.returncode != 0 or re.search(r'"severity"\s*:\s*"error"', combined)
    if not has_errors:
        sys.exit(0)

    # Strip auth noise from the output shown to Claude
    clean_lines = [
        line for line in combined.splitlines()
        if not is_auth_error(line)
    ]
    error_summary = "\n".join(clean_lines[:30])

    msg = {
        "systemMessage": (
            f"[dab-validate] Bundle validation found issues after saving "
            f"{os.path.basename(file_path)}:\n\n{error_summary}\n\n"
            "Please review and fix these errors before deploying. "
            "You can run /dab-doctor to diagnose and fix them interactively."
        )
    }
    print(json.dumps(msg))
    sys.exit(0)


if __name__ == "__main__":
    main()
