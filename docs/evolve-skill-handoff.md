# Evolve Skill: Claude Code Implementation Handoff

## Purpose

Build a reusable agent skill named **Evolve** that applies Autoresearch- and AlphaEvolve-inspired improvement loops to an existing codebase.

The skill must scaffold and operate a controlled, evaluator-driven process that can propose code changes, run them in isolation, measure the results, retain genuine improvements, reject regressions, record what happened, and repeat within explicit limits.

The solution must keep the evolution mechanics separate from the repository's application code.

The core model is:

```text
Reusable Evolve skill
    Determines and coordinates what should happen
              ↓
Runtime in the skill's scripts/ directory
    Performs deterministic experiment operations
              ↓
Repository-specific .evolve contract
    Defines what may change and what "better" means
              ↓
Isolated candidate worktrees
    Contain temporary experimental changes
```

The **skill is the product**. The repository-level `.evolve/` directory is only the repository-specific contract and configuration.

---

## Implementation Environment

Implement the skill in a standard skill location supported by the active agent environment.

For Claude Code, use:

```text
.claude/skills/evolve/
```

The design should remain portable to equivalent locations such as:

```text
.agents/skills/evolve/
.github/skills/evolve/
```

Do not create a top-level `tools/`, `evolve-runtime/`, or similar subsystem in the target repository.

---

## Non-Negotiable Architecture

The implementation has three layers.

### 1. Reusable Evolve skill

The skill contains:

- orchestration instructions;
- specialized agent definitions;
- detailed reference documentation;
- assets used to scaffold repository configuration;
- the deterministic runtime scripts that execute the loop.

### 2. Repository-specific `.evolve/` contract

The target repository contains a `.evolve/` directory that defines:

- the improvement objective;
- mutable and protected paths;
- build, test, benchmark, and validation adapters;
- evaluator definitions;
- search and execution limits;
- promotion rules;
- repository-specific context and constraints.

It must not contain the reusable evolution engine.

### 3. External runtime state

Mutable experiment state must remain outside both the application code and the skill package.

This includes:

- worktrees;
- experiment records;
- baselines;
- logs;
- model transcripts;
- reports;
- candidate artifacts;
- run state;
- experiment memory.

Use a platform-appropriate application data directory by default.

Conceptually:

```text
~/.local/share/evolve/
└── repositories/
    └── <repository-id>/
        └── runs/
            └── <run-id>/
                ├── state.json
                ├── baseline/
                ├── experiments/
                ├── worktrees/
                ├── logs/
                ├── artifacts/
                ├── memory/
                └── reports/
```

The location must be configurable.

---

## Required Skill Structure

Create the following structure:

```text
.claude/
└── skills/
    └── evolve/
        ├── SKILL.md
        ├── agents/
        │   ├── repository-analyst.md
        │   ├── objective-designer.md
        │   ├── experiment-researcher.md
        │   ├── candidate-implementer.md
        │   ├── patch-reviewer.md
        │   ├── evaluator-analyst.md
        │   └── failure-analyst.md
        ├── references/
        │   ├── architecture.md
        │   ├── evolution-readiness.md
        │   ├── objective-design.md
        │   ├── evaluator-design.md
        │   ├── search-strategies.md
        │   ├── experiment-memory.md
        │   ├── security-boundaries.md
        │   ├── promotion-policy.md
        │   ├── runtime-specification.md
        │   └── troubleshooting.md
        ├── assets/
        │   ├── evolve.yaml
        │   ├── charter.md
        │   ├── objective.yaml
        │   ├── scope.yaml
        │   ├── evaluator.yaml
        │   ├── promotion.yaml
        │   ├── readiness-report.md
        │   ├── experiment-report.md
        │   └── experiment-record.schema.json
        └── scripts/
            ├── evolve
            ├── evolve.py
            └── evolve_runtime/
                ├── __init__.py
                ├── cli.py
                ├── configuration.py
                ├── repository.py
                ├── assessment.py
                ├── scaffolding.py
                ├── baseline.py
                ├── controller.py
                ├── experiments.py
                ├── evaluators.py
                ├── execution.py
                ├── worktrees.py
                ├── policies.py
                ├── selection.py
                ├── memory.py
                ├── reporting.py
                └── promotion.py
```

