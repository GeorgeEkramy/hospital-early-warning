"""The measurements both models are reported with."""

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score


def ranking(y: np.ndarray, p: np.ndarray) -> dict:
    return {
        "auc": round(float(roc_auc_score(y, p)), 4),
        "average_precision": round(float(average_precision_score(y, p)), 4),
        "rate": round(float(np.mean(y)), 4),
    }


def interval(y: np.ndarray, p: np.ndarray, groups: np.ndarray, seed: int, draws: int = 200) -> list[float]:
    """95% bootstrap interval of the AUC, drawing whole patients: their rows are not independent."""
    random = np.random.default_rng(seed)
    order = np.argsort(groups, kind="stable")
    _, starts = np.unique(groups[order], return_index=True)
    rows = np.split(order, starts[1:])
    scores = []
    while len(scores) < draws:
        pick = np.concatenate([rows[i] for i in random.integers(0, len(rows), len(rows))])
        if 0 < y[pick].sum() < len(pick):
            scores.append(roc_auc_score(y[pick], p[pick]))
    return [round(float(v), 3) for v in np.quantile(scores, [0.025, 0.975])]


def calibration(y: np.ndarray, p: np.ndarray, bins: int = 10) -> list[dict]:
    groups = np.array_split(np.argsort(p), bins)
    return [
        {"said": round(float(p[g].mean()), 4), "happened": round(float(y[g].mean()), 4), "rows": len(g)}
        for g in groups
        if len(g)
    ]


def decision_curve(y: np.ndarray, p: np.ndarray, levels: tuple[float, ...]) -> list[dict]:
    """Net benefit of acting above each level of risk, against acting for everyone."""
    out = []
    for level in levels:
        weight, flagged = level / (1 - level), p >= level
        model = ((flagged & (y == 1)).sum() - weight * (flagged & (y == 0)).sum()) / len(y)
        everyone = np.mean(y) - weight * (1 - np.mean(y))
        out.append({"level": level, "model": round(float(model), 4), "everyone": round(float(everyone), 4)})
    return out


def groups(y: np.ndarray, p: np.ndarray, cuts: dict[str, np.ndarray]) -> list[dict]:
    """The same measures inside each group: a model that works only for some is not one that works."""
    out = []
    for name, mask in cuts.items():
        cases = int(y[mask].sum())
        if cases < 50 or cases == mask.sum():
            continue  # too few to say anything
        out.append(
            {
                "group": name,
                "rows": int(mask.sum()),
                "rate": round(float(y[mask].mean()), 4),
                "auc": round(float(roc_auc_score(y[mask], p[mask])), 3),
                "said": round(float(p[mask].mean()), 4),
            }
        )
    return out
