# claude-parallel

Fan-out/fan-in CLI for running tasks across parallel Claude Managed Agent sessions.

```
claude-parallel run tasks.json --agent my-agent --concurrency 5
```

Each task gets its own Claude session running in managed cloud infrastructure. Results are streamed live, saved per-task as markdown files, and summarised in `summary.json`.

## Install

```bash
pip install -e .
```

## Quick start

```bash
# 1. Set API key
export ANTHROPIC_API_KEY=your-key

# 2. First-time setup (creates agent + environment)
claude-parallel setup

# 3. Dry-run to validate
claude-parallel run examples/tasks_research.json --dry-run

# 4. Run for real
claude-parallel run examples/tasks_research.json
```

## tasks.json format

**Shorthand:**
```json
["Summarise the Stripe API docs", "Summarise the PayPal API docs"]
```

**Full envelope:**
```json
{
  "defaults": { "timeout_seconds": 180, "max_retries": 2 },
  "tasks": [
    {
      "id": "audit-stripe",
      "prompt": "Audit adapters/stripe.py for security issues.",
      "system_override": "You are a security auditor.",
      "metadata": { "module": "stripe" }
    }
  ]
}
```

## Commands

```
claude-parallel run TASKS_FILE    Run tasks in parallel
  --agent / -a    Agent name or ID
  --env   / -e    Environment name or ID
  --concurrency   Max parallel sessions (default: 5)
  --output-dir    Where to write results (default: ./results)
  --dry-run       Preview without executing
  --fail-fast     Abort on first failure
  --no-progress   Plain output for CI

claude-parallel setup             Interactive first-run wizard

claude-parallel agents create     Create and save an agent
claude-parallel agents list
claude-parallel agents set-default NAME_OR_ID

claude-parallel envs create       Create and save an environment
claude-parallel envs list
claude-parallel envs set-default NAME_OR_ID

claude-parallel config show
claude-parallel config set KEY VALUE
claude-parallel config unset KEY
```

## Output

Results are written to `./results/` (or `--output-dir`):

```
results/
  audit-stripe.md          # per-task output with YAML frontmatter
  audit-paypal.md
  summary.json             # run metadata + all task statuses
```

## Examples

```bash
# Audit multiple code modules in parallel
claude-parallel run examples/tasks_audit.json --concurrency 3

# Research tasks with higher concurrency
claude-parallel run examples/tasks_research.json --concurrency 5 --output-dir research-results/

# Code generation
claude-parallel run examples/tasks_codegen.json

# Tesphase: audit all provider adapters
claude-parallel run tesphase-adapters.json --agent audit-bot --fail-fast
```
