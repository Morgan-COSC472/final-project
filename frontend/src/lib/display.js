// Turns raw API values (long hex IDs, metric keys, 0/1 predictions) into plain language.
// Display only: the raw values stay in the DOM wherever the Selenium tests read them.
import { MODEL_ID } from '../api/client.js'

export const shortId = (id) => (id ? String(id).slice(0, 7) : '—')

export const MODEL_NAME = MODEL_ID.startsWith('mammographic') ? 'Mammogram mass classifier' : MODEL_ID

export const METRIC_LABELS = {
  accuracy: 'Accuracy',
  recall: 'Recall (cancers caught)',
  precision: 'Precision',
  f1: 'F1 score',
  roc_auc: 'ROC-AUC',
  latency_ms: 'Response time',
}
export const metricLabel = (m) => METRIC_LABELS[m] ?? m

// Lower is better for latency; higher is better for accuracy.
export const HIGHER_IS_BETTER = { accuracy: true, recall: true, precision: true, f1: true, roc_auc: true, latency_ms: false }

// Scores between 0 and 1 that read best as percentages.
const SHARE_METRICS = ['accuracy', 'recall', 'precision', 'f1']

export function formatMetric(metric, value) {
  if (value == null || Number.isNaN(value)) return '—'
  if (SHARE_METRICS.includes(metric) && value <= 1) return `${(value * 100).toFixed(1)}%`
  if (metric === 'roc_auc') return value.toFixed(3)
  if (metric === 'latency_ms') return `${Math.round(value)} ms`
  return String(+value.toFixed(4))
}

// Feature meanings for the UCI mammographic mass dataset (the team's dataset).
// Categorical features become dropdowns in the prediction form.
export const FEATURE_INFO = {
  'BI-RADS': {
    help: "Radiologist's suspicion score, 1 (low) to 5 (high)",
    options: { 1: '1 – Negative', 2: '2 – Benign finding', 3: '3 – Probably benign', 4: '4 – Suspicious', 5: '5 – Highly suspicious' },
  },
  Age: { help: "Patient's age in years", min: 1, max: 120 },
  Shape: { help: 'Shape of the mass', options: { 1: 'Round', 2: 'Oval', 3: 'Lobular', 4: 'Irregular' } },
  Margin: {
    help: 'How the edge of the mass looks',
    options: { 1: 'Circumscribed (clear edge)', 2: 'Microlobulated', 3: 'Obscured', 4: 'Ill-defined', 5: 'Spiculated (spiky)' },
  },
  Density: { help: 'How dense the mass is', options: { 1: 'High', 2: 'Iso (same as tissue)', 3: 'Low', 4: 'Fat-containing' } },
}

// The dataset's target column (Severity): 0 = benign, 1 = malignant.
export const CLASS_LABELS = { 0: 'Benign', 1: 'Malignant' }

export const isMammographic = (featureNames = []) => featureNames.every((n) => n in FEATURE_INFO)

// Plain names for training settings, shown in the comparison table and the Train form.
export const SETTING_LABELS = {
  C: 'C',
  kernel: 'kernel',
  class_weight: 'class weight',
  n_estimators: 'trees',
  max_depth: 'depth',
  learning_rate: 'learning rate',
  scale_pos_weight: 'cancer weight',
}

// Settings worth showing, as one short line. Bookkeeping keys are left out.
export function describeSettings(hyperparameters) {
  if (!hyperparameters) return '—'
  const shown = Object.entries(hyperparameters).filter(([k]) => k in SETTING_LABELS)
  return shown.length ? shown.map(([k, v]) => `${SETTING_LABELS[k]} ${v}`).join(', ') : '—'
}
