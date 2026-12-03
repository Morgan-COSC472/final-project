"""Train a new model version in the app from a few user-chosen settings.

Only numbers and fixed choices come from the browser. The server trains on the team's own dataset
with this trusted code, so no model file is ever uploaded (model files can run code when opened).

Uses the notebook's curated subset and fixed split. Imputation/scaling are fitted on training data
only, including inside cross-validation. The baseline script uses these same helpers.
"""
import math

import numpy as np
import pandas as pd

FEATURES = ['BI-RADS', 'Age', 'Shape', 'Margin', 'Density']
TARGET = 'Severity'  # 0 = benign, 1 = malignant
SAMPLE = [[4, 55, 3, 4, 2]]

# Each setting: (kind, allowed range or choices). Anything else is rejected with a 400.
SETTINGS = {
    'svm': {
        'C': ('number', 0.01, 100.0),
        'kernel': ('choice', ['rbf', 'linear']),
        'class_weight': ('choice', ['none', 'balanced']),
    },
    'xgboost': {
        'n_estimators': ('integer', 10, 1000),
        'max_depth': ('integer', 1, 10),
        'learning_rate': ('number', 0.01, 1.0),
        'scale_pos_weight': ('number', 0.5, 5.0),
    },
}
DEFAULTS = {
    'svm': {'C': 1.0, 'kernel': 'rbf', 'class_weight': 'none'},
    'xgboost': {'n_estimators': 100, 'max_depth': 3, 'learning_rate': 0.1, 'scale_pos_weight': 1.0},
}


def validate(algorithm, settings):
    """Return (algorithm, clean settings) or raise ValueError with a message for the user."""
    if not isinstance(algorithm, str) or algorithm not in SETTINGS:
        raise ValueError('algorithm must be "svm" or "xgboost"')
    if not isinstance(settings, dict):
        raise ValueError('hyperparameters must be an object')
    unknown = set(settings) - set(SETTINGS[algorithm])
    if unknown:
        raise ValueError(f'Unknown setting for {algorithm}: {", ".join(sorted(unknown))}')
    clean = dict(DEFAULTS[algorithm])
    for name, value in settings.items():
        kind, *rule = SETTINGS[algorithm][name]
        if kind == 'choice':
            if value not in rule[0]:
                raise ValueError(f'{name} must be one of: {", ".join(rule[0])}')
        else:
            try:
                valid = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)
            except OverflowError:
                valid = False
            if not valid:
                raise ValueError(f'{name} must be a number')
            if kind == 'integer':
                if value != int(value):
                    raise ValueError(f'{name} must be a whole number')
                value = int(value)
            else:
                value = float(value)
            low, high = rule
            if not low <= value <= high:
                raise ValueError(f'{name} must be between {low} and {high}')
        clean[name] = value
    return algorithm, clean


def load_and_clean(path):
    """Reproduce the notebook's curated subset; keep missing features for train-only imputation."""
    df = pd.read_csv(path, names=FEATURES + [TARGET], na_values='?').drop_duplicates().copy()
    df.loc[df['BI-RADS'] == 55, 'BI-RADS'] = np.nan
    conflict = df.groupby(FEATURES, dropna=False)[TARGET].transform('nunique') > 1
    return df[~conflict].copy()


def load_split(path):
    from sklearn.model_selection import train_test_split
    df = load_and_clean(path)
    return train_test_split(df[FEATURES], df[TARGET], test_size=0.20, random_state=42, stratify=df[TARGET])


def preprocessing():
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    return ColumnTransformer([
        ('age', SimpleImputer(strategy='median'), ['Age']),
        ('codes', SimpleImputer(strategy='most_frequent'), ['BI-RADS', 'Shape', 'Margin', 'Density']),
    ], verbose_feature_names_out=False).set_output(transform='pandas')


def build(algorithm, settings):
    if algorithm == 'svm':
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.svm import SVC
        weight = None if settings['class_weight'] == 'none' else settings['class_weight']
        model = Pipeline([('preprocess', preprocessing()), ('scaler', StandardScaler()),
                          ('classifier', SVC(kernel=settings['kernel'], C=settings['C'], class_weight=weight,
                                             probability=True, random_state=42))])
        return model, f"SVM ({settings['kernel']} kernel)"
    import xgboost
    from xgboost import XGBClassifier
    model = XGBClassifier(n_estimators=settings['n_estimators'], max_depth=settings['max_depth'],
                          learning_rate=settings['learning_rate'], scale_pos_weight=settings['scale_pos_weight'],
                          random_state=42, eval_metric='logloss', n_jobs=1)
    from sklearn.pipeline import Pipeline
    return Pipeline([('preprocess', preprocessing()), ('classifier', model)]), f'XGBoost {xgboost.__version__}'


def score(model, x_test, y_test):
    from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
    predictions = model.predict(x_test)
    probabilities = model.predict_proba(x_test)[:, 1]
    return {
        'accuracy': float(accuracy_score(y_test, predictions)),
        'precision': float(precision_score(y_test, predictions, zero_division=0)),
        'recall': float(recall_score(y_test, predictions)),
        'f1': float(f1_score(y_test, predictions, zero_division=0)),
        'roc_auc': float(roc_auc_score(y_test, probabilities)),
    }


def train(data_path, algorithm, settings):
    """Train and score one model. Returns the registry bundle (a dict joblib can save)."""
    x_train, x_test, y_train, y_test = load_split(data_path)
    model, label = build(algorithm, settings)
    model.fit(x_train, y_train)
    return {
        'model': model,
        'featureNames': FEATURES,
        'sampleInput': SAMPLE,
        'classLabels': {'0': 'Benign', '1': 'Malignant'},
        'algorithm': label + ', trained in app',
        'hyperparameters': settings,
        'testMetrics': score(model, x_test, y_test),
    }
