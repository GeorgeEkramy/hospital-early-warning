/** One followed patient: the curve so far, and the next hour's observations. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { AlarmAnswer } from "../components/AlarmAnswer";
import { HandoverNote } from "../components/HandoverNote";
import { Button, Card, ErrorNote, Field, Loading, PageHeader, Select } from "../components/ui";
import { WatchResult } from "../components/WatchResult";
import * as api from "../lib/api";
import { useAuth } from "../lib/auth";
import { whole } from "../lib/format";
import type { HourIn, PatientDetail, Signal } from "../lib/types";
import { ASKED, signalName } from "../lib/words";
import { msg, t } from "../i18n";
import { nameOf } from "./Ward";

export default function Patient() {
  const { id } = useParams();
  const { session } = useAuth();
  const navigate = useNavigate();
  const queries = useQueryClient();
  const key = ["patients", id];
  const patient = useQuery({ queryKey: key, queryFn: () => api.get<PatientDetail>(`/patients/${Number(id)}`) });
  const signals = useQuery({ queryKey: ["reference"], queryFn: () => api.get<Signal[]>("/reference"), staleTime: Infinity });
  const remove = useMutation({
    mutationFn: () => api.remove(`/patients/${Number(id)}`),
    onSuccess: async () => {
      await queries.invalidateQueries({ queryKey: ["patients"], exact: true });
      void navigate("/ward", { state: { message: msg("The patient was removed.") } });
    },
  });
  const [confirming, setConfirming] = useState(false);
  const own = session?.username !== "demo-visitor";

  if (patient.error) return <ErrorNote error={patient.error} onRetry={() => void patient.refetch()} />;
  if (!patient.data) return <Loading />;
  const data = patient.data;

  return (
    <>
      <PageHeader
        title={nameOf(data)}
        subtitle={t("Age {age}, {hours} hours recorded", { age: whole(data.age), hours: whole(data.hours.length) })}
        actions={
          own && (
            <Button variant="danger" busy={remove.isPending} onClick={() => (confirming ? remove.mutate() : setConfirming(true))}>
              <Trash2 aria-hidden className="size-4" /> {confirming ? t("Press again to remove for good") : t("Remove")}
            </Button>
          )
        }
      />
      <div className="space-y-4">
        {remove.error && <ErrorNote error={remove.error} />}
        <AlarmAnswer patient={data} own={own} />
        <WatchResult watch={data.watch} />
        {signals.data && (
          <HandoverNote name={nameOf(data)} age={data.age} sex={data.male ? "male" : "female"} hours={data.hours} signals={signals.data} watch={data.watch} answer={data.responses.at(-1)} />
        )}
        {own && signals.data && <NextHour patient={data} signals={signals.data} onSaved={(saved) => queries.setQueryData(key, saved)} />}
      </div>
    </>
  );
}

function NextHour({ patient, signals, onSaved }: { patient: PatientDetail; signals: Signal[]; onSaved: (saved: PatientDetail) => void }) {
  const queries = useQueryClient();
  const last = patient.hours.at(-1)!.hour;
  const add = useMutation({
    mutationFn: (body: HourIn) => api.post<PatientDetail>(`/patients/${patient.id}/hours`, body),
    onSuccess: (saved) => {
      onSaved(saved);
      void queries.invalidateQueries({ queryKey: ["patients"], exact: true });
    },
  });
  const [all, setAll] = useState(false);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const values = Object.fromEntries(signals.flatMap((s) => (data.get(s.key) ? [[s.key, Number(data.get(s.key))]] : [])));
    const asked = Object.fromEntries(ASKED.flatMap(([key]) => (data.get(key) ? [[key, data.get(key) === "yes"]] : [])));
    add.mutate({ hour: Number(data.get("hour")), values, ...asked }, { onSuccess: () => form.reset() });
  }

  return (
    <Card title={t("Add the next observations")} hint={t("Fill only what was measured.")}>
      <form onSubmit={submit} className="space-y-3">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          <Field key={last} label={t("Hours since arrival")} name="hour" type="number" min={last + 1} max={1000} required defaultValue={last + 1} />
          {signals
            .filter((s) => all || s.vital)
            .map((s) => (
              <Field key={s.key} label={signalName(s.key)} hint={s.unit || undefined} name={s.key} type="number" step="any" min={s.low} max={s.high} />
            ))}
          {ASKED.map(([key, name]) => (
            <Select key={key} label={t(name)} name={key} defaultValue="">
              <option value="">–</option>
              <option value="no">{t("No")}</option>
              <option value="yes">{t("Yes")}</option>
            </Select>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" variant="primary" busy={add.isPending}>
            {t("Add and estimate again")}
          </Button>
          <Button aria-pressed={all} onClick={() => setAll(!all)}>
            {all ? t("Hide laboratory results") : t("Add laboratory results")}
          </Button>
        </div>
        {add.error && <ErrorNote error={add.error} />}
      </form>
    </Card>
  );
}