Adapt internal module boundaries when implementation needs justify it, but preserve the standard top-level skill directories:

```text
SKILL.md
agents/
references/
assets/
scripts/
```

---

## Responsibilities by Skill Directory

### `SKILL.md`

`SKILL.md` is the primary orchestrator and user-facing workflow definition.

It must define:

- when the skill should be used;
- supported user intents and commands;
- the end-to-end lifecycle;
- how repository readiness is assessed;
- how improvement objectives are designed;
- when specialized agents are used;
- how `.evolve/` is scaffolded;
- how scripts are invoked;
- required safety boundaries;
- stopping conditions;
- promotion rules;
- expected outputs;
- how ambiguous or unmeasurable objectives are handled.

`SKILL.md` should not attempt to implement the experiment loop with prose alone. It must delegate deterministic work to scripts.

### `agents/`

The agent files define bounded reasoning roles.

#### Repository Analyst

Responsible for:

- understanding the repository;
- identifying languages, frameworks, and build systems;
- locating tests, benchmarks, CI, and profiling data;
- identifying possible optimization targets;
- evaluating test and benchmark reliability;
- rating evolution readiness;
- documenting gaps.

#### Objective Designer

Responsible for converting broad goals into measurable contracts.

Example:

```text
"Make the application faster"
```

becomes:

```yaml
primary_metric: api_latency_p95_ms
direction: minimize
minimum_improvement_percent: 3

hard_gates:
  - all_tests_pass
  - response_output_unchanged
  - no_security_regressions

guardrails:
  maximum_memory_increase_percent: 5
```

#### Experiment Researcher

Responsible for:

- reviewing evidence and experiment history;
- selecting a bounded target;
- creating one falsifiable hypothesis;
- identifying expected effects and risks;
- defining falsification conditions;
- avoiding materially repeated experiments.

#### Candidate Implementer

Responsible for:

- receiving one hypothesis;
- creating the smallest reasonable patch;
- obeying mutable-path and diff limits;
- avoiding unrelated refactoring;
- documenting implementation assumptions.

#### Patch Reviewer

Responsible for detecting:

- protected-file modifications;
- weakened tests;
- benchmark manipulation;
- evaluator gaming;
- hidden dependency changes;
- unnecessary complexity;
- scope violations;
- suspicious shortcuts;
- changes that make the metric look better without improving the solution.

#### Evaluator Analyst

Responsible for:

- interpreting structured evaluator results;
- distinguishing meaningful gains from noise;
- highlighting tradeoffs;
- explaining why a candidate passed or failed.

The deterministic runtime, not this agent, decides hard pass/fail gates.

#### Failure Analyst

Responsible for:

- summarizing rejected, neutral, and failed experiments;
- identifying reusable lessons;
- detecting repeated approaches;
- updating compact search memory;
- recommending whether the search should pivot, continue, or stop.

### `references/`

References contain deeper operating guidance that `SKILL.md` loads when needed.

The documents must cover:

- architecture and component boundaries;
- readiness assessment;
- objective and metric design;
- evaluator design;
- search strategies;
- experiment memory and lineage;
- security boundaries;
- promotion policy;
- runtime behavior;
- troubleshooting and recovery.

### `assets/`

Assets are templates or source materials that the skill copies, renders, or adapts.

For example:

```text
skills/evolve/assets/evolve.yaml
              ↓ scaffold and customize
repository/.evolve/evolve.yaml
```

Assets are not active repository configuration until copied into `.evolve/`.

### `scripts/`

Scripts contain the deterministic runtime.

They must handle:

- configuration validation;
- repository identity;
- Git status validation;
- worktree creation and cleanup;
- baseline creation;
- evaluator execution;
- timeouts and resource limits;
- protected-path enforcement;
- diff limits;
- metric collection;
- experiment persistence;
- experiment comparison;
- selection decisions;
- stopping and resuming;
- report generation;
- candidate branch creation;
- promotion preparation.

Scripts should emit structured JSON for reliable skill interpretation.

---

## Repository-Level `.evolve/` Structure

The skill must scaffold this directory at the target repository root:

