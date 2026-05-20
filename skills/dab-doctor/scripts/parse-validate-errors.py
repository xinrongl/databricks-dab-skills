#!/usr/bin/env python3
"""
Parse 'databricks bundle validate --output json' output from stdin.
Classifies each error/warning and outputs JSON with suggested fixes.

Output format: JSON array of:
  { "category": str, "path": str, "message": str, "suggestion": str, "auto_fixable": bool }

Categories: schema | reference | permission | network | unknown
"""
import json
import sys
import re


def classify(error: dict) -> dict:
    summary = error.get("summary", "")
    path = error.get("path", "")
    detail = error.get("detail", "")
    text = (summary + " " + path + " " + detail).lower()

    category = "unknown"
    suggestion = ""
    auto_fixable = False

    if any(k in text for k in ("token", "oidc", "oauth", "host", "authentication", "unauthorized", "403", "401")):
        category = "network"
        suggestion = "Check your Databricks CLI authentication: run 'databricks auth status'."

    elif "${var." in (summary + path + detail) or "variable" in text and "undefined" in text:
        category = "reference"
        var_match = re.search(r'\$\{var\.([^}]+)\}', summary + path + detail)
        var_name = var_match.group(1) if var_match else "<variable>"
        suggestion = f"Add '{var_name}:' under the top-level 'variables:' block in databricks.yml."
        auto_fixable = True

    elif any(k in text for k in ("permission", "can_manage", "can_run", "can_view", "is_owner", "access_control")):
        category = "permission"
        suggestion = "Check permission level values: valid levels are CAN_VIEW, CAN_RUN, CAN_MANAGE_RUN, CAN_MANAGE, IS_OWNER."

    elif any(k in text for k in ("additionalproperties", "unknown field", "unrecognized", "not allowed", "invalid key")):
        category = "schema"
        # Try to extract the bad key from the message
        bad_key_match = re.search(r"'([a-z_]+)'", summary)
        bad_key = bad_key_match.group(1) if bad_key_match else ""
        # Common DAB typo map
        typo_map = {
            "notbook_path": "notebook_path",
            "noteboook_path": "notebook_path",
            "task-key": "task_key",
            "taskkey": "task_key",
            "job-cluster-key": "job_cluster_key",
            "jobclusterkey": "job_cluster_key",
            "depends-on": "depends_on",
            "base-parameters": "base_parameters",
            "max-retries": "max_retries",
            "min-workers": "min_workers",
            "max-workers": "max_workers",
            "spark-version": "spark_version",
            "node-type-id": "node_type_id",
        }
        if bad_key and bad_key in typo_map:
            suggestion = f"Did you mean '{typo_map[bad_key]}'? Rename '{bad_key}' to '{typo_map[bad_key]}'."
            auto_fixable = True
        elif bad_key:
            suggestion = f"Remove or rename the unknown field '{bad_key}'. Check the DAB schema for valid fields."
        else:
            suggestion = "Check the field name against the DAB YAML schema."
        auto_fixable = auto_fixable or bool(bad_key and bad_key in typo_map)

    elif any(k in text for k in ("required", "missing", "must be set", "cannot be empty")):
        category = "schema"
        suggestion = "A required field is missing. Check the resource definition for mandatory fields."

    elif any(k in text for k in ("type", "expected", "must be", "integer", "string", "boolean", "array")):
        category = "schema"
        suggestion = "A field has the wrong type. Check the expected type in the DAB schema."

    else:
        category = "unknown"
        suggestion = "Review the error message manually."

    return {
        "category": category,
        "path": path,
        "message": summary,
        "suggestion": suggestion,
        "auto_fixable": auto_fixable,
        "severity": error.get("severity", "error"),
    }


def main():
    raw = sys.stdin.read().strip()
    if not raw:
        print(json.dumps([]))
        return

    # The validate --output json output may have multiple JSON objects (one per target)
    # or may be wrapped in a top-level object with an "errors" key.
    results = []
    try:
        data = json.loads(raw)
        # Handle {"errors": [...], "warnings": [...]} top-level shape
        errors = data.get("errors", []) if isinstance(data, dict) else data
        warnings = data.get("warnings", []) if isinstance(data, dict) else []
        for e in errors:
            e.setdefault("severity", "error")
            results.append(classify(e))
        for w in warnings:
            w.setdefault("severity", "warning")
            results.append(classify(w))
    except json.JSONDecodeError:
        # Fall back: treat the whole thing as a plain text error
        results.append({
            "category": "unknown",
            "path": "",
            "message": raw[:500],
            "suggestion": "Run 'databricks bundle validate' manually to see the full error.",
            "auto_fixable": False,
            "severity": "error",
        })

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
