/** What to arrange for somebody likely to come back, with dates counted from the day they go home. */
import { useState } from "react";
import { dayOf } from "../lib/format";
import { t } from "../i18n";
import { PrintButton } from "./PrintButton";
import { Card, Field } from "./ui";

const CALL_WITHIN = 3; // days: the RED toolkit rings 2 to 3 days after discharge
const APPOINTMENT_WITHIN = { high: 3, raised: 7 }; // days

/** Today where the reader is, as a date input writes it. */
const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 10);

function after(day: string, days: number) {
  const date = new Date(`${day}T12:00:00`);
  date.setDate(date.getDate() + days);
  return dayOf(date);
}

export function FollowUpPlan({ band }: { band: "raised" | "high" }) {
  const [home, setHome] = useState(today);
  const day = home || today(); // the field can be cleared while typing
  const items = [
    t("Phone them by {date}.", { date: after(day, CALL_WITHIN) }),
    t("Appointment by {date}.", { date: after(day, APPOINTMENT_WITHIN[band]) }),
    t("Check every medicine against what they took before, and explain what changed."),
    t("Ask them to say the plan back in their own words."),
    t("Give a number to ring, and the signs that mean come back."),
  ];
  const source = t("Timing from the Re-Engineered Discharge (RED) toolkit and health-system guidance.");

  return (
    <Card title={t("Follow-up to arrange")} hint={t("Evidence that follow-up cuts readmissions is mixed, so spend the effort where the risk is highest.")}>
      <div className="space-y-3">
        <div className="max-w-52">
          <Field label={t("Day they go home")} type="date" value={home} onChange={(event) => setHome(event.target.value)} />
        </div>
        <ul>
          {items.map((item) => (
            <li key={item}>
              <label className="flex min-h-11 items-center gap-3 text-sm">
                <input type="checkbox" className="size-5 shrink-0 accent-brand" />
                <span className="min-w-0 flex-1 wrap-anywhere">{item}</span>
              </label>
            </li>
          ))}
        </ul>
        <p className="text-xs text-ink-soft">{source}</p>
        <PrintButton>
          <h2 className="text-base font-semibold">{t("Follow-up to arrange")}</h2>
          <ul>
            {items.map((item) => (
              <li key={item}>☐ {item}</li>
            ))}
          </ul>
          <p>{source}</p>
        </PrintButton>
      </div>
    </Card>
  );
}
