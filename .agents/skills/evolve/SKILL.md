# Evolve Skill

## Purpose

Apply Autoresearch- and AlphaEvolve-inspired improvement loops to an existing codebase. The skill proposes code changes, runs them in isolation, measures results, retains genuine improvements, rejects regressions, records what happened, and repeats within explicit limits.

## When To Use

Use this skill when:
- Setting up an automated code evolution loop for a repository
- Running autonomous experiments to improve measurable metrics
- Assessing a repository's readiness for autonomous evolution
- Scaffolding an `.evolve/` configuration contract
- Managing experiment baselines, history, and promotion

## Supported Commands

| Command | Description |
|---------|-------------|
| `assess` | Analyze repository readiness for evolution |
| `init` | Scaffold `.evolve/` contract from assets |
| `objective` | Define a measurable improvement target |
| `baseline` | Establish immutable baseline measurements |
| `propose` | Generate a structured hypothesis without code changes |
| `experiment` | Run one complete isolated candidate experiment |
| `run` | Execute a bounded sequence of experiments |
| `status` | Display active run state, budget, and progress |
| `stop` | Request a safe stop of the current run |
| `resume` | Continue a stopped run from persisted state |
| `history` | Display experiment history with lineage |
| `report` | Generate a human-readable evolution report |
| `promote` | Create a reviewable candidate branch |
| `clean` | Remove abandoned worktrees and temporary artifacts |

## Architecture

The system has three layers:

```
Reusable Evolve skill (.agents/skills/evolve/)
    Determines and coordinates what should happen
              |
    scripts/evolve_runtime/  (deterministic Python runtime)
    Performs experiment operations
              |
Repository-specific .evolve/ contract
    Defines what may change and what "better" means
              |
Isolated candidate worktrees
    Contain temporary experimental changes
```

### Layer 1: This Skill
Contains orchestration instructions, agent definitions, reference docs, scaffold assets, and the deterministic runtime scripts.

### Layer 2: Repository `.evolve/` Contract
The target repository contains `.evolve/` defining: improvement objective, mutable/protected paths, adapters (build, test, benchmark), evaluator definitions, search limits, promotion rules.

### Layer 3: External Runtime State
Mutable experiment state lives outside both application code and the skill:
```
~/.local/share/evolve/repositories/<repo-id>/runs/<run-id>/
    state.json, baseline/, experiments/, worktrees/, logs/, artifacts/, memory/, reports/
```
On Windows: `%LOCALAPPDATA%/evolve/repositories/<repo-id>/runs/<run-id>/`

## End-to-End Lifecycle

### 1. Assessment
Load `agents/repository-analyst.md` role. Analyze the repository to identify languages, frameworks, tests, benchmarks, measurable targets, and gaps. Produce a readiness rating.

### 2. Initialization
Scaffold `.evolve/` from `assets/` templates, customized for the repository. Never overwrite existing files without approval.

### 3. Objective Design
Load `agents/objective-designer.md` role. Convert broad goals into a measurable contract with primary metric, hard gates, guardrails, and minimum improvement threshold. Reject vague unmeasurable objectives.

### 4. Baseline
Invoke `scripts/evolve baseline`. Validates configuration, runs all evaluators, records environment and dependency versions, persists an immutable baseline.

### 5. Proposal
Load `agents/experiment-researcher.md` role. Review evidence and history. Select a bounded target. Create one falsifiable hypothesis. Avoid repeating failed approaches.

### 6. Experimentation
Invoke `scripts/evolve experiment`. Creates an isolated worktree, applies one bounded patch, validates and evaluates it, records the result, retains or rejects, cleans up.

Before evaluation, load `agents/patch-reviewer.md` to detect policy violations, weakened tests, evaluator gaming, and scope violations.

After evaluation, load `agents/evaluator-analyst.md` to interpret results and `agents/failure-analyst.md` for rejected candidates.

### 7. Iteration
Invoke `scripts/evolve run` for bounded hill-climbing. Honors generation, time, failure, and scope limits. Stops safely at any limit.

### 8. Promotion
Invoke `scripts/evolve promote`. Re-runs confirmation tests, creates a reviewable candidate branch with an explanatory commit. Never merges automatically.

## Agent Delegation

| Agent | When To Load |
|-------|-------------|
| `repository-analyst` | During `assess` and initial `init` |
| `objective-designer` | During `objective` design |
| `experiment-researcher` | During `propose` and before each experiment |
| `candidate-implementer` | When generating a candidate patch |
| `patch-reviewer` | After patch generation, before evaluation |
| `evaluator-analyst` | After evaluation completes |
| `failure-analyst` | After rejection, neutral, or failure |

## Script Invocation

All deterministic operations go through the runtime:

```bash
# From repository root
python .agents/skills/evolve/scripts/evolve.py <command> [options]

# Commands
python .agents/skills/evolve/scripts/evolve.py assess
python .agents/skills/evolve/scripts/evolve.py init
python .agents/skills/evolve/scripts/evolve.py baseline
python .agents/skills/evolve/scripts/evolve.py experiment --hypothesis "..."
python .agents/skills/evolve/scripts/evolve.py run --max-generations 20
python .agents/skills/evolve/scripts/evolve.py status
python .agents/skills/evolve/scripts/evolve.py stop
python .agents/skills/evolve/scripts/evolve.py resume
python .agents/skills/evolve/scripts/evolve.py history
python .agents/skills/evolve/scripts/evolve.py report
python .agents/skills/evolve/scripts/evolve.py promote --experiment-id <id>
python .agents/skills/evolve/scripts/evolve.py clean
```

Scripts emit structured JSON on stdout for reliable interpretation.

## Safety Boundaries

1. **No automatic merging** into the default branch.
2. **No modification** of evaluators, benchmark data, expected outputs, or selection logic by candidates.
3. **No network access** by default in candidate execution.
4. **No production credentials** in experiment environments.
5. **Fail closed** when configuration or safety boundaries are unclear.
6. **Hard gates always enforced**: a candidate that fails any hard gate is rejected regardless of metric improvement.

## Selection Order

Candidates are evaluated in this strict order:
1. Configuration validity
2. Patch-policy compliance (mutable paths, diff limits)
3. Build and syntax gates
4. Correctness gates (tests)
5. Security gates
6. Resource constraints
7. Statistical confidence and variance limits
8. Primary objective improvement
9. Secondary objectives
10. Maintainability tie-breakers

## Stopping Conditions

The skill stops when any of these triggers:
- Maximum generations reached
- Maximum time budget exhausted
- Maximum consecutive failures reached
- User requests stop
- No measurable improvement possible within remaining budget
- Safety boundary violation detected

## Expected Outputs

- Readiness assessment (from `assess`)
- Scaffolded `.evolve/` directory (from `init`)
- Immutable baseline record (from `baseline`)
- Structured experiment records in JSON
- Human-readable experiment reports
- Metric progression charts
- Candidate branch with explanatory commit (from `promote`)

## Ambiguous or Unmeasurable Objectives

If the user's goal cannot be reliably measured:
1. Explain why the objective is unmeasurable
2. Suggest measurable proxy objectives
3. Require explicit user approval before proceeding with a proxy
4. Document the gap in the evolution charter

Never proceed with autonomous iteration when the definition of "better" is unclear.
