# Evaluator Design Reference

## Principles

1. **Reproducible**: same inputs produce same outputs
2. **Deterministic**: where practical, eliminate randomness in evaluation
3. **Independent**: each evaluator runs without depending on others
4. **Versioned**: evaluator changes are tracked and recorded
5. **Structured output**: emit parseable JSON, not free text
6. **Protected**: candidates cannot modify evaluators
7. **Staged**: run cheap evaluators first, expensive ones later

## Evaluator Types

### Gate Evaluators
Binary pass/fail checks. A failure rejects the candidate immediately.

```yaml
evaluator:
  name: unit_tests
  type: gate
  command: "./adapters/test.sh"
  expected: exit_code_0
  timeout_minutes: 10
  stage: correctness
```

### Metric Evaluators
Produce a numeric measurement for comparison.

```yaml
evaluator:
  name: primary_benchmark
  type: metric
  command: "./adapters/benchmark.sh"
  result_path: "benchmark_results.json"
  result_key: "latency_p95_ms"
  direction: minimize
  unit: ms
  repeated_trials: 3
  timeout_minutes: 15
  stage: benchmark
```

### Check Evaluators
Produce structured warnings or informational output.

```yaml
evaluator:
  name: complexity_check
  type: check
  command: "./adapters/complexity.sh"
  result_path: "complexity_results.json"
  stage: validation
```

## Evaluation Stages

Run in order; stop on first gate failure:

1. **configuration**: validate evolve.yaml and patch metadata
2. **policy**: check mutable paths, diff limits, dependency rules
3. **syntax**: compilation, linting, type checking
4. **static**: static analysis, security scanning
5. **focused_test**: tests directly related to changed code
6. **correctness**: full test suite
7. **focused_benchmark**: benchmark directly related to optimization target
8. **regression_benchmark**: broader benchmark suite
9. **confirmation**: repeated trials for statistical confidence

## Output Format

Every evaluator must emit JSON:

```json
{
  "evaluator": "unit_tests",
  "type": "gate",
  "status": "passed",
  "duration_seconds": 45.2,
  "details": {}
}
```

For metric evaluators:

```json
{
  "evaluator": "primary_benchmark",
  "type": "metric",
  "status": "completed",
  "duration_seconds": 120.5,
  "value": 198.7,
  "unit": "ms",
  "trials": [199.1, 198.2, 198.8],
  "variance_percent": 0.23
}
```

## Protected Evaluator Boundary

Candidates must NEVER be allowed to modify:
- Evaluator implementations
- Benchmark data or inputs
- Expected outputs or golden files
- Selection logic or policies
- Baseline results
- Experiment records
- The definition of success

### Detection

The runtime must detect and reject attempts to:
- Skip or weaken test assertions
- Change benchmark inputs or expected results
- Fabricate evaluator output
- Modify resource limits or timeouts
- Add evaluation-aware branching
- Alter experiment history

### Enforcement

- Run evaluators from outside the candidate worktree when practical
- Mount evaluator files read-only
- Hash evaluator files before and after candidate execution
- Compare evaluator outputs against known patterns
