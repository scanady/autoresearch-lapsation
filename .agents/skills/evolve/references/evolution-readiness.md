# Evolution Readiness Reference

## Assessment Criteria

A repository must meet minimum criteria before autonomous evolution is safe and productive.

### Required Infrastructure

| Criterion | Required | Description |
|-----------|----------|-------------|
| Build system | Yes | Deterministic build that produces consistent output |
| Test suite | Yes | At least one test suite that can detect regressions |
| Measurable metric | Yes | At least one quantitative metric with clear direction |
| Version control | Yes | Git repository with clean working state |
| Reproducibility | Yes | Results should be reproducible given same inputs |

### Strongly Recommended

| Criterion | Description |
|-----------|-------------|
| Benchmarks | Quantitative performance or quality benchmarks |
| CI pipeline | Automated build and test execution |
| Pinned dependencies | Exact dependency versions for reproducibility |
| Seeded randomness | Deterministic random behavior for comparability |
| Isolated test environment | Tests don't depend on external services |

### Assessment Dimensions

1. **Test reliability**: Do tests pass consistently? Any flaky tests?
2. **Benchmark variability**: How much do benchmark results vary between identical runs?
3. **Evaluator coverage**: Do existing evaluators cover the optimization target?
4. **Build time**: How long does a full build + test cycle take?
5. **Isolation capability**: Can experiments run without affecting other work?
6. **Rollback safety**: Can changes be safely reverted?

## Readiness Ratings

### High Suitability
- Reliable test suite with >80% pass rate over 5 runs
- Benchmark variability <3% between identical runs
- Clear measurable optimization target
- Build + test cycle under 15 minutes
- Deterministic build system

### Moderate Suitability with Evaluator Work
- Tests exist but some are flaky or environment-dependent
- Benchmarks exist but variability is 3-10%
- Optimization target exists but needs a formal evaluator
- Some manual steps in the build process

### Low Suitability for Autonomous Evolution
- Minimal test coverage
- No benchmarks or high variability (>10%)
- Unclear optimization targets
- Long build cycles (>30 minutes)
- External service dependencies in tests

### Not Currently Suitable
- No tests
- No measurable objectives
- Non-deterministic builds
- Repository in unstable state
- Cannot safely isolate experiments

## Gap Resolution

For each identified gap, provide:
1. What is missing
2. Why it matters for evolution
3. Specific steps to resolve it
4. Estimated effort to resolve
5. Whether evolution can proceed with reduced confidence
