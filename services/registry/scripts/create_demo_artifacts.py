"""Create two deterministic, synthetic five-feature classifiers (not clinical models)."""
import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

FEATURES = ['BI-RADS', 'Age', 'Shape', 'Margin', 'Density']
SAMPLE = [[4, 55, 3, 4, 2]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / 'incoming')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    x = pd.DataFrame({
        'BI-RADS': rng.integers(1, 6, 100), 'Age': rng.integers(20, 90, 100),
        'Shape': rng.integers(1, 5, 100), 'Margin': rng.integers(1, 6, 100),
        'Density': rng.integers(1, 5, 100),
    })
    y = ((x['Shape'] + x['Margin'] + x['BI-RADS']) > 9).astype(int)
    for number, c in enumerate([0.5, 2.0], 1):
        model = make_pipeline(SimpleImputer(strategy='median'), StandardScaler(),
                              SVC(C=c, probability=True, random_state=42))
        model.fit(x, y)
        path = args.output / f'demo-v{number}.joblib'
        joblib.dump({'model': model, 'featureNames': FEATURES, 'sampleInput': SAMPLE}, path)
        print(f'{path}: artifact:///demo-v{number}.joblib')


if __name__ == '__main__':
    main()
