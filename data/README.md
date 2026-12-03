# Data

`mammographic_masses.data` is the **UCI Mammographic Mass** dataset (961 cases), the file that
`ML_Project_Dataset_1.ipynb` loads. Columns, in order: BI-RADS, Age, Shape, Margin, Density, Severity
(0 = benign, 1 = malignant). Missing values are `?`.

Source: M. Elter, R. Schulz-Wendtland, T. Wittenberg (2007). Mammographic Mass [Dataset].
UCI Machine Learning Repository. https://doi.org/10.24432/C53K6Z (CC BY 4.0).

`services/registry/scripts/train_team_models.py` trains the team's SVM and XGBoost from this file,
using the notebook's curated subset and fixed split, with imputation/scaling fitted on training data only. `python infra/dev.py --real` runs it automatically.
