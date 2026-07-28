# Architecture Reference

## System Overview

The Evolve skill implements a three-layer architecture for autonomous code improvement.

```
Layer 1: Reusable Evolve Skill
    .agents/skills/evolve/
    ├── SKILL.md          (orchestration)
    ├── agents/           (reasoning roles)
    ├── references/       (operating guidance)
    ├── assets/           (scaffold templates)
    └── scripts/          (deterministic runtime)

Layer 2: Repository Contract
    .evolve/
    ├── evolve.yaml       (configuration)
    ├── charter.md        (purpose and constraints)
    ├── objectives/       (measurable targets)
    ├── evaluators/       (evaluation definitions)
    ├── adapters/         (build/test/benchmark wrappers)
    ├── policies/         (scope, deps, promotion)
    └── fixtures/         (test data for evaluators)

Layer 3: External Runtime State
    <data_directory>/repositories/<repo-id>/runs/<run-id>/
    ├── state.json        (run state)
    ├── baseline/         (immutable baseline data)
    ├── experiments/      (experiment records)
    ├── worktrees/        (Git worktree roots)
    ├── logs/             (execution logs)
    ├── artifacts/        (candidate artifacts)
    ├── memory/           (search memory)
    └── reports/          (generated reports)
```

## Component Boundaries

### Skill (Layer 1)
- **Owns**: orchestration logic, agent definitions, runtime scripts, scaffold templates
- **Does not own**: repository-specific configuration, experiment data, application code
- **Portability**: can be copied to any repository that supports the skill convention

### Contract (Layer 2)
- **Owns**: what may change, what "better" means, how to build/test/benchmark
- **Does not own**: how experiments are selected, how worktrees are managed, how results are compared
- **Customization**: fully adapted per repository; thin adapters wrap existing commands

### State (Layer 3)
- **Owns**: all mutable experiment data, worktrees, logs, memory
- **Does not own**: any application code or configuration
- **Lifetime**: persists across runs, cleaned explicitly; survives skill updates

## Data Flow

```
User intent
  → SKILL.md interprets and routes
    → Agent generates hypothesis / reviews patch
      → scripts/evolve.py executes deterministic operation
        → Reads .evolve/ for configuration
        → Creates worktree in state directory
        → Runs adapters and evaluators
        → Records results in state directory
      → SKILL.md interprets structured JSON output
    → Agent analyzes results
  → SKILL.md reports to user
```

## Key Design Decisions

1. **Scripts handle determinism**: all operations that must be reproducible (worktree management, evaluator execution, metric comparison, result persistence) are in scripts, not prose instructions.

2. **Agents handle reasoning**: hypothesis generation, patch review, result interpretation, and failure analysis are agent tasks that benefit from language model reasoning.

3. **Strict separation**: agents never directly execute evaluators or manage worktrees; scripts never generate hypotheses or interpret results qualitatively.

4. **Fail closed**: missing configuration, ambiguous safety boundaries, or invalid state cause immediate failure rather than best-effort continuation.

5. **External state**: mutable experiment data is outside both the skill and the application to prevent contamination in either direction.
