---
description: "Use when running autoresearch experiments, tuning train.py, or deciding keep versus discard for the insurance lapse project. Enforces one logged experiment per change and forbids side probes."
applyTo: "src/insurance_lapse_autoresearch/train.py"
---

# Autoresearch Process Rules

This file defines train.py-scoped autoresearch rules.

- Canonical process authority: .evolve/charter.md and .evolve/evolve.yaml.
- Keep train.py changes to one coherent experiment idea at a time.
- Run real experiments only through PYTHONPATH=src python -m insurance_lapse_autoresearch.run_experiment --description "...".
- Do not use side probes or off-log metric checks to rank ideas.
- Keep or discard using output/insurance-lapse-autoresearch/results.jsonl and output/insurance-lapse-autoresearch/run.log plus evolve criteria.