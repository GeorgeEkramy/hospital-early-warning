/** Answering an alarm: what was decided, and for sepsis the steps of the first hour with the clock running. */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import * as api from "../lib/api";
import { dateTime, whole } from "../lib/format";
import type { Answer, Decision, PatientDetail, Step } from "../lib/types";
import { DECISIONS, STEPS } from "../lib/words";
import { t } from "../i18n";
import { Button, Card, ErrorNote } from "./ui";

const HOUR = 60; // minutes

function Clock({ since }: { since: string }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 15_000);
    return () => clearInterval(timer);
  }, []);
  // Never below nought: an answer just given can be a moment newer than the last tick.
  const minutes = Math.max(Math.floor((now - new Date(since).getTime()) / 60_000), 0);
  return (
    <p role="status" className="text-sm font-medium">
      {minutes < HOUR ? t("First hour: {count} minutes left.", { count: whole(HOUR - minutes) }) : t("The first hour has passed.")}
    </p>
  );
}

export function AlarmAnswer({ patient, own }: { patient: PatientDetail; own: boolean }) {
  const queries = useQueryClient();
  const saved = (next: PatientDetail) => {
    queries.setQueryData(["patients", String(patient.id)], next);
    void queries.invalidateQueries({ queryKey: ["patients"], exact: true });
  };
  const answer = useMutation({ mutationFn: (decision: Decision) => api.post<PatientDetail>(`/patients/${patient.id}/responses`, { decision }), onSuccess: saved });
  const tick = useMutation({ mutationFn: ({ step, done }: { step: Step; done: boolean }) => api.post<PatientDetail>(`/patients/${patient.id}/steps/${step}`, { done }, "PATCH"), onSuccess: saved });
  const latest: Answer | undefined = patient.responses.at(-1);

  if (!latest && !patient.watch.hours.some((h) => h.alarm)) return null;

  return (
    <Card title={t("Answer the alarm")} hint={t("Saved with your name and the time. Follow your hospital's own protocol.")}>
      <div className="space-y-3">
        {latest && (
          <p className="text-sm">
            {t("{decision}: {name}, {time}, at hour {hour}.", { decision: t(DECISIONS[latest.decision]), name: latest.by, time: dateTime(latest.at), hour: whole(latest.hour) })}
          </p>
        )}
        {!latest && !own && <p className="text-sm">{t("The alarm has not been answered.")}</p>}
        {own && !patient.seen && (
          <div role="group" aria-label={t("Answer the alarm")} className="flex flex-wrap gap-2">
            {(Object.keys(DECISIONS) as Decision[]).map((decision) => (
              <Button key={decision} busy={answer.isPending && answer.variables === decision} onClick={() => answer.mutate(decision)}>
                {t(DECISIONS[decision])}
              </Button>
            ))}
          </div>
        )}
        {latest?.decision === "sepsis" && (
          <>
            <Clock since={latest.at} />
            <ul className="space-y-1">
              {(Object.keys(STEPS) as Step[]).map((step) => (
                <li key={step}>
                  <label className="flex min-h-11 items-center gap-3 text-sm">
                    <input type="checkbox" className="size-5 shrink-0 accent-brand" checked={tick.isPending && tick.variables.step === step ? tick.variables.done : step in latest.steps} disabled={!own || tick.isPending} onChange={(event) => tick.mutate({ step, done: event.target.checked })} />
                    <span className="min-w-0 flex-1 wrap-anywhere">{t(STEPS[step])}</span>
                    {latest.steps[step] && <span className="tabular shrink-0 text-ink-soft">{dateTime(latest.steps[step])}</span>}
                  </label>
                </li>
              ))}
            </ul>
            <p className="text-xs text-ink-soft">{t("Steps of the Surviving Sepsis Campaign hour-1 bundle (2018).")}</p>
          </>
        )}
        {(answer.error ?? tick.error) && <ErrorNote error={answer.error ?? tick.error} />}
      </div>
    </Card>
  );
}
