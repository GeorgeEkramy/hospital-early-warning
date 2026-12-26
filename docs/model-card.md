# Model card

Two LightGBM models. Neither is a medical device, and neither has been used on patients.

## Sepsis warning

| | |
|---|---|
| Question | Will this patient be labelled septic within six hours? |
| Input | Vital signs and laboratory results by hour, age, sex, hours since arrival |
| Output | A probability for each hour; an alarm above a threshold, then silence for 8 hours |
| Data | 40,336 intensive-care patients, two US hospital systems (PhysioNet 2019) |
| Features | Last known value of each signal, 6-hour mean/min/max/spread of vital signs, change since the first value, four ratios. Nothing from a later hour |

### Measured

Five-fold cross-validation with each patient in one fold only. "False alarms a day" are alarms outside the
12 hours before to 3 hours after onset, per patient per 24 hours.

| | WardWatch | NEWS2 ≥ 5 |
|---|---|---|
| ROC AUC, per hour | **0.828** (95% CI 0.821-0.834) | 0.676 |
| Average precision (1.8% of hours positive) | 0.108 | 0.035 |
| Sepsis cases warned about in time | 79% | 82% |
| False alarms a day | **0.63** | 1.34 |
| Alarms that are right | 8.6% | 4.1% |
| Typical warning before onset | 7 h | 6 h |
| PhysioNet 2019 utility (1 is perfect) | **0.398** | 0.095 |

NEWS2 is computed without the consciousness score, which the data does not hold.

![Cases found against false alarms](figures/alarms.png)

### In a hospital it never saw

One hospital to learn from (with its threshold), the other to test on. This is the closest the data comes to
external validation.

| | AUC at home | AUC away | NEWS2 away | False alarms a day, home → away |
|---|---|---|---|---|
| A → B | 0.81 | 0.80 | 0.69 | 0.75 → 0.58 |
| B → A | 0.85 | 0.76 | 0.65 | 0.56 → 1.14 |

![External test](figures/external.png)

The ranking travels reasonably; **the alarm rate does not**. The same threshold rang twice as often in one
direction. Set the threshold from local data before use; the app's alarm-setting page exists for this.

### Hours since arrival

The most used input is how long the patient has been in the unit (a quarter of the model's gain). Leaving it
out lowers the AUC from 0.828 to 0.802 and average precision from 0.121 to 0.095 (same held-back patients). It is known at the
bedside, so it is kept, but part of it reflects who stays long in these two units, not physiology. A ward with
a different kind of patient should expect less.

### One split moves the score

Two different single splits of the patients gave an AUC of 0.800 and 0.842. Quote the five-fold figure
(0.828), and expect a few hundredths either way on any one group of patients.

### Tried and not kept

On one split of the patients (70% learn, 10% stop, 20% test), same inputs for all:

| | AUC | Average precision | Utility |
|---|---|---|---|
| LightGBM (what ships) | 0.842 | 0.111 | 0.402 |
| XGBoost | 0.840 | 0.108 | 0.410 |
| CatBoost | 0.825 | 0.110 | 0.397 |
| Average of three LightGBM seeds | 0.842 | 0.110 | 0.401 |
| Average of LightGBM, XGBoost and CatBoost | 0.840 | 0.112 | 0.407 |

The differences are within the noise between random seeds, so one LightGBM ships. Longer look-back windows,
12-hour differences and early-warning scores as inputs moved the AUC by at most 0.002.

Time since each laboratory test was last measured was tried and **left out**: it mostly records a hospital's
habits of ordering tests, and it cost nothing on the unseen hospital.

### Calibration, decisions, groups

![Calibration](figures/calibration.png)
![Decision curves](figures/decisions.png)
![Results by group](figures/groups.png)

The AUC is between 0.82 and 0.84 for women, men, every age band and both hospitals.

## Return within 30 days

| | |
|---|---|
| Question | Will this person be admitted again within 30 days? |
| Input | 17 things known on the day of discharge |
| Data | 99,343 stays of 69,990 adults with diabetes, 130 US hospitals, 1999-2008 |

### Measured

Five-fold cross-validation, all stays of a patient in one fold.

| | AUC | Average precision |
|---|---|---|
| WardWatch | **0.674** (95% CI 0.667-0.679) | 0.225 |
| Past stays alone | 0.607 | 0.176 |
| A score added by hand, after LACE | 0.564 | 0.136 |
| Guessing | 0.500 | 0.114 |

The tenth ranked highest came back 27% of the time (all stays: 11%) and held 24% of all returns.

![Past stays and tenths of the model](figures/returns.png)

This is a **weak** predictor, as published work on this data also finds: most reasons for coming back are not
in the record. It is fit for ordering a follow-up list, not for deciding about one person. It is weakest for
people of 65 and over (0.65).

## What drives each model

![Inputs by share of gain](figures/importance.png)

## NEWS2 in the app

The comparison above uses NEWS2 without consciousness and added oxygen, because the training data records
neither. In the app both count when somebody records them, so the score shown there can be higher than the one
the model was compared with. Neither changes the model's estimate.

## Intended use, and not

- **For**: showing how an early-warning system can be measured, explained and set to an alarm budget.
- **Not for** diagnosis, treatment, or any decision about a real patient.
- **Not for** children, general wards (sepsis was learnt in intensive care), people without diabetes
  (readmission), or anywhere without local validation.

## Before real use

1. Validate on local data, prospectively, and set the threshold there.
2. Check the groups that matter locally.
3. Watch the alarm rate and calibration over time; both drift.
4. Regulatory clearance as a medical device, and a data protection assessment.
5. A study of whether warnings change what happens to patients. A good AUC does not show that.
