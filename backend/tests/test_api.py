"""The two models through the HTTP interface: what a ward, a discharge nurse and a hospital system send."""

import pytest
from conftest import CSRF, login

from app.domain.entities import ANSWERED_FOR
from wardwatch_ml.alarms import SILENCE
from wardwatch_ml.examples import EXAMPLES

WATCH = "/api/v1/watch"
PATIENTS = "/api/v1/patients"
FHIR = "/api/v1/fhir/assess"
DETERIORATING = next(e for e in EXAMPLES if e["label"] == "Bed 4")
STABLE = next(e for e in EXAMPLES if e["label"] == "Bed 7")
FORM = {
    "age": 70,
    "sex": "male",
    "days": 6,
    "diagnoses": 9,
    "medicines": 18,
    "labs": 55,
    "procedures": 1,
    "inpatient": 0,
    "admission": "emergency",
    "discharged_to": "home",
    "diagnosis": "circulatory",
    "insulin": "steady",
    "medicine_changed": "no",
    "a1c": "not_done",
}


def stay(example: dict) -> dict:
    return {key: example[key] for key in ("age", "sex", "hours")}


def test_a_worsening_patient_scores_higher_than_a_stable_one_without_signing_in(client):
    worse = client.post(WATCH, json=stay(DETERIORATING)).json()
    stable = client.post(WATCH, json=stay(STABLE)).json()

    assert worse["enough"] and len(worse["reasons"]) == 4
    assert worse["hours"][-1]["risk"] > stable["hours"][-1]["risk"]
    assert any(h["alarm"] for h in worse["hours"]) and worse["hours"][-1]["news2"] >= 5


def test_a_ward_may_choose_when_the_alarm_rings(client):
    never = client.post(WATCH, json=stay(DETERIORATING) | {"threshold": 0.999}).json()
    assert never["threshold"] == 0.999 and not any(h["alarm"] for h in never["hours"])


def test_it_says_when_too_little_was_measured(client):
    thin = {"age": 50, "sex": "female", "hours": [{"hour": 1, "values": {"HR": 80, "Lactate": 2}}]}
    answer = client.post(WATCH, json=thin).json()
    assert answer["enough"] is False and answer["hours"] == [] and answer["vitals_seen"] == 1


@pytest.mark.parametrize(
    ("change", "sentence"),
    [
        ({"hours": [{"hour": 1, "values": {"HR": 9000}}]}, "Heart rate does not look right"),
        ({"hours": [{"hour": 2, "values": {}}, {"hour": 2, "values": {}}]}, "List the hours in order"),
        ({"hours": [{"hour": 1, "values": {"Magic": 1}}]}, "is not one of the allowed choices"),
        ({"age": 4}, "Age must be at least 18"),
    ],
)
def test_impossible_observations_are_refused_in_words(client, change, sentence):
    response = client.post(WATCH, json=stay(STABLE) | change)
    assert response.status_code == 422
    assert sentence in str(response.json()["errors"])


def test_leaving_hospital_gives_a_chance_a_band_and_its_reasons(client):
    first = client.post("/api/v1/readmission", json=FORM).json()
    often = client.post("/api/v1/readmission", json=FORM | {"inpatient": 6, "emergency": 5}).json()

    assert 0 < first["probability"] < often["probability"] < 1
    assert often["band"] == "high" and len(often["reasons"]) == 4


def test_the_measured_results_are_public_without_file_checksums(client):
    models = client.get("/api/v1/model").json()
    assert set(models) == {"sepsis", "readmission"}
    assert models["sepsis"]["auc"] > models["sepsis"]["news2"]["auc"]
    assert "sha256" not in models["sepsis"] and "columns" not in models["sepsis"]
    assert len(client.get("/api/v1/reference").json()) == 33


