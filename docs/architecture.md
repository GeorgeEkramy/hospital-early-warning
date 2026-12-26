# Architecture

```mermaid
flowchart LR
    nurse([Ward staff]) -->|hourly values, CSV| web[React web app]
    hospital([Hospital system]) -->|FHIR R4 bundle| api
    web --> api[FastAPI]
    subgraph server[API replica, stateless]
        api --> features[features: past hours only]
        features --> sepsis[sepsis model]
        api --> readmit[readmission model]
    end
    api -->|watched patients, encrypted| db[(PostgreSQL)]
    api -->|rate-limit counters| redis[(Redis)]
    train[training job] -->|sealed model files| server
```

## One estimate, step by step

```mermaid
sequenceDiagram
    participant W as Web app
    participant A as API
    participant F as Features
    participant M as Sepsis model
    W->>A: POST /api/v1/watch (age, sex, hours, threshold)
    A->>A: refuse impossible values and hours out of order
    A->>F: one row per hour, gaps left empty
    alt fewer than 3 kinds of vital sign
        A-->>W: not enough to say anything
    else
        F->>M: inputs built from each hour and the hours before it
        M-->>A: probability per hour, what moved the last one
        A->>A: alarms: above threshold, then quiet for 8 hours
        A-->>W: risk, NEWS2, alarms, reasons (codes and numbers)
    end
```

## Code layout

```text
ml/wardwatch_ml/    what the project knows
  catalog.py        the one list of signals: units, plausible limits, LOINC codes
  features.py       the inputs, identical in training and serving
  alarms.py         alarm rules, false alarms a day, the challenge's utility
  rules.py          NEWS2, the score the model is compared with
  readmit.py        the discharge form and the dataset, as the same columns
  train_*.py        grouped cross-validation, the other-hospital test, measuring
  predict.py        serving
backend/app/        domain -> services -> infrastructure -> api, dependencies pointing inwards
frontend/src/       React, one page per task, ten languages
```

## Design decisions

- **The same function builds inputs in training and serving**, and a test checks that no hour sees the future.
- **The alarm rule is one function**, used to choose the threshold, to report the results and to mark alarms
  on screen. What is measured is what rings.
- **A person's answer is kept apart from the model's estimate.** Answering an alarm never changes a score; it
  marks the alarm as seen for as long as the alarm would stay quiet anyway.
- **The threshold is the ward's choice.** The model gives probabilities; how often it may ring is decided
  from the measured trade-off, and sent with the request.
- **It abstains.** With fewer than three kinds of vital sign there is no number.
- **The server returns codes, not sentences**, so ten languages never drift apart.
- **Saved observations are encrypted** (Fernet). Risk and alarm state are stored beside them for sorting.
- **Model files are LightGBM text** with a SHA-256 each. Nothing is unpickled.
- **Replicas hold no state.** Sessions live in the database, limits in Redis.

## What a real deployment would add

The FHIR endpoint shows the shape of an integration. A hospital would instead subscribe to the record system
(HL7 v2 or FHIR Subscriptions), keep the patient identity it already has, send alarms to the pager or nurse
call system, record who acknowledged each, and run behind the hospital's single sign-on.
