# Evolution Configuration

This directory contains the configuration contract for the Evolve skill.

## Repository: autoresearch-lapsation

## Structure

```
.evolve/
├── evolve.yaml         # Main configuration
├── charter.md          # Evolution charter and constraints
├── objectives/         # Measurable improvement targets
│   └── primary.yaml
├── evaluators/         # Evaluation definitions
│   └── correctness.yaml
├── adapters/           # Build/test/benchmark wrappers
│   ├── build.sh
│   ├── test.sh
│   └── benchmark.sh
├── policies/           # Scope, dependency, and promotion rules
│   ├── scope.yaml
│   └── promotion.yaml
└── fixtures/           # Test data for evaluators
```

## Usage

1. Edit `evolve.yaml` to configure scope, objectives, and limits
2. Customize adapter scripts for your build/test/benchmark commands
3. Define evaluators in `evaluators/`
4. Set scope policies in `policies/scope.yaml`
5. Run `evolve validate` to check configuration
6. Run `evolve baseline` to establish baseline measurements
7. Run `evolve experiment --hypothesis "..."` to run one experiment
