# Data Manifest
- Raw source: `data/Kaggle.csv`
- Raw SHA-256: `e87b06af35de0bf90ad487aedb94a626cfd2ab619dc7b00f49822eb1f442d2d3`
- Raw row count: `185560`
- Processed training rows: `148448`
- Processed validation rows: `37112`
- Train split file: `data/insurance-lapse-autoresearch/train.csv`
- Validation split file: `data/insurance-lapse-autoresearch/val.csv`
- Split seed: `42`
- Transform lineage: rename columns -> derive binary lapse target -> median impute `benefit` and `premium` -> add domain ratios / flags / issue-date features -> stratified split.
