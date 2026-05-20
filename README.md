# databricks-dab-skills

Claude Code skill suite for [Databricks Asset Bundles](https://docs.databricks.com/dev-tools/bundles/index.html) (DAB).

## What's included

| Component | What it does |
|---|---|
| `dab-doctor` skill | Validates all bundle targets, explains errors in plain English, auto-fixes typos and undefined variables |
| `dab-deploy` skill | Safe deploy workflow: validation gate → change plan review → prod confirmation → deploy |
| `dab-scaffold` skill | Guided interview to generate idiomatic YAML for new jobs, DLT pipelines, model serving endpoints, and more |
| Auto-validate hook | Runs `databricks bundle validate` after Claude edits any bundle YAML and injects errors back into context |
| `CLAUDE.md.template` | Project-level authoring rules: variable patterns, permission conventions, schema gotchas |

## Install

```bash
git clone <this-repo> ~/Code/databricks-dab-skills
cd ~/Code/databricks-dab-skills
bash install.sh
```

Then for each DAB project, add the authoring rules:

```bash
cp project-rules/CLAUDE.md.template <your-bundle-project>/CLAUDE.md
# Edit the template to fill in your bundle name and team details
```

## Usage

Just describe what you want in plain English inside a DAB project directory:

| Say... | Triggers |
|---|---|
| "validate my bundle" / "fix my databricks.yml" / "bundle is broken" | `dab-doctor` |
| "deploy to dev" / "deploy my bundle" / "deploy to prod" | `dab-deploy` |
| "add a job to my bundle" / "scaffold a DLT pipeline" / "new bundle resource" | `dab-scaffold` |

## Skills detail

### dab-doctor

1. Finds `databricks.yml` by walking up from your current directory
2. Runs `databricks bundle validate` across all defined targets
3. Classifies each error: `schema` (typos, wrong types), `reference` (undefined variables), `permission`, `network` (auth)
4. Lets you auto-fix all errors, fix one-by-one, or just review explanations
5. Re-validates after applying fixes

### dab-deploy

1. Detects targets from `databricks.yml`
2. **Hard confirmation gate** for any target with `mode: production` or named `prod`/`production`
3. Always validates before deploying — blocks on errors by default
4. Shows `databricks bundle plan` diff before proceeding
5. Wraps the actual deploy in `safe-deploy.sh` (prevents `--auto-approve` flag injection)
6. Offers to trigger a job run after successful deploy

### dab-scaffold

1. Asks what resource type to create: Job (notebook/wheel), DLT Pipeline, Model Serving Endpoint, MLflow Experiment, Databricks App
2. Gathers resource-specific parameters through a guided interview
3. Spawns a subagent that generates idiomatic YAML — reusing your existing `${var.*}` references and permission patterns
4. Shows the generated YAML for approval before writing
5. Writes to `resources/<key>.yml` and updates `include:` in `databricks.yml`
6. Optionally runs `dab-doctor` to validate the new resource

### Auto-validate hook

After Claude edits `databricks.yml` or any `resources/*.yml`, the hook:
- Runs `databricks bundle validate --output json` (15s timeout)
- If errors are found (non-auth), injects a `systemMessage` into Claude's context so it self-corrects immediately — no separate user prompt needed
- Suppresses pure auth errors (expected when working offline or without credentials)

## Repo structure

```
skills/
  dab-doctor/
    SKILL.md                         # Skill definition
    scripts/
      detect-bundle-root.sh          # Shared: finds databricks.yml by walking up dirs
      enumerate-bundle-files.py      # Shared: two-pass discovery of all included config files
      parse-validate-errors.py       # Classifies validate JSON output
  dab-deploy/
    SKILL.md
    scripts/
      safe-deploy.sh                 # Thin deploy wrapper (prevents flag injection)
  dab-scaffold/
    SKILL.md
    subagents/
      resource-writer.md             # Subagent prompt for YAML generation
hooks/
  validate-on-save.py                # PostToolUse hook
project-rules/
  CLAUDE.md.template                 # Copy into your DAB project
install.sh                           # Idempotent install script
```

## Requirements

- [Claude Code](https://claude.ai/code) CLI
- [Databricks CLI](https://docs.databricks.com/dev-tools/cli/index.html) v0.210+ (`databricks` on PATH)
- Python 3.8+ (used by the hook and error parser)
