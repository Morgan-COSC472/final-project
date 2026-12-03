"""Train the team's two real models from ML_Project_Dataset_1.ipynb and save them for the registry.

This repeats Grace's notebook step by step, without Colab, so anyone can rebuild the models
with the same library versions the app runs:
  1. load data/mammographic_masses.data (UCI Mammographic Mass dataset, '?' = missing)
  2. drop exact duplicate rows, treat the BI-RADS typo 55 as missing
  3. drop rows whose features match but whose diagnoses conflict
  4. fill Age with the median and the other features with the most common value
  5. stratified 80/20 split, random_state=42
  6. train SVM (scaled inputs) and XGBoost with the notebook's settings, and score both on the test set
  7. train a third model: XGBoost tuned by a grid search that only sees the training set
     (5-fold cross-validation, scored by F2, which counts catching a cancer twice as much as
     avoiding a false alarm), then score it on the same untouched test set

Output (in services/registry/incoming/ by default, which Git ignores):
  mammographic-svm.joblib, mammographic-xgboost.joblib,
  mammographic-xgboost-tuned.joblib                     registry bundles
  team-model-metrics.json                               test scores, read by infra/seed_real.py

Usage: python services/registry/scripts/train_team_models.py
"""
import argparse
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import accuracy_score, f1_score, fbeta_score, make_scorer, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA = ROOT / 'data' / 'mammographic_masses.data'
DEFAULT_OUTPUT = ROOT / 'services' / 'registry' / 'incoming'
FEATURES = ['BI-RADS', 'Age', 'Shape', 'Margin', 'Density']
TARGET = 'Severity'  # 0 = benign, 1 = malignant
SAMPLE = [[4, 55, 3, 4, 2]]
# Test-set accuracy reported in the notebook, used to check that this script matches it.
NOTEBOOK_ACCURACY = {'svm': 0.7731, 'xgboost': 0.7983}
# Version 3's search space. scale_pos_weight > 1 makes missing a cancer cost more during training.
TUNING_GRID = {
    'max_depth': [2, 3, 4],
    'n_estimators': [100, 200],
    'learning_rate': [0.05, 0.1],
    'scale_pos_weight': [1.0, 1.5, 2.0],
}


def load_and_clean(path):
    df = pd.read_csv(path, names=FEATURES + [TARGET], na_values='?')
    df = df.drop_duplicates().copy()                          # notebook cell 11
    df.loc[df['BI-RADS'] == 55, 'BI-RADS'] = np.nan           # cell 12
    conflict = df.groupby(FEATURES, dropna=False)[TARGET].transform('nunique') > 1   # cell 18
    df = df[~conflict].copy()
    df['Age'] = df['Age'].fillna(df['Age'].median())
    for column in ['BI-RADS', 'Shape', 'Margin', 'Density']:
        df[column] = df[column].fillna(df[column].mode()[0])
    return df


def score(model, x_test, y_test):
    predictions = model.predict(x_test)
    probabilities = model.predict_proba(x_test)[:, 1]
    return {
        'accuracy': float(accuracy_score(y_test, predictions)),
        'precision': float(precision_score(y_test, predictions)),
        'recall': float(recall_score(y_test, predictions)),
        'f1': float(f1_score(y_test, predictions)),
        'roc_auc': float(roc_auc_score(y_test, probabilities)),
    }


def build_models():
    from xgboost import XGBClassifier
    import xgboost
    return {
        # The SVM was trained on standardized inputs, so the scaler is packaged with it.
        'svm': {
            'label': 'SVM (RBF kernel)',
            'model': Pipeline([('scaler', StandardScaler()),
                               ('classifier', SVC(kernel='rbf', C=1.0, probability=True, random_state=42))]),
            'hyperparameters': {'kernel': 'rbf', 'C': 1.0, 'probability': True, 'random_state': 42, 'scaling': 'StandardScaler'},
        },
        'xgboost': {
            'label': f'XGBoost {xgboost.__version__}',
            'model': XGBClassifier(n_estimators=100, max_depth=3, learning_rate=0.1, random_state=42, eval_metric='logloss'),
            'hyperparameters': {'n_estimators': 100, 'max_depth': 3, 'learning_rate': 0.1, 'random_state': 42},
        },
    }


