---
name: dab-doctor
description: >
  Validate a Databricks Asset Bundle, explain all errors and warnings in plain
  English, and offer to auto-fix them. Trigger on: "validate my bundle",
  "bundle errors", "dab doctor", "bundle validate", "fix my databricks.yml",
  "bundle is broken", "check my bundle config", "what's wrong with my bundle".
allowed-tools:
  - Bash
  - Read
  - Edit
  - AskUserQuestion
---

# dab-doctor — Validate and Fix Your Databricks Bundle

## Step 1 — Locate the bundle root

Run:
```bash
bash ~/.claude/skills/dab-doctor/scripts/detect-bundle-root.sh
```

If the output is `NOT_FOUND`, stop and tell the user no `databricks.yml` was found. Suggest they run `databricks bundle init` or navigate to their bundle directory.

## Step 2 — Enumerate all bundle config files (two-pass)

**Pass 1** — discover every file the bundle includes:
```bash
python3 ~/.claude/skills/dab-doctor/scripts/enumerate-bundle-files.py <bundle-root>
```

This reads `databricks.yml`, parses its `include:` list (which may contain glob patterns like `./jobs/*.yml` or `./config/vars.yml`), expands each glob, and prints all matching file paths. It always includes `databricks.yml` itself.

**Pass 2** — read every file returned in parallel using the Read tool.

After reading, note:
- All target names (keys under `targets:`)
- All variable names (keys under `variables:`) — these may be spread across multiple included files
- Permission patterns and compute configs used in existing resources

## Step 3 — Validate each target

For each target found, run:
```bash
cd <bundle-root> && databricks bundle validate --target <target> --output json 2>&1
```

Capture all outputs. If a target produces a connectivity/auth error (output contains "token", "OIDC", "401", "403", or "authentication"), note it but continue with schema-only analysis for that target — do not stop.

## Step 4 — Parse and classify errors

For each target's validate output, pass it through the error parser:
```bash
echo '<validate-json-output>' | python3 ~/.claude/skills/dab-doctor/scripts/parse-validate-errors.py
```

The parser returns a JSON array with fields: `category`, `path`, `message`, `suggestion`, `auto_fixable`, `severity`.

Categories:
- **schema** — unknown field, typo, wrong type, missing required field → auto-fixable if a known typo
- **reference** — undefined `${var.X}` variable reference → auto-fixable (add to `variables:` block)
- **permission** — invalid permission level or access control → explain, do not auto-fix
- **network** — auth/connectivity failures → explain, do not auto-fix
- **unknown** — anything else → explain only

## Step 5 — Present the report

Show a formatted summary:

```
Bundle: <name>   Root: <path>
──────────────────────────────────────────
Target: dev    ✓ 0 errors  1 warning
Target: prod   ✗ 3 errors  0 warnings

ERRORS (prod):
  [schema] jobs.my_job.tasks[0].notebook_task.notebook_path
    Unknown field 'notbook_path' — did you mean 'notebook_path'?
    Fix: rename the key in resources/jobs.yml

  [reference] ${var.catalog_name} is undefined
    Add 'catalog_name:' under 'variables:' in databricks.yml with a default value.
    Fix: auto-add variable definition

WARNINGS (dev):
  [schema] job_clusters[0].new_cluster.spark_version
    Deprecated field — consider using 'node_type_id' + LTS runtime alias instead.
```

Then ask:

```
AskUserQuestion({
  questions: [{
    question: "What would you like to do with these findings?",
    header: "dab-doctor",
    multiSelect: false,
    options: [
      { label: "Auto-fix all fixable errors", description: "Apply all schema typo and undefined-variable fixes automatically" },
      { label: "Fix one by one", description: "Review and approve each fix before it's applied" },
      { label: "Explain only", description: "Just explain what each error means — don't change any files" },
      { label: "Done", description: "Close the report without changes" }
    ]
  }]
})
```

## Step 6 — Apply fixes

### Auto-fix all

For each error where `auto_fixable` is `true`:
- **Schema typo** (e.g. `notbook_path` → `notebook_path`): Use Edit to rename the key in the relevant YAML file in-place.
- **Undefined variable** (e.g. `${var.catalog_name}`): Use Edit to add the variable under the `variables:` block in `databricks.yml`:
  ```yaml
  variables:
    catalog_name:
      description: "TODO: set this variable per target"
      default: ""
  ```
  If a `variables:` block already exists, insert the new entry alphabetically within it.

Never touch `network` or `permission` category errors — tell the user these require manual action.

### Fix one by one

For each `auto_fixable` error, show the current YAML snippet and the proposed change, then:

```
AskUserQuestion({
  questions: [{
    question: "Apply this fix?",
    header: "Fix <N> of <total>: <short error summary>",
    multiSelect: false,
    options: [
      { label: "Yes, apply", description: "Write the change to the file" },
      { label: "Skip", description: "Leave this error as-is for now" },
      { label: "I'll fix it manually", description: "Stop here; I'll handle the rest" }
    ]
  }]
})
```

If "I'll fix it manually" is chosen, stop the loop.

## Step 7 — Re-validate

After applying any fixes, re-run `databricks bundle validate` for the affected targets and show the updated result. If all errors are resolved, say so clearly.

---

## What NOT to do

- Never auto-fix `network` or `permission` category errors — these require human action
- Never run `databricks bundle deploy` — that is the `dab-deploy` skill
- Never modify files without AskUserQuestion approval when "Fix one by one" is chosen
- Never guess at correct YAML values — only fix known typos and add empty variable stubs