```text
.evolve/
├── evolve.yaml
├── charter.md
├── objectives/
│   └── primary.yaml
├── evaluators/
│   ├── correctness.yaml
│   ├── performance.yaml
│   └── regression.yaml
├── adapters/
│   ├── build.sh
│   ├── test.sh
│   └── benchmark.sh
├── policies/
│   ├── scope.yaml
│   ├── dependencies.yaml
│   └── promotion.yaml
├── fixtures/
└── README.md
```

The exact evaluator and adapter filenames may vary by repository and platform.

The `.evolve/` directory must contain only repository-specific material.

### Thin adapter principle

Adapters may wrap repository-specific commands, but they must remain thin.

Example:

```bash
#!/usr/bin/env bash
set -euo pipefail

./gradlew test
```

An adapter tells the runtime how to interact with the repository. It does not implement experiment selection, mutation, memory, promotion, or orchestration.

---

## Required User Workflows

The skill should support natural-language invocation and explicit lifecycle operations equivalent to:

```text
/evolve assess
/evolve init
/evolve objective
/evolve baseline
/evolve propose
/evolve experiment
/evolve run
/evolve status
/evolve stop
/evolve resume
/evolve history
/evolve report
/evolve promote
/evolve clean
```

These do not have to be literal slash commands if the environment uses another invocation mechanism. The capabilities must be present.

### Assess

- Analyze repository readiness.
- Identify possible measurable objectives.
- Identify missing evaluators or benchmarks.
- Produce a readiness assessment.
- Do not modify application code.

### Init

- Scaffold `.evolve/` from assets.
- Customize it based on repository analysis.
- Preserve existing repository conventions.
- Never overwrite existing files without explicit approval or safe merge behavior.

### Objective

- Help define a measurable improvement target.
- Identify primary metric, hard gates, guardrails, and minimum meaningful improvement.
- Reject vague objectives that cannot be evaluated reliably.

### Baseline

- Validate configuration.
- Run all protected evaluators.
- repeat noisy measurements;
- record environment and dependency versions;
- persist an immutable baseline for the run.

### Propose

- Analyze evidence and experiment history.
- Produce a structured hypothesis.
- Do not change code.

### Experiment

- Run one complete isolated candidate experiment.
- Create a worktree.
- apply one bounded patch;
- validate and evaluate it;
- record the result;
- retain, reject, or archive it;
- clean up safely.

### Run

- Execute a bounded sequence of experiments.
- Honor generation, time, compute, cost, failure, and scope limits.
- Stop safely when any configured limit is reached.

### Status

Display:

- active run;
- current best candidate;
- recent experiments;
- budget use;
- failures;
- next planned action;
- stop state.

### Stop

- Request a safe stop.
- Complete or terminate the current atomic operation safely.
- preserve resumable state;
- do not leave worktrees or processes in an unknown state.

### Resume

- Validate persisted state.
- Continue without losing lineage or experiment memory.

### History

Display:

- experiments;
- hypotheses;
- parent-child relationships;
- metrics;
- outcomes;
- rejection reasons;
- lessons learned.

### Report

Generate a human-readable report explaining:

- the objective;
- baseline;
- experiments attempted;
- improvements found;
- failed approaches;
- tradeoffs;
- confidence and variance;
- current best candidate;
- unresolved risks;
- recommended next action.

### Promote

- Re-run confirmation tests.
- Create a reviewable candidate branch.
- Create an explanatory commit.
- Prepare a pull-request description.
- Never merge automatically.

### Clean

- Remove abandoned worktrees and temporary execution artifacts.
- Preserve durable experiment records unless explicitly told to remove them.

---

## Evolution Loop

Implement this initial loop:

```text
Inspect repository
→ establish baseline
→ select bounded target
→ generate falsifiable hypothesis
→ create isolated worktree
→ generate candidate patch
→ review patch for policy violations
→ run inexpensive validation
→ run correctness gates
→ execute focused evaluator
→ execute regression evaluators
→ repeat noisy measurements
→ compare against baseline and current best
→ retain, reject, or archive
→ record results and lessons
→ select next experiment
→ repeat within limits
```

The first implementation must use conservative, Autoresearch-style hill climbing.

```text
Current best
→ generate candidate
→ evaluate candidate
→ retain only if all gates pass and improvement is meaningful
→ otherwise reject or archive
→ repeat
```

