---
name: dab-scaffold
description: >
  Scaffold new Databricks Asset Bundle resources (jobs, DLT pipelines, model
  serving endpoints, MLflow experiments, Databricks Apps) through a guided
  interview. Trigger on: "add a job to my bundle", "scaffold a pipeline",
  "create a DLT resource", "add model serving to bundle", "new bundle resource",
  "generate bundle config", "scaffold bundle", "dab scaffold",
  "add a notebook job", "create a bundle job", "add pipeline to bundle".
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - AskUserQuestion
  - Agent
---

# dab-scaffold — Scaffold New Bundle Resources

## Step 1 — Locate bundle and read existing config

Run:
```bash
bash ~/.claude/skills/dab-doctor/scripts/detect-bundle-root.sh
```

If `NOT_FOUND`, stop and tell the user: "No `databricks.yml` found. Run `databricks bundle init` first or navigate to your bundle directory."

With the root known, enumerate every file the bundle includes (two-pass):

**Pass 1** — discover all included files:
```bash
python3 ~/.claude/skills/dab-doctor/scripts/enumerate-bundle-files.py <bundle-root>
```

This reads `databricks.yml`, parses its `include:` list (which can contain globs like `./jobs/*.yml`, `./config/vars.yml`), expands each glob, and emits all matching paths. Using `find resources/ -name "*.yml"` alone would miss files included from non-standard locations.

**Pass 2** — read every file returned in parallel using the Read tool.

Extract and note:
- All existing variable names (keys under `variables:`) — may be spread across multiple included files
- All target names (under `targets:`)
- Permission patterns used in existing resources
- Existing compute configs (cluster policies, `job_cluster_key` values, serverless settings)

## Step 2 — Ask what to scaffold

```
AskUserQuestion({
  questions: [{
    question: "What type of resource would you like to add to the bundle?",
    header: "New resource",
    multiSelect: false,
    options: [
      { label: "Job — notebook task", description: "A Databricks workflow running one or more notebook tasks" },
      { label: "Job — Python wheel task", description: "A workflow running a Python package entry point" },
      { label: "DLT Pipeline", description: "A Delta Live Tables streaming or batch pipeline" },
      { label: "Model Serving Endpoint", description: "An MLflow model serving endpoint managed as code" },
      { label: "MLflow Experiment", description: "Register an MLflow experiment as a bundle resource" },
      { label: "Databricks App", description: "A Databricks Apps deployment (Streamlit, Dash, etc.)" }
    ]
  }]
})
```

## Step 3 — Gather resource-specific details

### For "Job — notebook task":

```
AskUserQuestion({
  questions: [
    {
      question: "Resource key (snake_case, used as the YAML key, e.g. 'my_etl_job')",
      header: "Job key",
      multiSelect: false,
      options: [
        { label: "I'll type it", description: "Enter a snake_case key" }
      ]
    },
    {
      question: "Job display name (shown in Databricks UI, e.g. 'My ETL Job')",
      header: "Display name",
      multiSelect: false,
      options: [
        { label: "Same as key (with spaces)", description: "Derive from the resource key" },
        { label: "I'll specify a name", description: "Enter a custom display name" }
      ]
    },
    {
      question: "Notebook path (relative to bundle root, e.g. ./notebooks/my_notebook.py)",
      header: "Notebook path",
      multiSelect: false,
      options: [
        { label: "I'll specify the path", description: "Enter the relative path to the notebook" }
      ]
    },
    {
      question: "Compute type",
      header: "Compute",
      multiSelect: false,
      options: [
        { label: "Serverless (Recommended)", description: "No cluster config needed; fastest to start" },
        { label: "Job cluster", description: "Dedicated cluster spun up per run — you'll need to specify node type" },
        { label: "Existing cluster", description: "Attach to a running all-purpose cluster by ID" }
      ]
    }
  ]
})
```

If "Job cluster" is chosen, ask for: node type ID and Spark/DBR version (or cluster policy if one is visible in existing config).

### For "Job — Python wheel task":

Same as notebook task except ask for: package name (or `.whl` path), entry point name, and parameters.

### For "DLT Pipeline":

