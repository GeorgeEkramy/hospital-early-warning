/** How often the alarm rings on this ward, beside what testing led to expect. */
import { useQuery } from "@tanstack/react-query";
import * as api from "../lib/api";
import { decimal, whole } from "../lib/format";
import type { Decision, WardRecord } from "../lib/types";
import { DECISIONS } from "../lib/words";
import { t } from "../i18n";
import { Card, ErrorNote, Stat, Warning } from "./ui";

const ENOUGH_DAYS = 5; // patient-days before a rate is worth comparing
const MUCH_MORE = 1.5; // times the rate seen in testing

export function WardRecordCard() {
  const record = useQuery({ queryKey: ["patients", "record"], queryFn: () => api.get<WardRecord>("/patients/record") });
  if (record.error) return <ErrorNote error={record.error} onRetry={() => void record.refetch()} />;
  if (!record.data?.patients) return null;
  const data = record.data;
  const answered = Object.values(data.answers).reduce((a, b) => a + b, 0);

  return (
    <Card title={t("Your ward's alarms")} hint={t("A setting that suits one hospital can ring too often in another.")}>
      <div className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-3">
          <Stat label={t("Alarms per patient per day")} value={decimal(data.alarms_per_patient_day)} note={t("Seen in testing: {rate}", { rate: decimal(data.expected_per_patient_day) })} />
          <Stat label={t("Patient-days watched")} value={decimal(data.patient_days, 1)} note={t("Alarms: {count}", { count: whole(data.alarms) })} />
          <Stat label={t("Waiting for an answer")} value={whole(data.unanswered)} />
        </div>
        {data.patient_days < ENOUGH_DAYS ? (
          <p className="text-sm text-ink-soft">{t("Too few days so far to compare. Look again after {days} patient-days.", { days: whole(ENOUGH_DAYS) })}</p>
        ) : (
          data.alarms_per_patient_day > MUCH_MORE * data.expected_per_patient_day && <Warning>{t("It rings much more often here than in testing. Review the alarm setting with your clinical lead.")}</Warning>
        )}
        {answered > 0 && (
          <ul className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
            {(Object.keys(DECISIONS) as Decision[]).map((decision) => (
              <li key={decision}>
                {t(DECISIONS[decision])}: <span className="tabular font-medium">{whole(data.answers[decision])}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
