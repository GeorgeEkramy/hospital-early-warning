/** A warning system is only used if it does not ring all day. Here a ward chooses how often it may. */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { SeriesChart } from "../components/SeriesChart";
import { Button, Card, ErrorNote, Loading, PageHeader, Stat, Table } from "../components/ui";
import * as api from "../lib/api";
import { chance, decimal, percent, whole } from "../lib/format";
import { notify } from "../lib/notify";
import { recall, remember } from "../lib/storage";
import type { Alarms as Setting, Models } from "../lib/types";
import { msg, t } from "../i18n";

export const useModels = () => useQuery({ queryKey: ["model"], queryFn: () => api.get<Models>("/model"), staleTime: Infinity });

const closest = (curve: Setting[], threshold: number) =>
  curve.reduce((best, s, i) => (Math.abs(s.threshold - threshold) < Math.abs(curve[best]!.threshold - threshold) ? i : best), 0);

export default function Alarms() {
  const models = useModels();
  const sepsis = models.data?.sepsis;
  const [chosen, setChosen] = useState<number | null>(null);

  return (
    <>
      <PageHeader title={t("How often may it ring?")} subtitle={t("Every alarm costs somebody's time. Fewer alarms miss more patients; more alarms get ignored.")} />
      {models.error && <ErrorNote error={models.error} onRetry={() => void models.refetch()} />}
      {models.isPending && <Loading />}
      {sepsis &&
        (() => {
          // The recommended setting is one of the steps, so that this page shows the same numbers as the report.
          const curve = [...sepsis.curve.filter((s) => s.threshold !== sepsis.at_threshold.threshold), sepsis.at_threshold].sort((a, b) => b.threshold - a.threshold);
          const saved = Number(recall("alarm-threshold")) || sepsis.threshold;
          const index = chosen ?? closest(curve, saved);
          const at = curve[index]!;
          const news2 = sepsis.news2;
          return (
            <div className="space-y-4">
              <Card title={t("Alarm setting")}>
                <label htmlFor="setting" className="mb-1 block text-sm font-medium">
                  {t("From rare alarms to frequent ones")}
                </label>
                <input
                  id="setting"
                  type="range"
                  min={0}
                  max={curve.length - 1}
                  value={index}
                  onChange={(event) => setChosen(Number(event.target.value))}
                  aria-valuetext={t("{count} false alarms per patient per day", { count: decimal(at.false_alarms_per_patient_day) })}
                  className="h-11 w-full accent-brand"
                />
                <div role="status" className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <Stat label={t("Sepsis cases it warns about in time")} value={percent(at.sensitivity)} />
                  <Stat label={t("False alarms per patient per day")} value={decimal(at.false_alarms_per_patient_day)} />
                  <Stat label={t("Alarms that are right")} value={percent(at.alarm_precision)} note={t("About 1 in {count}", { count: whole(Math.round(1 / Math.max(at.alarm_precision, 0.001))) })} />
                  <Stat label={t("Typical warning before onset")} value={t("{count} hours", { count: decimal(at.median_hours_before_onset, 0) })} />
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button
                    variant="primary"
                    onClick={() => {
                      remember("alarm-threshold", String(at.threshold));
                      notify({ message: msg("This setting is now used when you watch a patient on this device.") });
                    }}
                  >
                    {t("Use this setting")}
                  </Button>
                  <Button
                    onClick={() => {
                      remember("alarm-threshold", "");
                      setChosen(closest(curve, sepsis.threshold));
                    }}
                  >
                    {t("Back to the recommended one")}
                  </Button>
                </div>
                <p className="mt-2 text-sm text-ink-soft">{t("The alarm rings at an estimated risk of {level} or more.", { level: chance(at.threshold) })}</p>
              </Card>
              <Card title={t("What more alarms buy")}>
                <SeriesChart
                  x={curve.map((s) => s.false_alarms_per_patient_day)}
                  y={curve.map((s) => s.sensitivity)}
                  xLabel={t("False alarms per patient per day")}
                  xFormat={(v) => decimal(v)}
                  yFormat={(v) => percent(v)}
                  marks={[{ x: at.false_alarms_per_patient_day, y: at.sensitivity }]}
                  summary={t("Cases found in time (up) against false alarms per patient per day (along). The large dot is your setting.")}
                />
              </Card>
              <Card title={t("Against the NEWS2 bedside score")} hint={t("Both counted the same way, on the same {count} patients.", { count: whole(sepsis.patients) })}>
                <Table caption={t("Against the NEWS2 bedside score")} head={[t("Rule"), t("Found in time"), t("False alarms a day"), t("Alarms that are right")]}>
                  <tr>
                    <td>{t("This setting")}</td>
                    <td>{percent(at.sensitivity)}</td>
                    <td>{decimal(at.false_alarms_per_patient_day)}</td>
                    <td>{percent(at.alarm_precision, 1)}</td>
                  </tr>
                  <tr>
                    <td>{t("NEWS2 of 5 or more")}</td>
                    <td>{percent(news2.sensitivity)}</td>
                    <td>{decimal(news2.false_alarms_per_patient_day)}</td>
                    <td>{percent(news2.alarm_precision, 1)}</td>
                  </tr>
                </Table>
              </Card>
            </div>
          );
        })()}
    </>
  );
}