```
AskUserQuestion({
  questions: [
    { question: "Resource key (snake_case)", header: "Pipeline key", ... },
    { question: "Pipeline display name", header: "Display name", ... },
    { question: "Source directory (relative path containing notebook/Python pipeline files)", header: "Source dir", ... },
    { question: "Target catalog (Unity Catalog)", header: "Catalog", ... },
    { question: "Target schema", header: "Schema", ... },
    {
      question: "Compute mode",
      header: "Compute",
      multiSelect: false,
      options: [
        { label: "Serverless (Recommended)", description: "No cluster config needed" },
        { label: "Classic cluster", description: "Specify cluster size and node type" }
      ]
    },
    {
      question: "Pipeline mode",
      header: "Mode",
      multiSelect: false,
      options: [
        { label: "Triggered (batch)", description: "continuous: false — run on schedule or manually" },
        { label: "Continuous (streaming)", description: "continuous: true — always-on streaming" }
      ]
    }
  ]
})
```

### For "Model Serving Endpoint":

Ask for: resource key, endpoint name, model name (full Unity Catalog path: `catalog.schema.model_name`), model version, whether to enable scale-to-zero.

### For "MLflow Experiment":

Ask for: resource key, experiment name (workspace path or Unity Catalog path).

### For "Databricks App":

Ask for: resource key, app name, source code path, description.

## Step 4 — Determine output file

Check whether `<bundle-root>/resources/` exists:
- If yes → propose `resources/<resource-key>.yml`
- If no → propose adding inline to `databricks.yml` under `resources:`

Ask only if truly ambiguous:

```
AskUserQuestion({
  questions: [{
    question: "Where should the new resource config be written?",
    header: "Output file",
    multiSelect: false,
    options: [
      { label: "resources/<key>.yml (new file) (Recommended)", description: "Keeps resources organized in their own directory" },
      { label: "Inline in databricks.yml", description: "Simpler for very small bundles" }
    ]
  }]
})
```

## Step 5 — Generate YAML via subagent

Spawn the resource-writer subagent. Read the subagent prompt from `~/.claude/skills/dab-scaffold/subagents/resource-writer.md` and fill in the placeholders:
- `{{RESOURCE_TYPE}}` — the resource type chosen in Step 2
- `{{PARAMETERS}}` — a JSON or YAML dump of all answers from Step 3
- `{{EXISTING_DATABRICKS_YML}}` — full content of `databricks.yml`
- `{{EXISTING_RESOURCE_FILES}}` — concatenated content of all `resources/*.yml`

Use:
```
Agent({
  description: "Generate DAB YAML for <resource type> '<resource key>'",
  prompt: "<filled-in resource-writer prompt>"
})
```

## Step 6 — Show generated YAML for approval

Display the generated YAML in a code block. Then:

```
AskUserQuestion({
  questions: [{
    question: "Does this resource config look correct?",
    header: "Generated YAML",
    multiSelect: false,
    options: [
      { label: "Write it", description: "Save to the chosen output file" },
      { label: "Adjust something", description: "Tell me what to change and I'll regenerate" },
      { label: "Cancel", description: "Discard — don't write anything" }
    ]
  }]
})
```

If "Adjust something" is chosen, ask what to change and loop back to regenerate via the subagent.

## Step 7 — Write file and update databricks.yml

**If writing to a new `resources/<key>.yml`:**
1. Write the YAML using the Write tool
2. Check the `include:` list in `databricks.yml`:
   - If `include:` already lists `./resources/*.yml` or the specific file, skip
   - Otherwise, add the entry using Edit:
     ```yaml
     include:
       - ./resources/<key>.yml
     ```
     Insert after any existing `include:` entries, or add the `include:` block after the `bundle:` top-level key.

**If writing inline into `databricks.yml`:**
Use Edit to add the resource under the `resources:` key. Create the `resources:` key if it doesn't exist.

## Step 8 — Offer validation

```
AskUserQuestion({
  questions: [{
    question: "Run bundle validate to check the new resource?",
    header: "Validate?",
    multiSelect: false,
    options: [
      { label: "Yes, validate now", description: "Run 'databricks bundle validate' across all targets" },
      { label: "No, done", description: "Skip validation for now" }
    ]
  }]
})
```

If yes, run:
```bash
cd <bundle-root> && databricks bundle validate 2>&1
```

Show the output. If errors are found, suggest: "Run `/dab-doctor` to diagnose and fix these errors."

---

## What NOT to do

- Never write a resource with hard-coded workspace hosts, catalog names, or cluster IDs if those values already exist as variables in the bundle — always use `${var.*}` references
- Never skip the approval step (Step 6) — always show the generated YAML before writing
- Never write to a file without checking if it already exists (to avoid clobbering an existing resource)
- Never generate YAML for a resource type not covered by the options — tell the user to check the DAB docs for that resource type
