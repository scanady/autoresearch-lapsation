# Promotion Policy Reference

## Principles

1. **Human-controlled promotion**: autonomous changes stop at the experiment boundary
2. **Confirmation before promotion**: re-run all evaluators on the promotion candidate
3. **Reviewable output**: produce a branch, commit, and report suitable for human review
4. **Never auto-merge**: the skill never merges into the default branch
5. **Rollback instructions**: every promotion includes how to undo it

## Promotion Workflow

```
Candidate identified as qualified
  → Re-run all evaluators (confirmation)
  → All gates must pass again
  → Create candidate branch from current best
  → Apply the candidate patch as a single commit
  → Generate promotion report
  → Present for human review
  → (Human decides to merge or reject)
```

## Promotion Criteria

A candidate is eligible for promotion when:
1. All hard gates pass on confirmation evaluation
2. Primary metric improvement exceeds minimum threshold
3. No guardrail violations
4. Variance across repeated trials is within bounds
5. The candidate has a clean lineage from the baseline

## Promotion Artifacts

### Candidate Branch
- Branch name: `evolve/<run-id>/<experiment-id>`
- Based on the commit where the run started
- Contains one commit with the candidate changes

### Commit Message
```
evolve: <brief description of improvement>

Experiment: <experiment-id>
Run: <run-id>
Primary metric: <baseline> → <candidate> (<improvement>%)
Hypothesis: <one-line hypothesis>

Hard gates: all passed
Repeated trials: <count> runs, variance <variance>%

See promotion report for full details.
```

### Promotion Report

The report must include:
- Objective and primary metric definition
- Baseline metrics
- Candidate metrics
- Improvement percentage and confidence
- Repeated trial results with variance
- All gate results
- Changed files and diff summary
- Hypothesis and reasoning
- Experiment lineage
- Known risks and tradeoffs
- Reproduction instructions
- Rollback instructions

### Reproduction Instructions
```
1. Checkout commit <parent-commit>
2. Apply patch from <patch-path>
3. Run: <build command>
4. Run: <test command>
5. Run: <benchmark command>
6. Expected primary metric: <value> ± <variance>
```

### Rollback Instructions
```
1. git checkout <default-branch>
2. git branch -D evolve/<run-id>/<experiment-id>
3. Baseline model checkpoint: <path>
```

## Policy Configuration

```yaml
promotion:
  create_candidate_branch: true
  create_pull_request: false
  automatically_merge: false
  require_human_review: true
  confirmation_trials: 3
  branch_prefix: "evolve"
```

`automatically_merge` must always be `false` in the initial implementation.