Design extension points for AlphaEvolve-style strategies, but do not implement them until the deterministic harness is reliable.

Future strategies may include:

- multiple candidates per generation;
- beam search;
- tournament selection;
- population search;
- island populations;
- novelty preservation;
- crossover;
- Pareto frontiers;
- open-ended archives.

---

## Readiness Assessment

Before autonomous changes are enabled, the skill must produce a repository readiness assessment.

The assessment must cover:

- repository purpose;
- languages and frameworks;
- build system;
- current tests;
- current benchmarks;
- CI configuration;
- reproducibility;
- external dependencies;
- possible optimization targets;
- available measurable objectives;
- evaluator quality;
- test reliability;
- benchmark variability;
- security constraints;
- estimated experiment duration;
- recommended mutable scope;
- recommended protected scope;
- gaps that must be resolved;
- overall suitability.

Use one of these ratings:

- High suitability
- Moderate suitability with evaluator work
- Low suitability for autonomous evolution
- Not currently suitable

Do not assume that existing tests or benchmarks are sufficient. Verify them.

---

## Configuration Model

Create a versioned configuration schema.

A representative `.evolve/evolve.yaml` should support:

```yaml
version: 1

project:
  name: repository-name

runtime:
  data_directory: auto

scope:
  mutable_paths: []
  protected_paths: []
  max_changed_files: 5
  max_diff_lines: 250
  allow_new_dependencies: false

commands:
  build: ""
  test: ""

objective:
  primary:
    name: ""
    command: ""
    direction: minimize
    result_path: ""

  hard_gates: []
  secondary_metrics: []

search:
  strategy: hill_climb
  candidates_per_generation: 1
  max_generations: 20
  maximum_consecutive_failures: 5

validation:
  repeated_trials: 3
  minimum_improvement_percent: 2
  maximum_variance_percent: 3

execution:
  sandbox: container
  network_access: false
  timeout_minutes: 15
  cpu_limit: 4
  memory_limit_gb: 8

promotion:
  create_candidate_branch: true
  create_pull_request: false
  automatically_merge: false
  require_human_review: true
```

Validate configuration before every run.

Fail closed when required settings are missing, invalid, or ambiguous.

---

## Objective and Selection Model

Do not reduce all outcomes to a single weighted score that can override correctness.

Selection order must be:

1. configuration validity;
2. patch-policy compliance;
3. build and syntax gates;
4. correctness gates;
5. security gates;
6. resource constraints;
7. statistical confidence and variance limits;
8. primary objective;
9. secondary objectives;
10. maintainability and complexity tie-breakers.

A candidate must never be retained if it fails a hard gate, even when its primary metric improves.

Use a clear primary objective for the first implementation.

Support Pareto comparison only as a future extension point.

---

## Evaluator Design

Evaluators must be:

- reproducible;
- deterministic where practical;
- independently executable;
- versioned;
- structured-output based;
- explicit about units and optimization direction;
- protected from candidate modification;
- read-only from the candidate's perspective.

Use staged evaluation:

```text
Configuration validation
→ patch-policy validation
→ syntax or compilation
→ static checks
→ focused tests
→ full correctness tests
→ focused benchmark
→ regression benchmark
→ repeated confirmation trials
```

Reject invalid candidates as early as practical.

### Protected evaluator boundary

Candidate changes must never be allowed to modify:

- evaluator implementations;
- benchmark data;
- expected outputs;
- selection fixtures;
- baseline results;
- experiment history;
- mutable and protected path policies;
- promotion rules;
- runtime security controls;
- selection logic;
- the code that decides whether the candidate succeeded.

Run evaluators from outside the candidate worktree when practical, or mount them read-only.

Detect and reject attempts to:

- skip tests;
- weaken assertions;
- change benchmark inputs;
- fabricate evaluator output;
- bypass commands;
- manipulate timing behavior;
- modify resource limits;
- read hidden expected outputs improperly;
- alter experiment records;
- change the definition of success.

---

## Experiment Model

Every experiment must have a durable structured record.

Required fields include:

