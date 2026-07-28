# Runtime Specification Reference

## Overview

The deterministic runtime is a Python package at `scripts/evolve_runtime/` invoked via `scripts/evolve.py`. It handles all operations that must be reproducible and auditable.

## Command Interface

```
evolve.py <command> [options]

Commands:
  assess          Analyze repository and produce readiness report
  init            Scaffold .evolve/ directory
  validate        Validate .evolve/ configuration
  baseline        Establish immutable baseline
  experiment      Run one experiment
  run             Run bounded experiment loop
  status          Show current run state
  stop            Request safe stop
  resume          Resume stopped run
  history         Show experiment history
  report          Generate human-readable report
  promote         Create candidate branch
  clean           Remove temporary artifacts
```

## Output Contract

All commands emit structured JSON on stdout:

```json
{
  "command": "experiment",
  "status": "retained",
  "run_id": "run-2026-07-28-001",
  "experiment_id": "exp-0017",
  "data": { ... },
  "errors": [],
  "warnings": []
}
```

Status values: `success`, `retained`, `rejected`, `neutral`, `failed`, `stopped`, `error`

Human-readable logs go to stderr or log files, never stdout.

## Configuration Validation

Before every operation:
1. `.evolve/evolve.yaml` exists and parses as valid YAML
2. Version field matches supported schema version
3. All required fields are present
4. Mutable paths resolve to real files/directories
5. Protected paths do not overlap with mutable paths
6. Commands are non-empty strings
7. Numeric limits are positive and finite
8. Strategy is a recognized value

Fail with a clear error if any validation fails.

## Repository Identity

Compute a stable repository identifier from:
- Git remote URL (if available)
- Repository root directory name
- First commit hash

Used to namespace the external state directory.

## Git State Validation

Before creating experiments:
1. Working directory is clean (no uncommitted changes to tracked files)
2. Current branch is known
3. HEAD commit is known
4. No rebase or merge in progress

## Worktree Management

```
create_worktree(experiment_id) → worktree_path
  1. Compute path: <state_dir>/worktrees/<experiment_id>
  2. git worktree add <path> HEAD
  3. Verify worktree is usable
  4. Return path

cleanup_worktree(experiment_id)
  1. git worktree remove <path>
  2. Verify removal
  3. Handle stale worktree entries
```

## Evaluator Execution

```
run_evaluator(evaluator_config, worktree_path) → result
  1. Validate evaluator configuration
  2. Hash protected files
  3. Set working directory to worktree
  4. Set environment variables (timeouts, limits)
  5. Execute command with timeout
  6. Capture stdout, stderr, exit code
  7. Parse structured output
  8. Verify protected file hashes unchanged
  9. Return structured result
```

## Metric Comparison

```
compare_metrics(baseline, candidate, config) → comparison
  1. Check all hard gates passed
  2. Compute primary metric improvement
  3. Check improvement >= minimum threshold
  4. Check variance within bounds
  5. Check guardrail compliance
  6. Return structured comparison
```

## Experiment Persistence

Each experiment creates:
```
<state_dir>/experiments/<experiment_id>/
  record.json       # Full structured record
  patch.diff        # The candidate patch
  evaluator_results/ # Individual evaluator outputs
  logs/             # Execution logs
```

Records use the schema defined in `assets/experiment-record.schema.json`.

## Run State Machine

```
States: idle → running → stopping → stopped → completed

Transitions:
  idle → running:     start or resume
  running → stopping: stop requested or limit reached
  stopping → stopped: current operation completed safely
  stopped → running:  resume
  running → completed: all generations done or budget exhausted
```

State is persisted in `<state_dir>/state.json` after every transition.

## Safe Stop

When stop is requested:
1. Set state to "stopping"
2. Complete the current atomic operation (worktree creation, evaluator run, etc.)
3. Persist all results
4. Clean up the current worktree
5. Set state to "stopped"
6. Never leave worktrees or processes in unknown state

## Resource Limits

Enforced per experiment:
- `timeout_minutes`: maximum wall-clock time for all evaluators combined
- `cpu_limit`: maximum CPU cores (enforced where platform supports it)
- `memory_limit_gb`: maximum memory (enforced where platform supports it)
- `max_changed_files`: maximum files in the candidate patch
- `max_diff_lines`: maximum line changes in the candidate patch
