# Experiment Memory Reference

## Three Forms of Memory

### 1. Raw Record
The complete structured experiment record with all metadata, metrics, and artifacts.
- Stored as JSON files in `experiments/<exp-id>/record.json`
- Never modified after creation (append-only)
- Includes full evaluator outputs, patch content, environment metadata

### 2. Search Memory
Compact evidence-backed summaries used to inform future experiments.
- Stored in `memory/search_memory.json`
- Updated after each experiment by the failure analyst
- Consulted by the experiment researcher before proposing

Structure:
```json
{
  "approaches_tried": [
    {
      "approach": "increase max_iter to 800",
      "experiments": ["exp-0005", "exp-0008"],
      "outcome": "rejected",
      "lesson": "Max iterations beyond 650 cause overfitting without metric improvement"
    }
  ],
  "confirmed_improvements": [
    {
      "approach": "reduce validation_fraction to 0.03",
      "experiment": "exp-0021",
      "improvement": "+0.0012 primary_metric"
    }
  ],
  "known_bottlenecks": [
    "Training time scales linearly with n_estimators for RF/ET"
  ],
  "failed_approaches": [
    {
      "approach": "Random Forest model family",
      "experiments": ["exp-0010", "exp-0011"],
      "reason": "Consistently 2-3% below HGB on primary_metric"
    }
  ],
  "known_tradeoffs": [
    "Larger max_leaf_nodes improves AUC-ROC but can hurt precision_at_top_decile"
  ],
  "equivalent_experiments_to_avoid": [
    "Do not retry learning_rate < 0.02 (exp-0007 showed convergence failure)"
  ],
  "unresolved_questions": [
    "Would feature selection improve or hurt given current feature set?"
  ]
}
```

### 3. Lineage
Parent-child relationships between experiments.
- Stored in `memory/lineage.json`
- Tracks which candidate each experiment was based on
- Enables tracing the evolution path from baseline to current best

```json
{
  "exp-0001": { "parent": null, "status": "retained", "description": "baseline" },
  "exp-0002": { "parent": "exp-0001", "status": "retained", "description": "..." },
  "exp-0003": { "parent": "exp-0002", "status": "rejected", "description": "..." }
}
```

## Memory Management

### Size Limits
- Search memory should stay under 100 entries per category
- Old entries can be compressed into summary entries
- Raw records are preserved indefinitely (disk space permitting)

### Duplicate Detection
Before proposing a new experiment, check search memory for:
1. Exact match: same approach description
2. Semantic match: same parameter changes with different values in a failed range
3. Equivalent outcome: approach that was already shown to be ineffective

A materially equivalent experiment requires explicit justification to retry.

### Memory Updates
After each experiment:
1. Record raw experiment result
2. Update lineage graph
3. If rejected/failed/neutral: failure analyst produces a search memory update
4. If retained: record in confirmed_improvements
5. Compress old entries if memory exceeds size limits

## Context Window Management

Do NOT pass every raw transcript to every agent invocation. Instead:
1. Build concise summaries from durable evidence
2. Pass only relevant search memory entries to the experiment researcher
3. Pass only the current hypothesis and patch to the reviewer
4. Pass only metric results to the evaluator analyst