- experiment ID;
- run ID;
- parent experiment ID;
- parent commit;
- target component;
- observation;
- hypothesis;
- proposed change;
- expected effect;
- risks;
- falsification conditions;
- files changed;
- patch hash;
- model and tool metadata;
- execution environment;
- evaluator results;
- metric variance;
- comparison with baseline;
- comparison with parent;
- final status;
- rejection reason;
- lessons learned;
- timestamps;
- resource usage.

Supported statuses should include:

- proposed
- preparing
- implementing
- invalid
- evaluating
- rejected
- neutral
- retained
- qualified
- promoted
- failed
- interrupted

Use JSON Schema for validation.

---

## Experiment Memory

Maintain three distinct forms of memory.

### Raw record

The complete structured experiment record and related artifacts.

### Search memory

Compact evidence-backed summaries used to inform future experiments:

- approaches tried;
- observed bottlenecks;
- confirmed improvements;
- failed approaches;
- known tradeoffs;
- equivalent experiments to avoid;
- unresolved questions.

### Lineage

Parent-child relationships between experiments and retained candidates.

Do not pass every raw transcript to every future agent invocation. Build concise summaries from durable evidence.

---

## Execution Isolation

Each candidate experiment must use:

- a dedicated Git worktree;
- an ephemeral or tightly controlled execution environment;
- no production credentials;
- no production system access;
- no network access by default;
- CPU, memory, process, and time limits;
- captured standard output and error;
- deterministic environment metadata;
- safe process termination;
- reliable cleanup.

Do not execute candidate code with unrestricted access to the developer's home directory.

The runtime must verify a clean and understood repository state before creating experiments.

---

## Runtime Output Contract

Runtime commands should emit structured JSON.

Example:

```json
{
  "status": "retained",
  "run_id": "run-2026-07-26-001",
  "experiment_id": "exp-0017",
  "parent_experiment_id": "exp-0012",
  "primary_metric": {
    "name": "api_latency_p95_ms",
    "unit": "ms",
    "baseline": 218.4,
    "candidate": 198.7,
    "improvement_percent": 9.02,
    "variance_percent": 1.14
  },
  "gates": {
    "build": "passed",
    "unit_tests": "passed",
    "regression_tests": "passed",
    "security": "passed"
  },
  "files_changed": [
    "src/example.py"
  ],
  "report_path": "/path/to/report.md"
}
```

Human-readable logs may also be produced, but structured output is required.

---

## Human Approval Boundary

Autonomy is allowed inside the isolated experiment environment.

Promotion into the repository remains human-controlled.

A promoted candidate must include:

- hypothesis;
- implementation summary;
- changed files;
- baseline metrics;
- candidate metrics;
- repeated-trial results;
- variance;
- all passed gates;
- failed or skipped evaluations;
- known risks;
- reproduction instructions;
- rollback instructions;
- experiment lineage.

Never automatically merge into the default branch.

Never silently alter the user's current working branch.

---

## Implementation Phases

Implement incrementally.

### Phase 1: Skill scaffold and design

Deliver:

- complete skill directory structure;
- initial `SKILL.md`;
- agent role definitions;
- reference documents;
- scaffold assets;
- runtime architecture;
- repository readiness assessment for the current repository.

### Phase 2: Deterministic runtime

Implement:

- configuration schema and validation;
- runtime data directory resolution;
- repository identity;
- Git worktree isolation;
- evaluator execution;
- timeout handling;
- baseline recording;
- experiment persistence;
- structured JSON output;
- reports;
- cleanup.

Use manually supplied or deterministic fixture patches before autonomous code generation.

### Phase 3: Single autonomous experiment

Implement:

- structured hypothesis generation;
- bounded candidate patch generation;
- patch review;
- one complete candidate experiment;
- retain and reject paths.

### Phase 4: Autonomous hill-climbing run

Implement:

- repeated experiments;
- current-best selection;
- generation and time budgets;
- maximum consecutive failure handling;
- stop and resume;
- experiment memory;
- duplicate-approach detection.

### Phase 5: Promotion

Implement:

- confirmation evaluation;
- qualified candidate branch creation;
- explanatory commit;
- pull-request-ready report;
- reproduction and rollback guidance.

Do not skip directly to autonomous iteration before the deterministic harness is proven.

---

## Testing Requirements

Create automated tests for:

