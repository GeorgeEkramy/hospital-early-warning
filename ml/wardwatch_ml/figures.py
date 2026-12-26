"""Draw the figures in docs/figures from the measured results in artifacts/ and, for two of them, the data.

python -m wardwatch_ml.figures --sepsis data/raw/sepsis2019/sepsis.parquet \\
    --readmission data/raw/readmission/diabetic_data.csv
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from . import files, readmit
from .catalog import SIGNALS, VITALS

ROOT = Path(__file__).resolve().parents[2]
# Blue and red pass the colour-blindness checks together; grey carries everything that is context.
BLUE, LIGHT, RED, GREY, INK, MUTED, GRID = (
    "#1f6fd0",
    "#8fbcf0",
    "#d93a3f",
    "#b9c0cc",
    "#161b26",
    "#545e70",
    "#e4e7ee",
)
DIVERGING = LinearSegmentedColormap.from_list("blue_grey_red", [BLUE, "#f1f1ef", RED])
NAMED = {
    "AfricanAmerican": "recorded as Black",
    "Asian": "recorded as Asian",
    "Caucasian": "recorded as White",
    "Hispanic": "recorded as Hispanic",
    "Other": "recorded as other",
    "not recorded": "not recorded",
}


READABLE = {
    "ICULOS": "hours since arrival",
    "Temp_max": "temperature, highest of 6 h",
    "Temp": "temperature",
    "FiO2": "inspired oxygen",
    "Lactate_change": "lactate, change",
    "WBC": "white blood cells",
    "shock_index": "heart rate / blood pressure",
    "BUN": "blood urea nitrogen",
    "Alkalinephos": "alkaline phosphatase",
    "inpatient": "hospital stays last year",
    "discharged_to": "where they go next",
    "earlier_stays": "earlier stays here",
    "labs": "laboratory tests done",
    "diagnosis": "main diagnosis",
    "days": "days in hospital",
    "medicines": "number of medicines",
    "diagnoses": "number of diagnoses",
    "emergency": "emergency visits last year",
    "admission": "how they came in",
}


def style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.bbox": "tight",
            "figure.facecolor": "white",
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "axes.edgecolor": GRID,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "legend.frameon": False,
            "lines.linewidth": 2,
        }
    )


def save(figure, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    figure.savefig(folder / f"{name}.png", metadata={"Software": None})
    plt.close(figure)


def alarms(meta: dict, folder: Path) -> None:
    """The trade a ward makes: cases found against how often it rings."""
    figure, axes = plt.subplots(figsize=(8, 4.6), layout="constrained")
    for key, colour, label in (("curve", BLUE, "WardWatch"), ("news2_curve", RED, "NEWS2 bedside score")):
        points = sorted(meta[key], key=lambda p: p["false_alarms_per_patient_day"])
        x = [p["false_alarms_per_patient_day"] for p in points]
        y = [p["sensitivity"] * 100 for p in points]
        axes.plot(x, y, color=colour, label=label, marker="o" if key == "news2_curve" else None)
        if key == "news2_curve":
            for p, px, py in zip(points, x, y, strict=True):
                axes.annotate(
                    f"≥{p['score']}",
                    (px, py),
                    textcoords="offset points",
                    xytext=(6, -10),
                    fontsize=8,
                    color=MUTED,
                )
    chosen = meta["at_threshold"]
    at = chosen["false_alarms_per_patient_day"], chosen["sensitivity"] * 100
    axes.plot(*at, "o", color=BLUE, markersize=10, markeredgecolor="white", markeredgewidth=2)
    axes.annotate(
        f"recommended setting\n{at[1]:.0f}% found, {at[0]:.2f} false alarms a day",
        at,
        textcoords="data",
        xytext=(0.07, 89),
        fontsize=9,
        arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.8},
    )
    axes.set_xlim(0, 2.4)
    axes.set_ylim(0, 100)
    axes.set_xlabel("false alarms per patient per day")
    axes.set_ylabel("sepsis cases warned about in time, %")
    axes.set_title("More cases found for every false alarm")
    axes.legend(loc="lower right")
    save(figure, folder, "alarms")


def external(meta: dict, folder: Path) -> None:
    """Each hospital taught a model that was then tried on the other."""
    figure, panels = plt.subplots(1, 2, figsize=(9, 3.6), layout="constrained")
    for axes, key, label, scale in (
        (panels[0], "auc", "ROC AUC (0.5 is guessing)", 1),
        (panels[1], "false_alarms_per_patient_day", "false alarms per patient per day", 1),
    ):
        for row, entry in enumerate(meta["external"]):
            for offset, part, colour, name in (
                (-0.26, "at_home", LIGHT, "at home"),
                (0.0, "elsewhere", BLUE, "in the other hospital"),
                (0.26, "news2_elsewhere", RED, "NEWS2 in the other hospital"),
            ):
                value = entry[part][key] * scale
                axes.barh(row + offset, value, 0.24, color=colour, label=name if row == 0 else None)
                axes.text(value, row + offset, f" {value:.2f}", va="center", fontsize=8)
        axes.set_yticks(
            range(len(meta["external"])),
            [f"learnt in {e['trained_on']}\ntried in {e['tested_on']}" for e in meta["external"]],
            fontsize=8,
        )
        axes.invert_yaxis()
        axes.set_xlabel(label)
    panels[0].set_xlim(0.5, 0.95)
    panels[1].set_xlim(0, 1.9)
    panels[0].set_title("Ranking holds up less well away from home")
    panels[1].set_title("The alarm rate moves")
    figure.legend(*panels[0].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    save(figure, folder, "external")


def _both(sepsis: dict, readmission: dict):
    return (("Sepsis, per hour", sepsis), ("Return within 30 days", readmission))


def calibration(sepsis: dict, readmission: dict, folder: Path) -> None:
    figure, panels = plt.subplots(1, 2, figsize=(9, 3.6), layout="constrained")
    for axes, (name, meta) in zip(panels, _both(sepsis, readmission), strict=True):
        points = meta["calibration"]
        said, happened = [p["said"] * 100 for p in points], [p["happened"] * 100 for p in points]
        top = max(*said, *happened) * 1.1
        axes.plot([0, top], [0, top], color=GREY, linestyle="--", linewidth=1, label="exactly right")
        axes.plot(said, happened, color=BLUE, marker="o", label="the model")
        axes.set_title(name)
        axes.set_xlabel("chance it gave, %")
        axes.set_ylabel("happened, %")
    panels[0].legend()
    save(figure, folder, "calibration")


def decisions(sepsis: dict, readmission: dict, folder: Path) -> None:
    """Net benefit: whether acting on the model beats acting for everyone, or for nobody."""
    figure, panels = plt.subplots(1, 2, figsize=(9, 3.6), layout="constrained")
    for axes, (name, meta) in zip(panels, _both(sepsis, readmission), strict=True):
        curve = meta["decisions"]
        level = [p["level"] * 100 for p in curve]
        model = [p["model"] for p in curve]
        axes.plot(level, model, color=BLUE, marker="o", markersize=4, label="act on those the model picks")
        axes.plot(level, [p["everyone"] for p in curve], color=RED, linestyle=":", label="act for everyone")
        axes.axhline(0, color=GREY, linewidth=1, label="act for nobody")
        top = max(model)
        axes.set_ylim(-0.25 * top, top * 1.3)
        axes.set_title(name)
        axes.set_xlabel("act when the chance is at least, %")
        axes.set_ylabel("net benefit")
    panels[0].legend(fontsize=8)
    save(figure, folder, "decisions")


def groups(sepsis: dict, readmission: dict, folder: Path) -> None:
    figure, panels = plt.subplots(1, 2, figsize=(10, 4.4), layout="constrained")
    for axes, (name, meta) in zip(panels, _both(sepsis, readmission), strict=True):
        entries = meta["groups"]
        for row, entry in enumerate(entries):
            axes.barh(row, entry["auc"], 0.6, color=BLUE)
            box = {
                "facecolor": "white",
                "edgecolor": "none",
                "pad": 0.5,
            }  # keeps the dashed line off the digits
            axes.text(
                entry["auc"] + 0.004, row, f"{entry['auc']:.2f}", va="center", fontsize=8, bbox=box, zorder=3
            )
        axes.axvline(meta["auc"], color=INK, linestyle="--", linewidth=1)
        axes.set_yticks(range(len(entries)), [NAMED.get(e["group"], e["group"]) for e in entries], fontsize=8)
        axes.invert_yaxis()
        axes.set_xlim(0.5, 0.92)
        axes.set_xlabel("ROC AUC (dashed line: everybody)")
        axes.set_title(name)
    save(figure, folder, "groups")


def importance(folder: Path) -> None:
    figure, panels = plt.subplots(1, 2, figsize=(10, 4.4), layout="constrained")
    for axes, name, title in zip(
        panels, ("sepsis", "readmission"), ("Sepsis", "Return within 30 days"), strict=True
    ):
        meta = files.opened(ROOT / "artifacts" / name)
        booster = files.load_model(ROOT / "artifacts" / name / "model.txt.gz")
        gain = booster.feature_importance("gain")
        share = gain / gain.sum() * 100
        order = np.argsort(share)[::-1][:12]
        axes.barh(range(len(order)), share[order], 0.6, color=BLUE)
        names = [meta["columns"][i] for i in order]
        axes.set_yticks(
            range(len(order)), [READABLE.get(n, n.replace("_", " ").lower()) for n in names], fontsize=8
        )
        axes.invert_yaxis()
        axes.set_xlabel("share of the model's gain, %")
        axes.set_title(title)
    save(figure, folder, "importance")


def before_onset(frame: pd.DataFrame, folder: Path) -> None:
    """What the vital signs of septic patients did in the two days before sepsis began."""
    first = frame[frame.SepsisLabel == 1].groupby("patient").ICULOS.min() + 6  # the label starts 6 h early
    septic = frame[frame.patient.isin(first.index)]
    septic = septic.assign(before=septic.ICULOS - septic.patient.map(first))
    septic = septic[septic.before.between(-48, 0)]
    others = frame[~frame.patient.isin(first.index)]
    keys = ("HR", "Resp", "Temp", "MAP")
    figure, panels = plt.subplots(1, 4, figsize=(11, 2.9), layout="constrained")
    for axes, key in zip(panels, keys, strict=True):
        by_hour = septic.groupby("before")[key]
        middle = by_hour.mean()
        axes.plot(middle.index, middle, color=RED, label="developed sepsis")
        axes.axhline(others[key].mean(), color=GREY, linestyle="--", label="did not")
        axes.set_title(SIGNALS[key].label, fontsize=10)
        axes.set_xlabel("hours before onset")
    panels[0].legend(fontsize=8)
    save(figure, folder, "before-onset")


def correlation(frame: pd.DataFrame, folder: Path) -> None:
    keys = [*VITALS, "Lactate", "WBC", "Creatinine", "BUN", "Platelets", "Glucose", "pH", "HCO3", "Hgb"]
    table = frame[["Age", *keys]].corr(method="spearman")
    labels = ["Age", *(SIGNALS[k].label for k in keys)]
    figure, axes = plt.subplots(figsize=(8.6, 7.6), layout="constrained")
    axes.imshow(table, cmap=DIVERGING, vmin=-1, vmax=1)
    axes.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    axes.set_yticks(range(len(labels)), labels)
    for (row, column), value in np.ndenumerate(table.to_numpy()):
        if abs(value) >= 0.15:
            colour = "white" if abs(value) > 0.6 else INK
            axes.text(column, row, f"{value:.1f}", ha="center", va="center", fontsize=7, color=colour)
    axes.set_title("How the measurements move together (rank correlation, hours in intensive care)")
    save(figure, folder, "correlation")


def returns(rows: pd.DataFrame, meta: dict, folder: Path) -> None:
    """Past stays say the most; the model says more than they do."""
    figure, panels = plt.subplots(1, 2, figsize=(10, 3.4), layout="constrained")
    past = np.minimum(rows.inpatient, 5)
    rate = rows.groupby(past).returned.mean() * 100
    panels[0].bar(rate.index, rate, 0.6, color=BLUE)
    for x, value in rate.items():
        panels[0].text(x, value, f"{value:.0f}%", ha="center", va="bottom", fontsize=8)
    panels[0].set_xticks(rate.index, ["0", "1", "2", "3", "4", "5 or more"][: len(rate)])
    panels[0].set_xlabel("hospital stays in the year before")
    panels[0].set_title("Came back within 30 days, %")
    bins = meta["calibration"]
    panels[1].bar(range(1, len(bins) + 1), [b["happened"] * 100 for b in bins], 0.6, color=BLUE)
    panels[1].axhline(meta["rate"] * 100, color=GREY, linestyle="--")
    panels[1].set_xticks(range(1, len(bins) + 1))
    panels[1].set_xlabel("tenth of discharges, from lowest to highest estimate")
    panels[1].set_title("The model sorts them better, %")
    save(figure, folder, "returns")


def main(folder: Path, sepsis_data: Path | None, readmission_data: Path | None) -> None:
    style()
    sepsis = files.opened(ROOT / "artifacts" / "sepsis")
    readmission = files.opened(ROOT / "artifacts" / "readmission")
    alarms(sepsis, folder)
    external(sepsis, folder)
    calibration(sepsis, readmission, folder)
    decisions(sepsis, readmission, folder)
    groups(sepsis, readmission, folder)
    importance(folder)
    if sepsis_data:
        frame = pd.read_parquet(sepsis_data)
        before_onset(frame, folder)
        correlation(frame.sample(200_000, random_state=7), folder)
    if readmission_data:
        rows = readmit.from_dataset(pd.read_csv(readmission_data, low_memory=False))
        returns(rows, readmission, folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sepsis", type=Path, help="the hourly data, for two figures drawn from it")
    parser.add_argument("--readmission", type=Path, help="the discharge data, for one figure")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "figures")
    a = parser.parse_args()
    main(a.out, a.sepsis, a.readmission)
