# WardWatch

**Early warning for hospital wards: sepsis six hours ahead from vital signs, and who is likely to come back
within 30 days. The ward chooses how often the alarm may ring.**

[![CI](https://github.com/GeorgeEkramy/hospital-early-warning/actions/workflows/ci.yml/badge.svg)](https://github.com/GeorgeEkramy/hospital-early-warning/actions/workflows/ci.yml)
[![Security](https://github.com/GeorgeEkramy/hospital-early-warning/actions/workflows/security.yml/badge.svg)](https://github.com/GeorgeEkramy/hospital-early-warning/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Try it: <https://wardwatch-early-warning.vercel.app>**: watching a patient needs no account, and
[*Try the demo*](https://wardwatch-early-warning.vercel.app/login) opens a made-up ward that nobody can change.

> **Not a medical device.** A research demonstration on public data. It must not guide the care of a real
> patient.

![A walkthrough of WardWatch: a made-up patient's sepsis risk hour by hour, what moved the estimate, a handover note written in the browser, a ward sorted by risk, a 30-day readmission estimate, the alarm-rate slider, the measured figures, and the app in Arabic in the dark theme](docs/demo.webp)

[The same in full quality (MP4, about a minute and a half)](docs/demo.mp4). Recorded from the live site by
[`deploy/record_demo.py`](deploy/record_demo.py), using only made-up patients; record it again when the app changes.

![A patient's sepsis risk hour by hour, with the alarm and what moved the estimate](docs/screenshots/watch.png)

| The ward, highest risk first | Choosing the alarm rate | In Arabic, right to left | On a phone |
|---|---|---|---|
| <img src="docs/screenshots/ward.png" alt="Patients sorted by risk, one ringing and one answered, with the ward's own alarm record"> | <img src="docs/screenshots/alarms.png" alt="A slider trading cases found against false alarms"> | <img src="docs/screenshots/watch-arabic.png" alt="The same patient in Arabic"> | <img src="docs/screenshots/phone.png" alt="The result on a small screen" width="200"> |

| Answering an alarm | Handover note | Follow-up plan |
|---|---|---|
| <img src="docs/screenshots/answered.png" alt="A patient treated as sepsis, with the first hour's steps and countdown"> | <img src="docs/screenshots/handover.png" alt="A handover note in Situation, Background, Assessment, Recommendation form"> | <img src="docs/screenshots/followup.png" alt="Dated follow-up steps for a patient likely to come back"> |

## Contents

- [The problem](#the-problem)
- [Who it is for](#who-it-is-for)
- [What it does](#what-it-does)
- [How good is it](#how-good-is-it)
- [Return within 30 days](#return-within-30-days)
- [The data](#the-data)
- [Run it](#run-it)
- [API](#api)
- [Security and privacy](#security-and-privacy)
- [Scale and cloud](#scale-and-cloud)
- [Languages and accessibility](#languages-and-accessibility)
- [Tests](#tests)
- [Limits](#limits)

## The problem

Sepsis kills quickly and is easy to miss early: each sign on its own looks like something ordinary. Wards use
point scores such as NEWS2, which fire so often that staff stop listening. An alarm is only useful if it is
**early, usually right, and rare enough to answer**.

## Who it is for

| Person | What they get |
|---|---|
| Nurse or junior doctor | Which patient to look at first, what changed, and a handover note ready to copy |
| Ward lead | A setting that says how many false alarms a day to accept, and what that costs in missed cases |
| Discharge planner | Who to phone or visit first after they go home |
| Hospital software | The same estimate over a FHIR R4 endpoint |

## What it does

```mermaid
flowchart LR
    obs["Vital signs and labs<br/>typed, CSV or FHIR"] --> check{"3 or more kinds<br/>of vital sign?"}
    check -->|no| abstain["Says it cannot tell"]
    check -->|yes| model["Sepsis model<br/>past hours only"]
    model --> alarm["Alarm above the ward's setting,<br/>then quiet for 8 hours"]
    model --> why["What moved the estimate"]
    obs --> news["NEWS2 and the response it asks for"]
    alarm --> answer["Answered by a person,<br/>first-hour checklist"]
    answer --> note["SBAR handover note"]
    answer --> record["Ward's own alarm record"]
    leave["Discharge form"] --> back["Chance of return<br/>within 30 days"]
    back --> plan["Follow-up plan with dates"]
```

- **Watch a patient** without an account: type hour by hour, upload a CSV, or load a made-up patient.
- **Keep a ward**: patients sorted by risk, add each new hour, export a spreadsheet.
- **Set the alarm**: move one slider and see cases found, false alarms a day and how many alarms are right.
- **It abstains** when too little was measured, instead of guessing.
- **Explains** each estimate by the inputs that moved it.
- **Scores NEWS2** beside the model, counting new confusion and added oxygen when they are recorded, and says
  what response the Royal College of Physicians chart asks for.
- **Answers an alarm**: who decided what, and when. For suspected sepsis, the five steps of the
  Surviving Sepsis Campaign hour-1 bundle are ticked off
  against a countdown.
- **Writes the handover** (SBAR) from what is recorded, in the reader's language. It is built in the browser,
  to copy or print.
- **Watches its own alarm**: alarms per patient-day on this ward beside the rate seen in testing, and what was
  decided about them. A setting that suits one hospital can ring too often in another.
- **Plans discharge**: the chance of coming back within 30 days, with its reasons, and for raised risk a dated
  follow-up list to print.

## How good is it

Measured on patients the model never saw, with the same alarm rule that runs in the app.

| | WardWatch | NEWS2 of 5 or more |
|---|---|---|
| Ranking (ROC AUC, 0.5 is guessing) | **0.83** | 0.68 |
| Sepsis cases warned about in time | 79% | 82% |
| **False alarms per patient per day** | **0.63** | 1.34 |
| Alarms that are right | 8.6% | 4.1% |
| Typical warning before onset | 7 hours | 6 hours |

About the same number of cases, with **less than half the false alarms**.

![Cases found against false alarms a day, for the model and for NEWS2](docs/figures/alarms.png)

**Tried in a hospital it never saw** (learnt in one, tested in the other):

![Ranking and alarm rate at home and away](docs/figures/external.png)

The ranking holds reasonably (0.76 to 0.80, NEWS2 0.65 to 0.69). The **alarm rate does not**: the same
threshold rang twice as often in one direction. That is why the threshold is the ward's to set.

<details>
<summary>Are the chances true? Is acting on them better than checking everyone? Does it work for every group?</summary>

![Calibration](docs/figures/calibration.png)
![Decision curves](docs/figures/decisions.png)
![Results by group](docs/figures/groups.png)

</details>

Read these plainly:

- **Most alarms are false** (about 11 in 12). Sepsis is rare in any single hour; a warning means "look", not
  "treat".
- A quarter of the model's signal is **how long the patient has been in the unit**. Without it the AUC is
  0.80 instead of 0.83.
- It was learnt in **intensive care**. A general ward measures less often and has other patients.

Full detail, including what was tried and dropped: [model card](docs/model-card.md) · [notebooks](notebooks/).

## Return within 30 days

| | ROC AUC |
|---|---|
| WardWatch | **0.67** |
| Number of past stays alone | 0.61 |
| A score added up by hand (after LACE) | 0.56 |

The tenth ranked highest came back 27% of the time, against 11% overall.

![Return rate by past stays, and by tenth of the model](docs/figures/returns.png)

This is a **weak** predictor, as other work on this data also finds. It is good for ordering a follow-up list,
not for deciding about one person.

![Discharge form with its estimate](docs/screenshots/discharge.png)

## The data

| Model | Source | Size |
|---|---|---|
| Sepsis | [PhysioNet/CinC Challenge 2019](https://physionet.org/content/challenge-2019/1.0.0/), two US hospital systems | 40,336 patients, 1.55 million hours |
| Return | [UCI Diabetes 130-US Hospitals](https://archive.ics.uci.edu/dataset/296), 1999-2008 | 99,343 stays, 69,990 patients |

What the data shows before any model: vital signs of patients who went on to develop sepsis drift away from
everyone else's long before onset.

![Vital signs in the 48 hours before onset](docs/figures/before-onset.png)

| How the measurements move together | What each model leans on |
|---|---|
| ![Correlation heatmap](docs/figures/correlation.png) | ![Inputs by share of gain](docs/figures/importance.png) |

No input ever comes from a later hour, and all of a patient's hours sit on one side of every split. Tests
check both. See [data/README.md](data/README.md).

## Run it

With Docker (three API replicas behind nginx, PostgreSQL, Redis):

```bash
cp .env.example .env   # fill in the three secrets: openssl rand -hex 32
docker compose up --build
# http://localhost:8080
```

For development:

```bash
pip install -e ".[train,dev]"
uvicorn --factory app.main:create_app --reload   # API on :8000
cd frontend && npm ci && npm run dev             # web app on :5173
```

Reproduce the models:

```bash
python -m wardwatch_ml.download --out data/raw
python -m wardwatch_ml.train_sepsis --data data/raw/sepsis2019/sepsis.parquet
python -m wardwatch_ml.train_readmit --data data/raw/readmission/diabetic_data.csv
python -m wardwatch_ml.figures --sepsis data/raw/sepsis2019/sepsis.parquet \
    --readmission data/raw/readmission/diabetic_data.csv
```

## API

| Method and path | Sign-in | What |
|---|---|---|
| `POST /api/v1/watch` | none | Risk, NEWS2 and alarms for each hour. Nothing is stored |
| `POST /api/v1/readmission` | none | Chance of return within 30 days |
| `GET /api/v1/reference` | none | Signals, units, limits |
| `GET /api/v1/model` | none | Measured results of both models |
| `POST /api/v1/fhir/assess` | session or API key | FHIR R4 Bundle in, RiskAssessment and Flag out |
| `/api/v1/patients` | session | Save, add an hour, list, export (CSV), remove |
| `POST /api/v1/patients/{id}/responses` | session | Record what was decided about an alarm |
| `PATCH /api/v1/patients/{id}/steps/{name}` | session | Tick or untick a step of the first hour |
| `GET /api/v1/patients/record` | session | How often the alarm rings on this ward |

```bash
curl -s http://localhost:8080/api/v1/watch -H 'Content-Type: application/json' -d '{
  "age": 68, "sex": "male",
  "hours": [{"hour": 1, "values": {"HR": 88, "Temp": 37.2, "SBP": 124, "Resp": 18}},
            {"hour": 6, "values": {"HR": 118, "Temp": 38.9, "SBP": 92, "Resp": 26, "Lactate": 3.1}}]}'
```

The FHIR endpoint shows the shape of a hospital integration: LOINC-coded Observations in, standard resources
out. It is a mock, not certified.

## Security and privacy

- Estimating **stores nothing**, and request bodies never reach the logs.
- Saved observations and the answers to alarms are **encrypted at rest**; each account sees only its own, administrators included.
- Patients are kept under a bed or nickname, never a name.
- The optional **public demo** shows made-up patients and can save or remove nothing.
- Argon2id passwords, rotating refresh tokens in `HttpOnly` cookies, optional two-step sign-in (TOTP),
  recovery codes, API keys that can only score, audit log.
- Rate limits per address and per user, counted across instances (in Redis, or in the database where there is
  none); 1 MB body cap; strict Content-Security-Policy.
- CI runs CodeQL, Bandit, `pip-audit`, `npm audit`, gitleaks, Trivy, Checkov and an OWASP ZAP scan.

[Threat model](docs/security/threat-model.md) · [Review checklist](docs/security/code-review-checklist.md) ·
[Report a vulnerability](SECURITY.md)

## Scale and cloud

```mermaid
flowchart LR
    staff([Ward staff]) --> web[React web app]
    hospital([Hospital system]) -->|FHIR R4| api
    web --> api[FastAPI]
    subgraph server[API replica, stateless]
        api --> sepsis[sepsis model]
        api --> readmit[readmission model]
    end
    api -->|watched patients, encrypted| db[(PostgreSQL)]
    api -->|rate-limit counters| redis[(Redis)]
    train[training job] -->|sealed model files| server
```

The API holds no state, so it scales by adding replicas; CI kills one during a run and checks that the site
stays up. A [load test](loadtest/) runs with the [load-test workflow](.github/workflows/load-test.yml).

Terraform for [AWS](infra/aws) (ECS Fargate, ALB, WAF, RDS, ElastiCache), [Azure](infra/azure) (Container
Apps, Front Door, PostgreSQL) and [GCP](infra/gcp) (Cloud Run, Cloud Armor, Cloud SQL), each checked by
`terraform test` against mocked providers. See [infra/README.md](infra/README.md).

## Languages and accessibility

English, العربية, Deutsch, Español, Français, हिन्दी, Italiano, Português, Русский, 中文, with right-to-left
layout for Arabic. Audited against the WCAG 2.2 A, AA and AAA rules that a machine can check, down to a 320 px
screen, in light and dark themes. That does not replace testing with a screen reader by a person.

There is no country setting: nothing in these estimates is calculated differently from one country to another.
What does differ between hospitals is the alarm rate, which the ward sets itself.

## Tests

```bash
ruff check . && ruff format --check .
PYTHONPATH=backend:ml pytest
cd frontend && npx tsc --noEmit && npx eslint . && npx vitest run
python deploy/smoke_test.py http://localhost:8080      # a running site, over HTTP
python deploy/a11y_audit.py http://localhost:8080 frontend/node_modules/axe-core/axe.min.js
python deploy/record_demo.py                              # record the README's video from the live site
```

## Limits

- Learnt from US patients. **Not validated** anywhere else, and not tried on patients at all.
- Sepsis comes from intensive care; return within 30 days from people with diabetes, 1999-2008.
- Adults only.
- The first-hour list is a reminder, not an order set; a hospital's own protocol comes first.
- The ward's alarm record counts only the patients saved in that account, and cannot say which alarms were right.
- Evidence that follow-up after discharge cuts readmissions is mixed.
- Not certified as a medical device.

[Architecture](docs/architecture.md) · [Contributing](CONTRIBUTING.md) · [MIT licence](LICENSE)
