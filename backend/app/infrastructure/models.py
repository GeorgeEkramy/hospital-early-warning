"""The trained models, loaded once at start-up. A server without one says so on the routes that need it."""

from pathlib import Path

from wardwatch_ml.predict import Readmission, Sepsis

LOADERS = {"sepsis": Sepsis, "readmission": Readmission}


def load_all(folder: Path) -> dict[str, object]:
    return {name: load(folder / name) for name, load in LOADERS.items() if (folder / name).is_dir()}