def tune_xgboost(x_train, y_train):
    """Grid search on the training set only, so the test set stays a fair, unseen check."""
    from xgboost import XGBClassifier
    search = GridSearchCV(
        XGBClassifier(random_state=42, eval_metric='logloss', n_jobs=1),
        TUNING_GRID,
        scoring=make_scorer(fbeta_score, beta=2),
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42),
        n_jobs=-1,
    )
    search.fit(x_train, y_train)
    params = {k: (float(v) if isinstance(v, float) else v) for k, v in search.best_params_.items()}
    return search.best_estimator_, params, float(search.best_score_)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data', type=Path, default=DEFAULT_DATA)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if not args.data.is_file():
        raise SystemExit(f'Dataset not found: {args.data}\n'
                         'Put mammographic_masses.data (the file the notebook uploads) in the data/ folder.')

    df = load_and_clean(args.data)
    x, y = df[FEATURES], df[TARGET]
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.20, random_state=42, stratify=y)
    print(f'Cleaned dataset: {len(df)} rows ({len(x_train)} train, {len(x_test)} test). Notebook: 595 (476 / 119).')

    args.output.mkdir(parents=True, exist_ok=True)
    report = {'dataset': args.data.name, 'rows': len(df), 'trainRows': len(x_train), 'testRows': len(x_test),
              'sklearnVersion': sklearn.__version__, 'models': {}}
    for key, spec in build_models().items():
        started = time.perf_counter()
        spec['model'].fit(x_train, y_train)
        seconds = time.perf_counter() - started
        metrics = score(spec['model'], x_test, y_test)
        # No timings in the bundle, so retraining the same data gives a byte-identical file.
        joblib.dump({
            'model': spec['model'],
            'featureNames': FEATURES,
            'sampleInput': SAMPLE,
            'classLabels': {'0': 'Benign', '1': 'Malignant'},
            'algorithm': spec['label'],
            'hyperparameters': spec['hyperparameters'],
            'testMetrics': metrics,
        }, args.output / f'mammographic-{key}.joblib')
        report['models'][key] = {'artifactUri': f'artifact:///mammographic-{key}.joblib', 'algorithm': spec['label'],
                                 'hyperparameters': spec['hyperparameters'], 'testMetrics': metrics,
                                 'trainingSeconds': round(seconds, 4)}
        gap = abs(metrics['accuracy'] - NOTEBOOK_ACCURACY[key])
        match = ('matches notebook' if gap < 0.01 else
                 f"notebook had {NOTEBOOK_ACCURACY[key]:.4f}: " +
                 ('small library-version difference' if gap < 0.03 else 'check that the data file is the notebook\'s'))
        print(f"{spec['label']:<18} accuracy {metrics['accuracy']:.4f}  precision {metrics['precision']:.4f}  "
              f"recall {metrics['recall']:.4f}  f1 {metrics['f1']:.4f}  roc_auc {metrics['roc_auc']:.4f}  [{match}]")
    # Version 3: tuned XGBoost. Not in the notebook, so there is nothing to match against.
    import xgboost
    started = time.perf_counter()
    tuned, params, cv_f2 = tune_xgboost(x_train, y_train)
    seconds = time.perf_counter() - started
    metrics = score(tuned, x_test, y_test)
    hyperparameters = {**params, 'random_state': 42, 'tunedBy': '5-fold CV grid search on the training set, F2 score',
                       'crossValidatedF2': round(cv_f2, 4)}
    label = f'XGBoost {xgboost.__version__}, tuned'
    joblib.dump({
        'model': tuned, 'featureNames': FEATURES, 'sampleInput': SAMPLE,
        'classLabels': {'0': 'Benign', '1': 'Malignant'}, 'algorithm': label,
        'hyperparameters': hyperparameters, 'testMetrics': metrics,
    }, args.output / 'mammographic-xgboost-tuned.joblib')
    report['models']['xgboost-tuned'] = {'artifactUri': 'artifact:///mammographic-xgboost-tuned.joblib', 'algorithm': label,
                                         'hyperparameters': hyperparameters, 'testMetrics': metrics,
                                         'trainingSeconds': round(seconds, 4)}
    print(f"{'XGBoost (tuned)':<18} accuracy {metrics['accuracy']:.4f}  precision {metrics['precision']:.4f}  "
          f"recall {metrics['recall']:.4f}  f1 {metrics['f1']:.4f}  roc_auc {metrics['roc_auc']:.4f}  "
          f"[best settings: {params}]")
    (args.output / 'team-model-metrics.json').write_text(json.dumps(report, indent=2))
    print(f'Saved models and team-model-metrics.json to {args.output}')


if __name__ == '__main__':
    main()
