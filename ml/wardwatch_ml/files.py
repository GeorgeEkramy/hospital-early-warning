"""Model files are trusted only if they are exactly the ones training wrote."""

import gzip
import hashlib
import json
from pathlib import Path

import lightgbm as lgb


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_model(booster: lgb.Booster, path: Path, rounds: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = booster.model_to_string(num_iteration=rounds)
    path.write_bytes(gzip.compress(text.encode(), mtime=0))


def load_model(path: Path) -> lgb.Booster:
    return lgb.Booster(model_str=gzip.decompress(path.read_bytes()).decode())


def seal(folder: Path, meta: dict, names: list[str]) -> None:
    """Write meta.json, recording the checksum of every file serving will load."""
    meta = meta | {"sha256": {name: sha256(folder / name) for name in names}}
    (folder / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8", newline="\n")


def opened(folder: Path) -> dict:
    """meta.json, after checking that every file it names is unchanged."""
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    for name, expected in meta["sha256"].items():
        if sha256(folder / name) != expected:
            raise RuntimeError(f"The model file {name} is not the one that was trained. Restore it.")
    return meta