def test_a_patient_is_followed_hour_by_hour(client, analyst):
    saved = client.post(PATIENTS, json=stay(STABLE) | {"label": "Bed 7"}, headers=analyst)
    assert saved.status_code == 201, saved.text
    patient = f"{PATIENTS}/{saved.json()['id']}"
    last = STABLE["hours"][-1]["hour"]

    old = client.post(f"{patient}/hours", json={"hour": last, "values": {"HR": 90}}, headers=analyst)
    assert old.status_code == 422 and "later than" in old.json()["message"]

    crashing = {"HR": 135, "SBP": 78, "Resp": 32, "Temp": 39.4, "O2Sat": 88}
    after = client.post(
        f"{patient}/hours", json={"hour": last + 1, "values": crashing}, headers=analyst
    ).json()

    assert after["risk"] > saved.json()["risk"] and after["news2"] >= 7
    assert client.get(patient, headers=analyst).json()["hours"][-1]["values"]["SBP"] == 78
    assert client.delete(patient, headers=analyst).status_code == 204
    assert client.get(patient, headers=analyst).status_code == 404


def bundle(hours: list[dict], gender="male", born="1958-03-01") -> dict:
    codes = {"HR": "8867-4", "SBP": "8480-6", "Temp": "8310-5", "Resp": "9279-1"}
    observations = [
        {
            "resourceType": "Observation",
            "code": {"coding": [{"system": "http://loinc.org", "code": codes[name]}]},
            "effectiveDateTime": f"2026-03-01T{hour:02}:15:00Z",
            "valueQuantity": {"value": value},
        }
        for hour, values in enumerate(hours)
        for name, value in values.items()
    ]
    patient = {"resourceType": "Patient", "gender": gender, "birthDate": born}
    return {"resourceType": "Bundle", "entry": [{"resource": r} for r in [patient, *observations]]}


def test_a_hospital_system_gets_fhir_back_with_a_flag_when_it_should_act(client):
    who = login(client)
    sick = [
        {"HR": 95, "SBP": 115, "Temp": 37.8, "Resp": 20},
        {"HR": 134, "SBP": 80, "Temp": 39.5, "Resp": 31},
    ]

    found = client.post(FHIR, json=bundle(sick), headers=who).json()

    kinds = [e["resource"]["resourceType"] for e in found["entry"]]
    assert kinds == ["RiskAssessment", "Flag"]
    assert 0 < found["entry"][0]["resource"]["prediction"][0]["probabilityDecimal"] < 1


@pytest.mark.parametrize(
    ("body", "sentence"),
    [
        (bundle([{"HR": 90}], gender="unknown"), "needs one Patient"),
        (bundle([]), "no observation with a LOINC code"),
        (bundle([{"HR": 90}]), "Too few vital signs"),
        (bundle([{"HR": 9000}]), "outside what this app reads"),
    ],
)
def test_a_bad_bundle_is_explained(client, body, sentence):
    response = client.post(FHIR, json=body, headers=login(client))
    assert response.status_code == 422 and sentence in response.json()["message"]


def test_an_api_key_can_score_but_not_read_the_ward(client, analyst):
    made = client.post(
        "/api/v1/auth/keys", json={"name": "monitor", "password": "another-long-passphrase"}, headers=analyst
    )
    key = {"Authorization": f"Bearer {made.json()['key']}"}
    sick = [{"HR": 95, "SBP": 115, "Temp": 37.8, "Resp": 20}]

    assert client.post(FHIR, json=bundle(sick), headers=key).status_code == 200
    refused = client.get(PATIENTS, headers=key)
    assert refused.status_code == 403 and "score observations" in refused.json()["message"]
    assert client.post(FHIR, json=bundle(sick), headers=CSRF).status_code == 401


