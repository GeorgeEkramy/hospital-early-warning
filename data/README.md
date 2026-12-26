# Data

The data is not committed. One command fetches both sets (no account needed; about 20 minutes, mostly the
40,336 small patient files):

```bash
python -m wardwatch_ml.download --out data/raw
```

## Sepsis: PhysioNet / Computing in Cardiology Challenge 2019

[physionet.org/content/challenge-2019](https://physionet.org/content/challenge-2019/1.0.0/): hourly vital signs
and laboratory results of intensive-care patients from two US hospital systems (A and B). Fetched from
PhysioNet's public bucket; each file is checked against the size and MD5 the bucket lists.

| | |
|---|---|
| Patients | 40,336 (A: 20,336, B: 20,000) |
| Hours | 1,552,210 |
| Patients who developed sepsis | 2,932 (7.3%) |
| Columns | 8 vital signs, 26 laboratory values, 6 descriptions, the label |
| Label | 1 from six hours **before** Sepsis-3 onset onwards |

Please cite: Reyna MA, et al. *Early Prediction of Sepsis From Clinical Data: The PhysioNet/Computing in
Cardiology Challenge 2019.* Critical Care Medicine 2020.

## Return within 30 days: Diabetes 130-US Hospitals, 1999-2008

[UCI Machine Learning Repository, dataset 296](https://archive.ics.uci.edu/dataset/296) (CC BY 4.0):
101,766 stays of 71,518 adults with diabetes in 130 US hospitals.

| File | SHA-256 |
|---|---|
| `diabetic_data.csv` | `0689e7ec031237dc63031b938805c48377748761a3b26acab621567afa24df97` |
| `IDS_mapping.csv` | `f1bb82b471cb34649352597572c9b1fb00bd27f77b9f5a22a03dc3eb1039749e` |

Stays ending in death or hospice are left out (those patients cannot come back), leaving 99,343 stays of
69,990 patients. 11.4% came back within 30 days.

## Why not larger sets

MIMIC-IV and eICU are bigger and richer, but each person must complete PhysioNet's credentialing and sign a
data use agreement. A project that anybody can reproduce cannot depend on that.

Both sets are shown in [notebooks/01_data.ipynb](../notebooks/01_data.ipynb).