- configuration validation;
- missing required configuration;
- repository identity;
- runtime directory resolution;
- mutable-path enforcement;
- protected-path enforcement;
- changed-file limits;
- changed-line limits;
- worktree creation;
- worktree cleanup;
- evaluator execution;
- evaluator timeout;
- structured evaluator output;
- malformed output;
- baseline immutability;
- metric comparison;
- variance handling;
- minimum-improvement thresholds;
- hard-gate rejection;
- candidate retention;
- interruption;
- safe stop;
- resume;
- experiment lineage;
- search-memory updates;
- report generation;
- promotion behavior;
- attempts to alter evaluators;
- attempts to weaken tests;
- failed builds;
- flaky benchmarks;
- abandoned worktrees;
- dirty repository state;
- unsafe network or credential access.

Use a small fixture repository for end-to-end tests. Do not rely on the target application repository as the only integration test.

---

## Required Documentation

The completed skill must document:

- installation and supported skill locations;
- prerequisites;
- repository readiness assessment;
- `.evolve/` structure;
- configuration fields;
- objective design;
- evaluator creation;
- adapter creation;
- runtime state location;
- security model;
- command or workflow usage;
- baseline creation;
- running one experiment;
- running an autonomous loop;
- stopping and resuming;
- reviewing history;
- interpreting reports;
- promoting candidates;
- cleanup;
- troubleshooting;
- extension points;
- known limitations.

---

## Definition of Done

The initial release is complete when all of the following are true:

1. The Evolve skill exists under a valid skill folder.
2. The skill contains `SKILL.md`, `agents/`, `references/`, `assets/`, and `scripts/`.
3. The deterministic runtime lives under the skill's `scripts/` directory.
4. No reusable evolution engine is added as a top-level subsystem in the target repository.
5. The skill can assess the current repository and produce a readiness rating.
6. The skill can scaffold a repository-specific `.evolve/` contract.
7. The `.evolve/` contract is validated before use.
8. A reproducible baseline can be established.
9. One experiment can run entirely in an isolated worktree.
10. Candidate code cannot modify protected evaluators or policies.
11. Invalid candidates are rejected before expensive evaluation.
12. Experiment records survive interruption.
13. Runs can be stopped and resumed safely.
14. Search memory prevents materially equivalent failed experiments from being repeated without justification.
15. A fixture demonstrates both retained and rejected candidates.
16. The system produces a complete human-readable report.
17. A qualified candidate can be promoted to a reviewable branch.
18. No autonomous path can merge into the default branch.
19. Setup, configuration, execution, security, troubleshooting, and extension are documented.
20. The implementation is usable from Claude Code without requiring the user to reconstruct the architecture manually.

---

## Working Rules for Claude Code

Follow these rules throughout implementation:

- Inspect before editing.
- Preserve the architecture in this document.
- Keep the skill reusable.
- Keep `.evolve/` repository-specific.
- Keep mutable runtime data outside the skill and application code.
- Prefer small, reversible changes.
- Make no unrelated repository changes.
- Do not hide failed experiments.
- Do not claim an improvement without reproducible evaluator evidence.
- Treat evaluator quality as more important than mutation sophistication.
- Fail closed when configuration or safety boundaries are unclear.
- Never weaken tests to improve a score.
- Never allow the candidate to redefine success.
- Never merge autonomous changes.
- Record architectural decisions and assumptions.
- Stop and document the gap when a trustworthy definition of improvement cannot be established.

---

## Initial Assignment

Begin with the following sequence:

1. Inspect the current repository and identify the correct skill location.
2. Create the Evolve skill scaffold under `.claude/skills/evolve/` unless an existing repository convention requires another supported location.
3. Produce a repository evolution-readiness assessment.
4. Produce the detailed architecture and runtime design in `references/`.
5. Define the initial `SKILL.md` orchestration workflow.
6. Create the agent role files.
7. Create the scaffold assets.
8. Implement Phase 2, the deterministic runtime.
9. Create and test a small fixture repository.
10. Demonstrate baseline, retain, reject, stop, resume, report, and cleanup behavior.
11. Only after Phase 2 is reliable, implement one autonomous experiment.
12. Present the implementation, tests, unresolved risks, and recommended next phase for review.

Do not begin with an unrestricted autonomous loop against the production repository.

