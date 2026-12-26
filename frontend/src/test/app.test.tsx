import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { Toaster } from "../components/feedback";
import { AuthProvider } from "../lib/auth";
import { readSheet } from "../lib/sheet";
import { inputName } from "../lib/words";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

type Sent = { url: string; method: string; body: unknown };

/** A server that knows the given answers, keyed by the end of the address; everything sent is kept. */
function server(answers: Record<string, unknown>, username = "mona") {
  const sent: Sent[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : init?.body;
    sent.push({ url, method: init?.method ?? "GET", body });
    if (url.endsWith("/auth/refresh")) return username ? json({ access_token: "t", username, role: "analyst" }) : json({}, 401);
    const found = Object.entries(answers).find(([end]) => url.split("?")[0]!.endsWith(end));
    return found ? json(found[1]) : json({ message: "That could not be found. It may have been removed." }, 404);
  }));
  return sent;
}

function renderApp(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <App />
          <Toaster />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const signal = (key: string, label: string, low: number, high: number, vital = true) => ({ key, label, unit: "u", low, high, vital });
const REFERENCE = [signal("HR", "Heart rate", 20, 300), signal("Temp", "Temperature", 25, 45), signal("SBP", "Systolic blood pressure", 30, 300), signal("Lactate", "Lactate", 0.1, 35, false)];
const EXAMPLES = [{ label: "Bed 4", age: 68, sex: "male", hours: [{ hour: 1, values: { HR: 88, Temp: 37.2, SBP: 120 } }, { hour: 2, values: { HR: 118, Temp: 38.9, SBP: 92 } }] }];
const WATCH = {
  enough: true,
  vitals_seen: 3,
  threshold: 0.03,
  usual: 0.018,
  consciousness: true,
  reasons: [["HR_change", 0.8], ["ICULOS", -0.1]],
  hours: [{ hour: 1, risk: 0.01, news2: 0, response: "routine", alarm: false }, { hour: 2, risk: 0.09, news2: 7, response: "emergency", alarm: true }],
};
const PATIENT = { id: 3, label: "Bed 4", age: 68, male: true, risk: 0.09, news2: 7, alarm: true, seen: false, updated_at: "2026-05-01T10:00:00Z" };
const alarm = (threshold: number, sensitivity: number, falseDay: number) => ({ threshold, sensitivity, false_alarms_per_patient_day: falseDay, alarm_precision: 0.08, median_hours_before_onset: 7, utility: 0.4 });
const MODELS = { sepsis: { auc: 0.85, patients: 40336, threshold: 0.03, at_threshold: alarm(0.03, 0.7, 0.6), curve: [alarm(0.08, 0.4, 0.2), alarm(0.03, 0.7, 0.6), alarm(0.01, 0.9, 2)], news2: { auc: 0.67, ...alarm(5, 0.8, 1.3) } } };

/** Rules a browser without layout can judge; contrast and size are fixed by the styles. */
async function problems() {
  const found = await axe.run(document.body, { rules: { "color-contrast": { enabled: false }, region: { enabled: false } } });
  return found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

describe("watching a patient", () => {
  it("works without an account: loads an example, scores it and shows the alarm", async () => {
    const sent = server({ "/reference": REFERENCE, "/examples": EXAMPLES, "/watch": WATCH }, "");
    renderApp("/");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Made-up patient 1" }));
    expect(screen.getByLabelText("Heart rate, hour 2")).toHaveValue(118);
    await user.click(screen.getByRole("button", { name: "Estimate the risk" }));

    expect(await screen.findByText("Review this patient now")).toBeInTheDocument();
    expect(screen.getByText("Emergency: a critical care team assesses. Monitor continuously.")).toBeInTheDocument();
    expect(screen.getByText("Heart rate: change since arrival")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Create a free account" })).toBeInTheDocument();
    expect(sent.find((s) => s.url.endsWith("/watch"))!.body).toMatchObject({ age: 68, sex: "male", hours: [{ hour: 1 }, { hour: 2, values: { HR: 118 } }] });
    expect(await problems()).toEqual([]);
  });

  it("lists the ward with the ringing patient marked", async () => {
    server({ "/patients": { items: [PATIENT], total: 1 } });
    renderApp("/ward");
    const row = (await screen.findByRole("link", { name: "Bed 4" })).closest("tr")!;

    expect(within(row).getByText("Ringing")).toBeInTheDocument();
    expect(await problems()).toEqual([]);
  });

  it("answers an alarm and ticks the first hour's steps", async () => {
    const detail = { ...PATIENT, hours: EXAMPLES[0]!.hours, watch: WATCH, responses: [] };
    const answered = { ...detail, seen: true, responses: [{ decision: "sepsis", hour: 2, at: new Date().toISOString(), by: "nurse", steps: {} }] };
    const sent = server({ "/patients/3": detail, "/patients/3/responses": answered, "/patients/3/steps/cultures": answered, "/reference": REFERENCE }, "nurse");
    renderApp("/ward/3");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Treating as sepsis" }));

    expect(await screen.findByText("First hour: 60 minutes left.")).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: "Take blood cultures before antibiotics" }));
    await waitFor(() => expect(sent.some((s) => s.url.includes("/steps/cultures"))).toBe(true));
    expect(await problems()).toEqual([]);
  });

  it("writes a handover note from what is on screen", async () => {
    const hours = EXAMPLES[0]!.hours.map((h) => ({ ...h, confused: null, oxygen: null })); // as the API sends them
    server({ "/patients/3": { ...PATIENT, hours, watch: WATCH, responses: [] }, "/reference": REFERENCE }, "nurse");
    renderApp("/ward/3");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Write the note" }));
    expect(screen.queryByText(/New confusion or not fully alert: /)).not.toBeInTheDocument();
    expect(screen.queryAllByText("The alarm has not been answered.").length).toBeGreaterThan(0);

    expect(screen.getByRole("heading", { name: "Recommendation" })).toBeInTheDocument();
    expect(screen.getByText("Heart rate 118 u (hour 2)")).toBeInTheDocument();
    expect(screen.getByText("The alarm has not been answered.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Copy" }));
    expect(await navigator.clipboard.readText()).toContain("SITUATION");
    expect(await problems()).toEqual([]);
  });

  it("warns a ward whose alarm rings far more often than in testing", async () => {
    const record = { patients: 1, patient_days: 6, alarms: 12, alarms_per_patient_day: 2, expected_per_patient_day: 0.69, unanswered: 1, answers: { sepsis: 2, not_sepsis: 3, already: 0, later: 0 } };
    server({ "/patients": { items: [PATIENT], total: 1 }, "/patients/record": record }, "nurse");
    renderApp("/ward");

    expect(await screen.findByText(/rings much more often here/)).toBeInTheDocument();
    expect(await problems()).toEqual([]);
  });

  it("plans a follow-up with dates for somebody likely to come back", async () => {
    server({ "/readmission": { probability: 0.31, band: "high", usual: 0.11, reasons: [["inpatient", 0.6]] } }, "");
    renderApp("/discharge");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Estimate the chance" }));
    const day = await screen.findByLabelText("Day they go home");
    await user.clear(day);
    await user.type(day, "2026-03-30");

    expect(screen.getByText("Phone them by 2 Apr 2026.")).toBeInTheDocument();
    expect(screen.getByText("Appointment by 2 Apr 2026.")).toBeInTheDocument();
    expect(await problems()).toEqual([]);
  });

  it("lets the demo look but not add", async () => {
    server({ "/patients/3": { ...PATIENT, hours: EXAMPLES[0]!.hours, watch: WATCH, responses: [] }, "/reference": REFERENCE }, "demo-visitor");
    renderApp("/ward/3");

    expect(await screen.findByRole("heading", { level: 1, name: "Bed 4" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add and estimate again" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove" })).not.toBeInTheDocument();
  });

  it("keeps the alarm setting a ward chooses", async () => {
    server({ "/model": MODELS }, "");
    renderApp("/alarms");
    const user = userEvent.setup();
    const slider = await screen.findByRole("slider", { name: "From rare alarms to frequent ones" });
    expect(slider).toHaveValue("1");
    await user.click(screen.getByRole("button", { name: "Use this setting" }));

    await waitFor(() => expect(localStorage.getItem("alarm-threshold")).toBe("0.03"));
    expect(await problems()).toEqual([]);
    localStorage.clear();
  });
});

