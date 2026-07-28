# Objective Design Reference

## Principles

1. **Measurability**: every objective must have a reproducible, automated measurement
2. **Direction**: every metric must have a clear optimization direction (minimize or maximize)
3. **Threshold**: every primary metric must have a minimum meaningful improvement
4. **Correctness first**: hard gates (tests, security) always take priority over metrics
5. **Single primary**: use one primary metric for hill climbing; secondary metrics inform but don't override

## Anatomy of an Objective

```yaml
primary_metric:
  name: string          # human-readable name
  command: string       # shell command that produces the metric
  result_path: string   # path to structured output (optional)
  result_key: string    # JSON key within output (optional)
  direction: minimize | maximize
  unit: string          # e.g., "ms", "percent", "score"
  minimum_improvement_percent: float  # smallest meaningful change

hard_gates:
  - name: string
    command: string
    expected: "exit_code_0" | "output_contains:<pattern>"

guardrails:
  - name: string
    metric: string
    direction: minimize | maximize
    maximum_degradation_percent: float

secondary_metrics:
  - name: string
    command: string
    direction: minimize | maximize
    unit: string
```

## Common Objective Patterns

### Performance Optimization
- Primary: latency (p50, p95, p99), throughput, response time
- Gates: all tests pass, output correctness unchanged
- Guardrails: memory usage, CPU usage, binary size

### Model Quality
- Primary: accuracy, AUC-ROC, F1, composite metric
- Gates: validation set unchanged, no data leakage, no test weakening
- Guardrails: training time, model size, inference time

### Code Quality
- Primary: test coverage, static analysis score, complexity reduction
- Gates: all existing tests pass, no regressions
- Guardrails: build time, dependency count

### Resource Efficiency
- Primary: memory usage, CPU time, disk I/O
- Gates: correctness tests pass, output unchanged
- Guardrails: latency, throughput

## Anti-Patterns

- **Composite scores that hide regressions**: a weighted average that can improve by degrading one component
- **Easily gamed metrics**: metrics that improve with trivial changes (e.g., caching test inputs)
- **Environment-dependent metrics**: measurements that vary significantly across machines
- **Unmeasurable goals**: "make the code cleaner" without a measurable proxy
- **Conflicting objectives without priority**: two metrics that cannot both improve

## Metric Validation

Before accepting an objective:
1. Run the measurement command 3 times on unchanged code
2. Verify variance is within acceptable bounds
3. Confirm the measurement is automated and non-interactive
4. Confirm the output format is parseable
5. Verify the metric actually measures what it claims to measure
