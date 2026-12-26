"""Fetch both training sets. No account is needed.

python -m wardwatch_ml.download --out data/raw
"""

import argparse
import hashlib
import http.client
import io
import re
import threading
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree  # nosec B405 - see _listing

import pandas as pd

SEPSIS_HOST = "physionet-open.s3.amazonaws.com"
SEPSIS_ROOT = "challenge-2019/1.0.0/"
PATIENT = re.compile(r"^training/training_set[AB]/(p\d{6})\.psv$")
S3 = "{http://s3.amazonaws.com/doc/2006-03-01/}"
READMISSION = (
    "https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip"
)
WANTED = ("diabetic_data.csv", "IDS_mapping.csv")
local = threading.local()


def _get(path: str) -> bytes:
    """One file of the sepsis set, over a connection each thread keeps open."""
    for attempt in range(5):
        try:
            if not getattr(local, "connection", None):
                local.connection = http.client.HTTPSConnection(SEPSIS_HOST, timeout=60)
            local.connection.request("GET", "/" + urllib.parse.quote(SEPSIS_ROOT + path))
            response = local.connection.getresponse()
            body = response.read()
            if response.status == 200:
                return body
            raise OSError(f"HTTP {response.status}")
        except (OSError, http.client.HTTPException):
            local.connection = None
            if attempt == 4:
                raise
    raise AssertionError  # not reached


def _listing() -> dict[str, tuple[int, str]]:
    """Every patient file as path -> (size, md5), a thousand to a page."""
    files, token = {}, None
    while True:
        query = {"list-type": "2", "prefix": SEPSIS_ROOT + "training/"}
        query |= {"continuation-token": token} if token else {}
        address = f"https://{SEPSIS_HOST}/?{urllib.parse.urlencode(query)}"
        # A fixed https address, answering with the bucket's own listing. expat refuses entity expansion.
        with urllib.request.urlopen(address, timeout=60) as response:  # nosec B310
            page = ElementTree.fromstring(response.read())  # nosec B314  # noqa: S314
        for item in page.iter(S3 + "Contents"):
            path = item.findtext(S3 + "Key").removeprefix(SEPSIS_ROOT)
            if PATIENT.match(path):
                files[path] = int(item.findtext(S3 + "Size")), item.findtext(S3 + "ETag").strip('"')
        token = page.findtext(S3 + "NextContinuationToken")
        if not token:
            return files


def sepsis(out: Path) -> None:
    """PhysioNet/CinC Challenge 2019: one file a patient, joined into one table."""
    files = _listing()

    def patient(path: str) -> pd.DataFrame:
        body = _get(path)
        size, md5 = files[path]
        # An ETag with a dash is not an MD5: then only the size can be checked.
        if len(body) != size or (
            "-" not in md5 and hashlib.md5(body, usedforsecurity=False).hexdigest() != md5
        ):
            raise ValueError(f"file differs from the listing: {path}")
        frame = pd.read_csv(io.BytesIO(body), sep="|", dtype="float32")
        frame.insert(0, "hospital", 0 if "setA" in path else 1)
        frame.insert(0, "patient", int(PATIENT.match(path).group(1)[1:]))
        return frame

    with ThreadPoolExecutor(32) as pool:
        frames = list(pool.map(patient, sorted(files)))
    out.mkdir(parents=True, exist_ok=True)
    pd.concat(frames, ignore_index=True).to_parquet(out / "sepsis.parquet", index=False)
    print(f"{len(frames)} patients written to {out / 'sepsis.parquet'}")


def readmission(out: Path) -> None:
    """UCI Diabetes 130-US Hospitals. Only the two files that are read are taken out of the archive."""
    with urllib.request.urlopen(READMISSION, timeout=300) as response:  # nosec B310 - a fixed https address
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    out.mkdir(parents=True, exist_ok=True)
    for name in WANTED:
        member = next(m for m in archive.namelist() if m.rsplit("/", 1)[-1] == name)
        (out / name).write_bytes(archive.read(member))  # our own name, never a path from the archive
    print(f"{', '.join(WANTED)} written to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    args = parser.parse_args()
    readmission(args.out / "readmission")
    sepsis(args.out / "sepsis2019")
