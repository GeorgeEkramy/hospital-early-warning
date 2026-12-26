/** The chance somebody comes back within 30 days, from what is known when they leave. */
import { useMutation } from "@tanstack/react-query";
import { TrendingDown, TrendingUp } from "lucide-react";
import type { FormEvent } from "react";
import { FollowUpPlan } from "../components/FollowUpPlan";
import { Badge, Button, Card, ErrorNote, Field, PageHeader, Select, Stat, Warning } from "../components/ui";
import * as api from "../lib/api";
import { chance } from "../lib/format";
import type { Readmission } from "../lib/types";
import { CHOICES, FIELDS } from "../lib/words";
import { t } from "../i18n";

// name, lowest, highest, starting value
const NUMBERS: [string, number, number, number][] = [
  ["age", 18, 120, 65],
  ["days", 1, 60, 3],
  ["diagnoses", 1, 20, 5],
  ["medicines", 0, 100, 10],
  ["labs", 0, 150, 40],
  ["procedures", 0, 10, 1],
  ["inpatient", 0, 30, 0],
  ["emergency", 0, 60, 0],
  ["outpatient", 0, 60, 0],
  ["earlier_stays", 0, 60, 0],
];

const BANDS = {
  usual: { tone: "ok", words: () => t("No higher than usual") },
  raised: { tone: "warn", words: () => t("Higher than usual") },
  high: { tone: "danger", words: () => t("In the highest tenth: plan a follow-up") },
} as const;

export default function Discharge() {
  const assess = useMutation({ mutationFn: (body: Record<string, string | number>) => api.post<Readmission>("/readmission", body) });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body: Record<string, string | number> = { sex: String(data.get("sex")) };
    for (const [name] of NUMBERS) body[name] = Number(data.get(name));
    for (const name of Object.keys(CHOICES)) body[name] = String(data.get(name));
    assess.mutate(body);
  }

  const result = assess.data;
  return (
    <>
      <PageHeader title={t("Discharge planning")} subtitle={t("The chance of coming back to hospital within 30 days, to decide who needs a call or a visit first.")} />
      <div className="space-y-4">
        <Warning>{t("Learnt from adults with diabetes in US hospitals, 1999 to 2008. It says nothing about other patients.")}</Warning>
        <form onSubmit={submit} onChange={() => assess.reset()} className="space-y-4">
          <Card>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Select label={t("Sex")} name="sex" defaultValue="female">
                <option value="female">{t("Female")}</option>
                <option value="male">{t("Male")}</option>
              </Select>
              {NUMBERS.map(([name, min, max, start]) => (
                <Field key={name} label={t(FIELDS[name]!)} name={name} type="number" min={min} max={max} required defaultValue={start} />
              ))}
              {Object.entries(CHOICES).map(([name, options]) => (
                <Select key={name} label={t(FIELDS[name]!)} name={name}>
                  {Object.entries(options).map(([value, label]) => (
                    <option key={value} value={value}>
                      {t(label)}
                    </option>
                  ))}
                </Select>
              ))}
            </div>
          </Card>
          <Button type="submit" variant="primary" busy={assess.isPending} className="w-full sm:w-auto">
            {t("Estimate the chance")}
          </Button>
        </form>
        {assess.error && <ErrorNote error={assess.error} />}
        {result && (
          <div role="status" className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Stat label={t("Back within 30 days")} value={chance(result.probability)} note={<Badge tone={BANDS[result.band].tone}>{BANDS[result.band].words()}</Badge>} />
              <Stat label={t("Usual among patients like those it learnt from")} value={chance(result.usual)} />
            </div>
            {result.band !== "usual" && <FollowUpPlan band={result.band} />}
            <Card title={t("What moved the estimate")}>
              <ul className="space-y-2 text-sm">
                {result.reasons.map(([name, moved]) => (
                  <li key={name} className="flex items-center gap-2">
                    {moved > 0 ? <TrendingUp aria-hidden className="size-4 shrink-0 text-danger" /> : <TrendingDown aria-hidden className="size-4 shrink-0 text-ok" />}
                    <span className="min-w-0 flex-1">{t(FIELDS[name] ?? name)}</span>
                    <span className="text-ink-soft">{moved > 0 ? t("raises it") : t("lowers it")}</span>
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        )}
      </div>
    </>
  );
}