def test_consciousness_and_oxygen_count_towards_news2_only(client):
    hours = [{"hour": 1, "values": {"HR": 80, "Resp": 16, "Temp": 37, "SBP": 120}}]
    body = {"age": 60, "sex": "female", "hours": hours}
    plain = client.post("/api/v1/watch", json=body).json()

    hours.append({"hour": 2, "values": {}, "confused": True, "oxygen": True})
    hours.append({"hour": 3, "values": {"HR": 80}})
    asked = client.post("/api/v1/watch", json=body).json()

    assert plain["consciousness"] is False and plain["hours"][0]["response"] == "routine"
    assert asked["consciousness"] is True
    # what was recorded at hour 2 still stands at hour 3
    assert [h["news2"] for h in asked["hours"]] == [0, 5, 5]
    assert asked["hours"][-1]["response"] == "urgent"
    assert asked["hours"][0]["risk"] == plain["hours"][0]["risk"]


def test_an_alarm_is_answered_and_the_first_hour_followed(client, analyst):
    saved = client.post(PATIENTS, json=stay(DETERIORATING) | {"label": "Bed 4"}, headers=analyst).json()
    path = f"{PATIENTS}/{saved['id']}"
    assert saved["alarm"] and not saved["seen"] and saved["responses"] == []

    early = client.patch(f"{path}/steps/lactate", json={"done": True}, headers=analyst)
    assert early.status_code == 422 and "treating this as sepsis" in early.json()["message"]

    answered = client.post(f"{path}/responses", json={"decision": "sepsis"}, headers=analyst).json()
    assert answered["seen"] and answered["responses"][0]["by"] == "analyst"

    def tick(done: bool) -> dict:
        body = client.patch(f"{path}/steps/lactate", json={"done": done}, headers=analyst).json()
        return body["responses"][0]["steps"]

    first = tick(True)
    assert list(first) == ["lactate"] and tick(True) == first and tick(False) == {}
    assert client.patch(f"{path}/steps/prayer", json={"done": True}, headers=analyst).status_code == 422
    nonsense = client.post(f"{path}/responses", json={"decision": "ignore"}, headers=analyst)
    assert nonsense.status_code == 422

    # the same silence as the alarm: eight hours later it wants an answer again
    hour = DETERIORATING["hours"][-1]["hour"] + 8
    later = client.post(f"{path}/hours", json={"hour": hour, "values": {"HR": 120}}, headers=analyst)
    assert not later.json()["seen"]


def test_nobody_answers_another_accounts_alarm(client, admin, analyst):
    saved = client.post(PATIENTS, json=stay(DETERIORATING) | {"label": "Bed 4"}, headers=analyst).json()

    path = f"{PATIENTS}/{saved['id']}/responses"
    assert client.post(path, json={"decision": "sepsis"}, headers=admin).status_code == 404


def test_the_answer_covers_as_long_as_the_alarm_stays_quiet():
    assert ANSWERED_FOR == SILENCE


def test_a_ward_sees_how_often_its_own_alarm_rings(client, admin, analyst):
    saved = client.post(PATIENTS, json=stay(DETERIORATING) | {"label": "Bed 4"}, headers=analyst).json()
    client.post(PATIENTS, json=stay(STABLE) | {"label": "Bed 7"}, headers=analyst)

    before = client.get(f"{PATIENTS}/record", headers=analyst).json()
    client.post(f"{PATIENTS}/{saved['id']}/responses", json={"decision": "not_sepsis"}, headers=analyst)
    after = client.get(f"{PATIENTS}/record", headers=analyst).json()

    rang = sum(h["alarm"] for h in saved["watch"]["hours"])
    assert before["patients"] == 2 and before["alarms"] == rang and before["unanswered"] == 1
    assert before["patient_days"] == pytest.approx(36 / 24)
    assert before["alarms_per_patient_day"] == pytest.approx(rang / 1.5)
    assert 0.5 < before["expected_per_patient_day"] < 1
    assert after["unanswered"] == 0 and after["answers"]["not_sepsis"] == 1
    empty = client.get(f"{PATIENTS}/record", headers=admin).json()
    assert empty["patients"] == 0 and empty["alarms_per_patient_day"] == 0
