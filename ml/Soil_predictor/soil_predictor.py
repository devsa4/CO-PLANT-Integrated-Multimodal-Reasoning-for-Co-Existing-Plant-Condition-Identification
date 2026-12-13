from pathlib import Path
from math import comb
import numpy as np

with np.load(Path(__file__).with_name('soil_weights.npz'), allow_pickle=False) as data:
    features = data['features'].tolist()
    background = data['background']
    prior = data['prior']
    depth = int(data['depth'].item())
    offsets = data['offsets']
    columns = np.maximum(data['feature'], 0)
    thresholds = data['threshold']
    values = data['values']
    nodes = np.arange(len(values))
    roots = np.repeat(offsets[:-1], np.diff(offsets))
    left = np.where(data['children_left'] < 0, nodes, roots + data['children_left'])
    right = np.where(data['children_right'] < 0, nodes, roots + data['children_right'])


def predict_proba(frame):
    x = np.asarray(frame, dtype=np.float32)
    if not np.isfinite(x).all():
        raise ValueError('Measurements outside the supported numeric range')
    scores = np.tile(prior, (len(x), 1))
    rows = np.arange(len(x))
    for i, root in enumerate(offsets[:-1]):
        node = np.full(len(x), root)
        for _ in range(depth):
            go_left = x[rows, columns[node]] <= thresholds[node]
            node = np.where(go_left, left[node], right[node])
        scores[:, i % len(prior)] += values[node]
    exp = np.exp(scores - scores.max(axis=1, keepdims=True))
    return exp / exp.sum(axis=1, keepdims=True)


def explain(row, class_index):
    n = len(features)
    bits = 1 << np.arange(n)
    masks = (np.arange(1 << n)[:, None] & bits) != 0
    values = []
    for start in range(0, len(masks), 256):
        block = masks[start:start + 256]
        mixed = np.where(block[:, None, :], row, background)
        frame = mixed.reshape(-1, n)
        scores = predict_proba(frame)[:, class_index]
        values.extend(scores.reshape(len(block), -1).mean(axis=1))
    values = np.array(values)
    weights = np.array([1 / (n * comb(n - 1, k)) for k in range(n)])
    contributions = {}
    for j, feature in enumerate(features):
        subset = np.flatnonzero(~masks[:, j])
        size = masks[subset].sum(axis=1)
        delta = values[subset + bits[j]] - values[subset]
        contributions[feature] = float(100 * (weights[size] @ delta))
    assert np.isclose(values[0] + sum(contributions.values()) / 100, values[-1])
    return float(values[0] * 100), dict(sorted(contributions.items(), key=lambda item: -abs(item[1])))

LABELS = {0: 'Less Fertile', 1: 'Fertile', 2: 'Highly Fertile'}
BANDS = {'N': (240, 480), 'P': (11, 22), 'K': (110, 280)}


def soil_report(profile, *, npk_confirmed=True, include_shap=True):
    """Set npk_confirmed=True only for compatible available elemental N/P/K in kg/ha."""
    if not isinstance(npk_confirmed, bool) or not isinstance(include_shap, bool):
        raise TypeError('Options must be booleans')
    if not isinstance(profile, dict) or set(profile) != set(features):
        raise ValueError('Expected exactly these keys: ' + ', '.join(features))
    if any(isinstance(x, (bool, np.bool_)) or not isinstance(x, (int, float, np.integer, np.floating))
           for x in profile.values()):
        raise ValueError('All measurements must be numeric')
    row = np.array([[profile[k] for k in features]], dtype=float)
    if not np.isfinite(row).all() or (row < 0).any().any() or profile['pH'] > 14:
        raise ValueError('Check nonfinite or negative measurements and pH')
    probs = predict_proba(row)[0]
    idx = int(probs.argmax())
    nutrients = {}
    for key, (low, high) in BANDS.items():
        value = float(profile[key])
        status = 'Unassessed'
        if npk_confirmed:
            status = 'Low' if value < low else 'High' if value > high else 'Adequate'
        nutrients[key] = dict(value=value, status=status)
            limits = {
        'S': 10,
        'Zn': 0.6,
        'Fe': 4.5,
        'Cu': 0.2,
        'Mn': 2.0,
        'B': 0.5
    }

    for key, limit in limits.items():
        value = float(profile[key])
        status = (
            'Deficient' if value < limit
            else 'Sufficient' if value > limit
            else 'At threshold'
        )
        nutrients[key] = dict(value=value, status=status)

    ph = float(profile['pH'])
    nutrients['pH'] = dict(
        value=ph,
        status='Acidic' if ph < 7
        else 'Alkaline' if ph > 7
        else 'Neutral'
    )

    ec = float(profile['EC'])
    nutrients['EC'] = dict(
        value=ec,
        status='Non-saline' if ec <= 0.4
        else 'Very slightly saline' if ec <= 0.8
        else 'Moderately saline' if ec <= 1.6
        else 'Strongly saline'
    )

    oc = float(profile['OC'])
    nutrients['OC'] = dict(
        value=oc,
        status='Low' if oc < 0.5
        else 'High' if oc > 0.75
        else 'Medium'
    )
    result = dict(fertility=LABELS[idx],
                  model_score=round(float(probs[idx])*100, 2), nutrients=nutrients)
    if include_shap:
        _, contributions = explain(row, idx)
        result['shap'] = {k: round(v, 2) for k, v in list(contributions.items())[:3]}
    return result