describe("observations from a file", () => {
  it("reads named columns, leaving empty cells out", () => {
    const hours = readSheet("ICULOS|HR|Temp|Unit1\n3|90|NaN|1\n5|95|38.1|1\n", REFERENCE);

    expect(hours).toEqual([{ hour: 3, values: { HR: 90 } }, { hour: 5, values: { HR: 95, Temp: 38.1 } }]);
    expect(readSheet("Heart rate;Temperature\n90;37,5\n", REFERENCE)).toEqual([{ hour: 1, values: { HR: 90, Temp: 37.5 } }]);
  });

  it("reads the two yes or no questions of NEWS2", () => {
    const hours = readSheet("HR,Confused,Oxygen\n90,no,1\n92,,\n", REFERENCE);

    expect(hours).toEqual([{ hour: 1, values: { HR: 90 }, confused: false, oxygen: true }, { hour: 2, values: { HR: 92 } }]);
    expect(() => readSheet("HR,Oxygen\n90,maybe\n", REFERENCE)).toThrow("should be yes or no");
  });

  it.each([
    ["HR\n", "The file needs a row of column names"],
    ["name,address\nx,y\n", "No column is named after"],
    ["HR\n900\n", "Row {row}: {value} is not a possible value"],
    ["hour,HR\n2,90\n2,91\n", "List the hours in order"],
  ])("refuses %j in words", (text, message) => {
    expect(() => readSheet(text, REFERENCE)).toThrow(message);
  });

  it("names every kind of model input", () => {
    expect([inputName("Temp_max"), inputName("Resp"), inputName("shock_index")]).toEqual(["Temperature: highest of the last 6 hours", "Breathing rate", "Heart rate compared with blood pressure"]);
  });
});
