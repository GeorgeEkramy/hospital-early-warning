"""Capacity test: every simulated client sends its next request as soon as the last one returns.

    WARDWATCH_ADMIN_PASSWORD=... locust -f loadtest/locustfile.py --headless \\
        --users 30 --spawn-rate 10 --run-time 60s --host http://localhost:8080

Raise the rate limits for the run (see .github/workflows/load-test.yml), or you measure the limiter.
"""

# ruff: noqa: S311 - made-up results for load, nothing secret
import os
import random

import requests
from locust import HttpUser, constant, events, task

SESSION: dict = {}


def vital_signs() -> dict:
    return {
        "HR": random.randint(55, 130),
        "O2Sat": random.randint(88, 100),
        "Temp": round(random.uniform(36, 39.5), 1),
        "SBP": random.randint(85, 160),
        "MAP": random.randint(55, 110),
        "Resp": random.randint(10, 30),
    }


def stay(hours: int) -> dict:
    """A patient with vital signs every hour and laboratory results every eighth."""
    labs = {"Lactate": 2.1, "WBC": 11.5, "Creatinine": 1.1, "Platelets": 210}
    rows = [
        {"hour": hour, "values": vital_signs() | (labs if hour % 8 == 1 else {})}
        for hour in range(1, hours + 1)
    ]
    return {"age": random.randint(18, 90), "sex": random.choice(["male", "female"]), "hours": rows}


LEAVING = {
    "age": 70,
    "sex": "male",
    "days": 6,
    "diagnoses": 9,
    "medicines": 18,
    "labs": 55,
    "procedures": 1,
    "admission": "emergency",
    "discharged_to": "home",
    "diagnosis": "circulatory",
    "insulin": "steady",
    "medicine_changed": "no",
    "a1c": "not_done",
}


@events.test_start.add_listener
def sign_in(environment, **_):
    # One shared token: this measures scoring patients, not the sign-in limit.
    credentials = {"username": "admin", "password": os.environ["WARDWATCH_ADMIN_PASSWORD"]}
    response = requests.post(f"{environment.host}/api/v1/auth/login", json=credentials, timeout=15)
    response.raise_for_status()
    SESSION["headers"] = {"Authorization": f"Bearer {response.json()['access_token']}"}


class Client(HttpUser):
    wait_time = constant(0)

    @task(10)
    def one_day(self):
        self.client.post("/api/v1/watch", json=stay(24))

    @task(3)
    def a_week(self):
        self.client.post("/api/v1/watch", json=stay(168), name="/api/v1/watch (a week)")

    @task(4)
    def discharge(self):
        self.client.post("/api/v1/readmission", json=LEAVING)

    @task(1)
    def save_and_remove(self):
        body = stay(12) | {"label": "load"}
        saved = self.client.post("/api/v1/patients", json=body, headers=SESSION["headers"])
        if saved.ok:  # the ward has a limit, so what is added is taken away again
            path = f"/api/v1/patients/{saved.json()['id']}"
            self.client.delete(path, headers=SESSION["headers"], name="/api/v1/patients/{id}")

    @task(2)
    def ward(self):
        self.client.get("/api/v1/patients?limit=50", headers=SESSION["headers"], name="/api/v1/patients")

    @task(1)
    def reference(self):
        self.client.get("/api/v1/reference")
