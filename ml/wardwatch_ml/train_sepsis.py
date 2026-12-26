"""Train and measure the sepsis warning: python -m wardwatch_ml.train_sepsis --data <sepsis.parquet>

Two questions are kept apart. Does it work in a hospital it never saw (train on one, test on the other)?
And how good is the served model, which learns from both, on patients it never saw (five patient folds)?
"""

import argparse
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml
from sklearn.model_selection import GroupKFold, GroupShuffleSplit

from . import alarms, files, measures
from .features import features
from .rules import news2

ROOT = Path(__file__).resolve().parents[2]
NEWS2_LEVELS = (3, 4, 5, 6, 7, 8, 9)


def fit(x, y, patient, rows: np.ndarray, settings: dict, seed: int) -> tuple[lgb.Booster, int, np.ndarray]:
    """Train on ``rows`` less some held-back patients, who decide when to stop. Returns them too."""
    split = GroupShuffleSplit(1, test_size=settings["validation_share"], random_state=seed)
    train, stop = next(split.split(rows, groups=patient[rows]))
    train, stop = rows[train], rows[stop]
    booster = lgb.train(
        settings["lightgbm"] | {"seed": seed},
        lgb.Dataset(x[train], y[train]),
        settings["max_rounds"],
        valid_sets=[lgb.Dataset(x[stop], y[stop])],
        callbacks=[lgb.early_stopping(settings["patience"], verbose=False)],
    )
    return booster, booster.best_iteration, stop


class Ward:
    """The rows of some patients, with what is needed to count alarms on them."""

    def __init__(self, patient: np.ndarray, hour: np.ndarray, label: np.ndarray, rows: np.ndarray):
        self.patient, self.hour, self.label = patient[rows], hour[rows], label[rows]

    def at(self, risk: np.ndarray, threshold: float) -> dict:
        found = alarms.measure(self.patient, self.hour, self.label, risk, threshold)
        score = alarms.utility(self.patient, self.hour, self.label, risk >= threshold)
        return {k: round(v, 4) for k, v in found.items()} | {"utility": round(score, 4)}

    def curve(self, risk: np.ndarray, points: int = 30) -> list[dict]:
        """From rare alarms to frequent ones."""
        return [self.at(risk, t) for t in np.quantile(risk, 1 - np.geomspace(0.003, 0.35, points))]

    def best(self, risk: np.ndarray) -> float:
        """The threshold with the best challenge score."""
        options = np.quantile(risk, np.linspace(0.80, 0.995, 40))
        return float(
            max(options, key=lambda t: alarms.utility(self.patient, self.hour, self.label, risk >= t))
        )


def main(data: Path, out: Path) -> None:
    config = yaml.safe_load((ROOT / "ml" / "config.yaml").read_text(encoding="utf-8"))
    settings, seed = config["sepsis"], config["seed"]
    frame = pd.read_parquet(data).sort_values(["patient", "ICULOS"]).reset_index(drop=True)
    table = features(frame)
    columns = list(table)
    x = table.to_numpy()
    patient, hour = frame.patient.to_numpy(), frame.ICULOS.to_numpy()
    y, hospital = frame.SepsisLabel.to_numpy().astype(int), frame.hospital.to_numpy()
    bedside = news2(table).to_numpy()
    everyone = np.arange(len(y))

    external = []
    for home, away in ((0, 1), (1, 0)):
        booster, rounds, stop = fit(x, y, patient, everyone[hospital == home], settings, seed)
        here, there = Ward(patient, hour, y, stop), Ward(patient, hour, y, everyone[hospital == away])
        threshold = here.best(booster.predict(x[stop], num_iteration=rounds))
        risk_here = booster.predict(x[stop], num_iteration=rounds)
        risk_there = booster.predict(x[hospital == away], num_iteration=rounds)
        external.append(
            {
                "trained_on": "AB"[home],
                "tested_on": "AB"[away],
                "at_home": measures.ranking(y[stop], risk_here) | here.at(risk_here, threshold),
                "elsewhere": measures.ranking(y[hospital == away], risk_there)
                | there.at(risk_there, threshold),
                "news2_elsewhere": measures.ranking(y[hospital == away], bedside[hospital == away])
                | there.at(bedside[hospital == away], settings["news2_alarm"]),
            }
        )
        print(external[-1], flush=True)

    oof, rounds = np.zeros(len(y)), []
    for fold, (train, test) in enumerate(GroupKFold(5).split(x, y, patient)):
        booster, best, _ = fit(x, y, patient, train, settings, seed + fold)
        oof[test] = booster.predict(x[test], num_iteration=best)
        rounds.append(best)
        print("fold", fold, best, flush=True)
    whole = Ward(patient, hour, y, everyone)
    threshold = whole.best(oof)

    final, best, _ = fit(x, y, patient, everyone, settings, seed)
    folder = out / "sepsis"
    files.save_model(final, folder / "model.txt.gz", best)

    # What the time-in-unit input is worth: it is known at the bedside, but reflects who stays long.
    without = [i for i, name in enumerate(columns) if name != "ICULOS"]
    booster, best_without, stop = fit(x[:, without], y, patient, everyone, settings, seed)
    with_it = final.predict(x[stop], num_iteration=best)
    ablation = {
        "all_inputs": measures.ranking(y[stop], with_it),
        "without_hours_in_unit": measures.ranking(
            y[stop], booster.predict(x[stop][:, without], num_iteration=best_without)
        ),
    }

    adults = {
        "women": frame.Gender == 0,
        "men": frame.Gender == 1,
        "age under 45": frame.Age < 45,
        "age 45-64": (frame.Age >= 45) & (frame.Age < 65),
        "age 65 and over": frame.Age >= 65,
        "hospital A": frame.hospital == 0,
        "hospital B": frame.hospital == 1,
    }
    meta = {
        "patients": int(frame.patient.nunique()),
        "hours": len(y),
        "septic_patients": int(frame.groupby("patient").SepsisLabel.max().sum()),
        "columns": columns,
        "rounds": best,
        "threshold": round(threshold, 5),
        **measures.ranking(y, oof),
        "auc_interval": measures.interval(y, oof, patient, seed, draws=100),
        "at_threshold": whole.at(oof, threshold),
        "news2": measures.ranking(y, bedside) | whole.at(bedside, settings["news2_alarm"]),
        "curve": whole.curve(oof),
        "news2_curve": [whole.at(bedside, level) | {"score": level} for level in NEWS2_LEVELS],
        "external": external,
        "ablation": ablation,
        "calibration": measures.calibration(y, oof),
        "decisions": measures.decision_curve(y, oof, (0.01, 0.02, 0.03, 0.05, 0.08, 0.1, 0.15, 0.2)),
        "groups": measures.groups(y, oof, {name: mask.to_numpy() for name, mask in adults.items()}),
    }
    files.seal(folder, meta, ["model.txt.gz"])
    print(
        {
            k: meta[k]
            for k in (
                "auc",
                "auc_interval",
                "average_precision",
                "threshold",
                "at_threshold",
                "news2",
                "ablation",
            )
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--out", default=ROOT / "artifacts", type=Path)
    args = parser.parse_args()
    main(args.data, args.out)
