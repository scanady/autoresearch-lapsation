---
description: "Use when running autoresearch experiments, tuning train.py, or deciding keep versus discard for the insurance lapse project. Enforces one logged experiment per change and forbids side probes."
applyTo: "src/insurance_lapse_autoresearch/train.py"
---

# Autoresearch Process Rules

- Make one coherent experiment change at a time in `train.py`.
- After changing `train.py`, run the experiment only through `PYTHONPATH=src python -m insurance_lapse_autoresearch.run_experiment --description "..."`.
- Do not run inline Python probes, shell probes, or off-log metric checks to rank ideas during autoresearch.
- Keep or discard using `results.jsonl`, `run.log`, and the criteria in `program.md`.
- If the process needs to change, stop tuning `train.py` and update the process docs first.