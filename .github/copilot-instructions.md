# Project Guidelines

## Autoresearch Process

- The experiment process is part of the repository contract. Follow [src/insurance_lapse_autoresearch/program.md](/home/sean/_dev-other/autoresearch-lapsation/src/insurance_lapse_autoresearch/program.md) before launching or evaluating experiments.
- During autoresearch, treat [src/insurance_lapse_autoresearch/prepare.py](/home/sean/_dev-other/autoresearch-lapsation/src/insurance_lapse_autoresearch/prepare.py) as read-only and modify only [src/insurance_lapse_autoresearch/train.py](/home/sean/_dev-other/autoresearch-lapsation/src/insurance_lapse_autoresearch/train.py) unless the user explicitly asks to change the process.
- Do not use side probes, inline Python snippets, or unlogged shell experiments to choose ideas. Every real experiment must go through `PYTHONPATH=src python -m insurance_lapse_autoresearch.run_experiment --description "..."`.
- Use [output/insurance-lapse-autoresearch/results.jsonl](/home/sean/_dev-other/autoresearch-lapsation/output/insurance-lapse-autoresearch/results.jsonl) and [output/insurance-lapse-autoresearch/run.log](/home/sean/_dev-other/autoresearch-lapsation/output/insurance-lapse-autoresearch/run.log) as the source of truth for keep/discard decisions.

## Build And Test

- Prepare data: `PYTHONPATH=src python -m insurance_lapse_autoresearch.prepare`
- Run one experiment: `PYTHONPATH=src python -m insurance_lapse_autoresearch.run_experiment --description "<idea>"`
- Refresh charts: `PYTHONPATH=src python -m insurance_lapse_autoresearch.visualize_results`

## Conventions

- If the experiment protocol itself changes, update [src/insurance_lapse_autoresearch/program.md](/home/sean/_dev-other/autoresearch-lapsation/src/insurance_lapse_autoresearch/program.md) and the matching output docs before resuming model search.
- If a result matters, it should exist in `results.jsonl`, `run.log`, or the experiment journal.