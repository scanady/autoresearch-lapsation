# Quick Start

1. Activate the repo virtualenv.
2. Install dependencies if needed:
   - `pip install -e .`
   - or run commands with `PYTHONPATH=src` without installing the package
3. Build the fixed data artifacts:
   - `PYTHONPATH=src python -m insurance_lapse_autoresearch.prepare`
4. Run the baseline experiment through the blessed runner:
   - `PYTHONPATH=src python -m insurance_lapse_autoresearch.run_experiment --description "baseline"`
5. Generate monitoring charts:
   - `PYTHONPATH=src python -m insurance_lapse_autoresearch.visualize_results`
6. For autonomous iteration, follow `src/insurance_lapse_autoresearch/program.md`, only modify `src/insurance_lapse_autoresearch/train.py`, and launch each run with `run_experiment`.