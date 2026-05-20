---
name: dab-deploy
description: >
  Safely deploy a Databricks Asset Bundle with environment confirmation,
  pre-deploy validation, and a change-plan review step. Trigger on:
  "deploy my bundle", "bundle deploy", "deploy to prod", "deploy to dev",
  "deploy to staging", "push my bundle", "dab deploy", "run bundle deploy".
allowed-tools:
  - Bash
  - Read
  - AskUserQuestion
---

# dab-deploy — Safe Databricks Bundle Deploy

## Step 1 — Locate bundle and read targets

Run:
```bash
bash ~/.claude/skills/dab-doctor/scripts/detect-bundle-root.sh
```

If `NOT_FOUND`, stop and tell the user to navigate to a DAB project directory.

Read `databricks.yml`. Extract:
- All target names (keys under `targets:`)
- Which targets have `mode: production`
- Which target is `default: true`

## Step 2 — Ask which target to deploy

Build options dynamically from the targets found. Example:

```
AskUserQuestion({
  questions: [{
    question: "Which target do you want to deploy to?",
    header: "Deploy target",
    multiSelect: false,
    options: [
      { label: "dev", description: "Development — safe sandbox" },
      { label: "staging", description: "Staging environment" },
      { label: "prod", description: "Production — requires extra confirmation" }
      // ... add/remove based on actual targets in databricks.yml
    ]
  }]
})
```

If the user already stated a target in their trigger message (e.g. "deploy to prod"), skip this step and use that target directly.

## Step 3 — Production confirmation gate

**If the chosen target has `mode: production` OR its name is `prod`, `production`, or `prd`:**

Stop and show this confirmation:

```
AskUserQuestion({
  questions: [{
    question: "You are about to deploy to PRODUCTION. This will overwrite live resources. Are you sure?",
    header: "PRODUCTION — confirm",
    multiSelect: false,
    options: [
      { label: "Yes — deploy to production", description: "I understand this affects live workloads and will overwrite deployed resources" },
      { label: "Cancel", description: "Abort — do not deploy" }
    ]
  }]
})
```

If "Cancel" is chosen, stop with: "Deploy cancelled. No changes were made."

## Step 4 — Validate first

Always run:
```bash
cd <bundle-root> && databricks bundle validate --target <chosen-target> 2>&1
```

If validation output contains errors (look for "Error:" or non-zero exit code):
- Display the errors
- Ask:

```
AskUserQuestion({
  questions: [{
    question: "Validation found errors. How do you want to proceed?",
    header: "Validation errors",
    multiSelect: false,
    options: [
      { label: "Run dab-doctor first", description: "Stop here — fix errors with the dab-doctor skill before deploying" },
      { label: "Deploy anyway", description: "Proceed despite validation errors (not recommended)" },
      { label: "Cancel", description: "Abort the deploy" }
    ]
  }]
})
```

If "Run dab-doctor first" → stop and suggest: "Run `/dab-doctor` to fix the errors, then come back to deploy."
If "Cancel" → stop.

## Step 5 — Show the deployment plan

Run:
```bash
cd <bundle-root> && databricks bundle plan --target <target> 2>&1
```

Display the full plan output to the user. Then ask:

```
AskUserQuestion({
  questions: [{
    question: "Review the plan above. Proceed with deploy?",
    header: "Deployment plan",
    multiSelect: false,
    options: [
      { label: "Deploy", description: "Run databricks bundle deploy now" },
      { label: "Cancel", description: "Do not deploy" }
    ]
  }]
})
```

If the `plan` subcommand is not available (older CLI), skip this step and go directly to deployment after Step 4.

## Step 6 — Deploy

Run:
```bash
bash ~/.claude/skills/dab-deploy/scripts/safe-deploy.sh <bundle-root> <target>
```

Show the deploy output as it streams. On completion:
- **Success**: proceed to Step 7
- **Failure**: show the full error output. If the error is a lock conflict, say: "Another deploy may be in progress. Wait a few minutes and try again, or check the Databricks UI for a running deploy."

## Step 7 — Post-deploy summary

Run:
```bash
cd <bundle-root> && databricks bundle summary --target <target> 2>&1
```

Display the resource URLs from the summary.

If the summary includes any jobs, ask:

```
AskUserQuestion({
  questions: [{
    question: "Deploy succeeded. Would you like to trigger a job run?",
    header: "Run a job?",
    multiSelect: false,
    options: [
      { label: "Yes — run <job-key>", description: "databricks bundle run <job-key> --target <target>" },
      // ... one option per job found in summary
      { label: "No, done", description: "Deployment is complete" }
    ]
  }]
})
```

If a job run is chosen, run:
```bash
cd <bundle-root> && databricks bundle run <job-key> --target <target> 2>&1
```

---

## What NOT to do

- Never run `databricks bundle deploy` directly — always use `safe-deploy.sh`
- Never skip the validation step (Step 4)
- Never skip the production confirmation gate (Step 3) for prod targets
- Never use `--auto-approve` or `--force-lock` flags
- Never run `databricks bundle destroy` — that must be done manually by the user
- Never deploy to a target the user did not explicitly confirm
