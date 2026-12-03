import pandas as pd
from registry_service.training import build, DEFAULTS, load_split


def test_imputer_uses_only_training_age_values():
    x = pd.DataFrame({'Age': [10, 20, 30, None], 'BI-RADS': [2, 3, 4, 3],
                      'Shape': [1, 2, 3, 2], 'Margin': [1, 2, 3, 2], 'Density': [2, 2, 3, 2]})
    model, _ = build('svm', DEFAULTS['svm'])
    model.fit(x, [0, 0, 1, 1])
    heldout = x.iloc[[0]].copy(); heldout['Age'] = None
    assert model.named_steps['preprocess'].transform(heldout)['Age'].iloc[0] == 20
    assert model.named_steps['preprocess'].named_transformers_['age'].statistics_[0] == 20


def test_real_split_keeps_missing_values_until_fit():
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    train, test, y_train, y_test = load_split(root/'data/mammographic_masses.data')
    assert len(train) == 476 and len(test) == 119
    assert train.isna().sum().sum() > 0
    assert set(train.index).isdisjoint(test.index)
