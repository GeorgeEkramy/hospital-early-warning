"""Train and measure the readmission model: python -m wardwatch_ml.train_readmit --data <diabetic_data.csv>

Every patient's stays sit in one fold only, so no prediction was made with knowledge of that patient.
"""

import argparse
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml
from sklearn.model_selection import GroupKFold, GroupShuffleSplit

from . import files, measures, readmit

ROOT = Path(__file__).resolve().parents[2]


def fit(x, y, groups, settings: dict, seed: int) -> tuple[lgb.Booster, int]:
    """Rounds are chosen on patients held back from the training part, never on the part measured."""
    train, stop = next(GroupShuffleSplit(1, test_size=0.15, random_state=seed).split(x, y, groups))
    booster = lgb.train(
        settings["lightgbm"] | {"seed": seed},
        lgb.Dataset(x[train], y[train]),
        settings["max_rounds"],
        valid_sets=[lgb.Dataset(x[stop], y[stop])],
        callbacks=[lgb.early_stopping(settings["patience"], verbose=False)],
    )
    return booster, booster.best_iteration


def simple_score(rows: pd.DataFrame) -> np.ndarray:
    """What a ward can add up by hand, after the LACE index: stay, urgency, past emergencies, illnesses."""
    days = rows.days.to_numpy()
    stay = np.select([days >= 14, days >= 7, days >= 4], [7, 5, 4], days)
    urgent = 3 * (rows.admission == "emergency").to_numpy()
    return stay + urgent + np.minimum(rows.emergency, 4) + np.minimum(rows.diagnoses // 3, 5)


def main(data: Path, out: Path) -> None:
    config = yaml.safe_load((ROOT / "ml" / "config.yaml").read_text(encoding="utf-8"))
    settings, seed = config["readmission"], config["seed"]
    rows = readmit.from_dataset(pd.read_csv(data, low_memory=False))
    x, y, patient = readmit.table(rows), rows.returned.to_numpy(), rows.patient.to_numpy()

    oof, rounds = np.zeros(len(y)), []
    for train, test in GroupKFold(settings["folds"]).split(x, y, patient):
        booster, best = fit(x[train], y[train], patient[train], settings, seed)
        oof[test] = booster.predict(x[test], num_iteration=best)
        rounds.append(best)

    final, best = fit(x, y, patient, settings, seed)
    folder = out / "readmission"
    files.save_model(final, folder / "model.txt.gz", best)

    score = simple_score(rows)
    top = oof >= np.quantile(oof, 0.9)
    meta = {
        "stays": len(rows),
        "patients": int(rows.patient.nunique()),
        "columns": list(readmit.COLUMNS),
        "rounds": best,
        **measures.ranking(y, oof),
        "auc_interval": measures.interval(y, oof, patient, seed),
        "simple_score": measures.ranking(y, score),
        "past_stays_only": measures.ranking(y, rows.inpatient.to_numpy()),
        "top_tenth": {
            "returned": round(float(y[top].mean()), 4),
            "share_of_all": round(float(y[top].sum() / y.sum()), 4),
        },
        # where the form draws its bands: the middle and the top tenth of discharges
        "usual": round(float(y.mean()), 4),
        "high": round(float(np.quantile(oof, 0.9)), 4),
        "calibration": measures.calibration(y, oof),
        "decisions": measures.decision_curve(y, oof, (0.05, 0.08, 0.1, 0.12, 0.15, 0.2, 0.25, 0.3)),
        "groups": measures.groups(
            y,
            oof,
            {
                "women": (rows.male == 0).to_numpy(),
                "men": (rows.male == 1).to_numpy(),
                "age under 45": (rows.age < 45).to_numpy(),
                "age 45-64": rows.age.between(45, 64).to_numpy(),
                "age 65 and over": (rows.age >= 65).to_numpy(),
            }
            | {str(race): (rows.race == race).to_numpy() for race in sorted(rows.race.unique())},
        ),
    }
    files.seal(folder, meta, ["model.txt.gz"])
    print(
        {
            k: meta[k]
            for k in (
                "stays",
                "auc",
                "auc_interval",
                "average_precision",
                "simple_score",
                "past_stays_only",
                "top_tenth",
                "rounds",
            )
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--out", default=ROOT / "artifacts", type=Path)
    args = parser.parse_args()
    main(args.data, args.out)
