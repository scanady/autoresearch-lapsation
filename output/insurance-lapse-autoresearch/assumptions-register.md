# Assumptions Register

| Assumption | Risk If Wrong | Status |
|---|---|---|
| `POLICY STATUS == Lapse` is the correct positive target for lapsation prediction. | The model could optimize for the wrong business outcome. | Open |
| `Surrender`, `Death`, and `Expired` should be treated as non-lapse negatives in the initial binary framing. | The target may mix distinct exit behaviors that deserve separate treatment. | Open |
| The two-digit year in `Issue Date` is intended to be parsed with `%y-%b`. | Temporal features may shift if the date encoding means something else. | Open |
| Median imputation for `Premium` and `BENEFIT` is acceptable as the fixed baseline transform. | A different missing-data mechanism may carry stronger signal or require segment-level imputation. | Open |
| CPU-first tree ensembles are a suitable baseline despite the single-GPU-capable environment. | If the data strongly favors neural tabular models, the initial search space could underperform. | Open |