# Search Strategies Reference

## Hill Climbing (Default)

The initial conservative strategy. Operates on a single "current best" candidate.

```
current_best
  → generate one candidate
  → evaluate candidate
  → if all gates pass AND improvement >= minimum_threshold:
      retain as new current_best
  → else:
      reject (or archive if within noise margin)
  → repeat within limits
```

### Strengths
- Simple to understand and debug
- Low resource usage (one candidate at a time)
- Clear lineage (each candidate has exactly one parent)
- Safe for initial deployment

### Weaknesses
- Can get stuck in local optima
- No exploration of distant solutions
- Linear search speed

### Configuration
```yaml
search:
  strategy: hill_climb
  candidates_per_generation: 1
  max_generations: 20
  maximum_consecutive_failures: 5
```

## Future Extension Points

The following strategies are defined as extension points but NOT implemented in the initial version. The runtime and experiment model support them structurally.

### Beam Search
Maintain the top-k candidates and generate variations of each.

### Tournament Selection
Generate multiple candidates per generation, evaluate all, retain the best.

### Population Search
Maintain a diverse population, apply mutations, select based on fitness.

### Island Populations
Multiple independent populations that occasionally exchange candidates.

### Pareto Frontiers
Multi-objective optimization tracking non-dominated solutions.

### Crossover
Combine elements from two successful candidates.

### Novelty Preservation
Archive unique approaches regardless of fitness to maintain search diversity.

## Strategy Selection Guidelines

| Scenario | Recommended Strategy |
|----------|---------------------|
| First time using evolve | hill_climb |
| Clear single metric | hill_climb |
| Multiple competing metrics | (future) pareto |
| Large search space | (future) population |
| Easily stuck in local optima | (future) island or novelty |
| Fast evaluator (<1 min) | (future) tournament |
| Slow evaluator (>10 min) | hill_climb |

## Experiment Budget Management

Regardless of strategy, the runtime enforces:
- Maximum generation count
- Maximum wall-clock time
- Maximum consecutive failures
- Maximum resource usage per experiment
- Safe stop at any point
