/** Score a stay: type the observations hour by hour, or read them from a file. Nothing is stored. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Save } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { HandoverNote } from "../components/HandoverNote";
import { ObservationSheet } from "../components/ObservationSheet";
import { Button, Card, ErrorNote, Field, Loading, PageHeader, Select } from "../components/ui";
import { WatchResult } from "../components/WatchResult";
import * as api from "../lib/api";
import { useAuth } from "../lib/auth";
import { AppError } from "../lib/errors";
import { MOST_HOURS, readSheet } from "../lib/sheet";
import { recall } from "../lib/storage";
import type { Example, PatientDetail, Signal, Stay, Watch as Result } from "../lib/types";
import { msg, t } from "../i18n";

const MOST_BYTES = 1_000_000;

export default function Watch() {
  const signals = useQuery({ queryKey: ["reference"], queryFn: () => api.get<Signal[]>("/reference"), staleTime: Infinity });
  const examples = useQuery({ queryKey: ["examples"], queryFn: () => api.get<Example[]>("/examples"), staleTime: Infinity });
  const [stay, setStay] = useState<Stay>({ age: 60, sex: "female", hours: [{ hour: 1, values: {} }] });
  const [fileError, setFileError] = useState<unknown>(null);
  const threshold = Number(recall("alarm-threshold")) || undefined; // chosen on the alarms page
  const score = useMutation({ mutationFn: (body: Stay) => api.post<Result>("/watch", { ...body, threshold }) });

  function change(next: Partial<Stay>) {
    setStay({ ...stay, ...next });
    score.reset(); // the old answer is not about these numbers
  }

  async function read(file: File | undefined) {
    if (!file) return;
    setFileError(null);
    try {
      if (file.size > MOST_BYTES) throw new AppError(msg("The file is too large. Choose a smaller one."), {}, 0);
      change({ hours: readSheet(await file.text(), signals.data!) });
    } catch (error) {
      setFileError(error instanceof AppError ? error : new AppError(msg("The file could not be read."), {}, 0));
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    score.mutate(stay);
  }

  return (
    <>
      <PageHeader title={t("Watch a patient")} subtitle={t("Sepsis risk for the next 6 hours, from vital signs and laboratory results. Nothing is stored unless you save it.")} />
      {signals.error && <ErrorNote error={signals.error} onRetry={() => void signals.refetch()} />}
      {signals.isPending && <Loading />}
      {signals.data && (
        <div className="space-y-4">
          <Card title={t("Try it")}>
            <div className="flex flex-wrap items-end gap-3">
              {examples.data?.map((example) => (
                <Button key={example.label} onClick={() => change({ age: example.age, sex: example.sex, hours: example.hours })}>
                  <Activity aria-hidden className="size-4" /> {t("Made-up patient {number}", { number: examples.data.indexOf(example) + 1 })}
                </Button>
              ))}
              <Field
                label={t("Or a CSV file of observations")}
                hint={t("A row per hour, columns named like HR, Temp, SBP. At most {limit} hours.", { limit: MOST_HOURS })}
                type="file"
                accept=".csv,.tsv,.psv,.txt,text/csv"
                onChange={(event) => void read(event.target.files?.[0])}
              />
            </div>
            {fileError != null && (
              <div className="mt-3">
                <ErrorNote error={fileError} />
              </div>
            )}
          </Card>
          <form onSubmit={submit} className="space-y-4">
            <Card title={t("The patient")}>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label={t("Age")} type="number" min={18} max={120} required value={stay.age || ""} onChange={(e) => change({ age: Number(e.target.value) })} />
                <Select label={t("Sex")} value={stay.sex} onChange={(e) => change({ sex: e.target.value as Stay["sex"] })}>
                  <option value="female">{t("Female")}</option>
                  <option value="male">{t("Male")}</option>
                </Select>
              </div>
            </Card>
            <Card title={t("Observations by hour")} hint={t("Leave a cell empty when nothing was measured.")}>
              <ObservationSheet signals={signals.data} hours={stay.hours} onChange={(hours) => change({ hours })} />
            </Card>
            <Button type="submit" variant="primary" busy={score.isPending} className="w-full sm:w-auto">
              {t("Estimate the risk")}
            </Button>
          </form>
          {score.error && <ErrorNote error={score.error} />}
          {score.data && (
            <>
              <WatchResult watch={score.data} />
              <HandoverNote name={t("This patient")} age={stay.age} sex={stay.sex} hours={stay.hours} signals={signals.data} watch={score.data} />
              <SaveToWard stay={stay} />
            </>
          )}
        </div>
      )}
    </>
  );
}

function SaveToWard({ stay }: { stay: Stay }) {
  const { session } = useAuth();
  const queries = useQueryClient();
  const save = useMutation({
    mutationFn: (label: string) => api.post<PatientDetail>("/patients", { ...stay, label }),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["patients"] }),
  });

  if (!session || session.username === "demo-visitor") {
    return (
      <Card>
        <p className="text-sm">{session ? t("The demo is shared, so nothing can be saved in it. Create your own account to keep a ward.") : t("To follow patients over time, keep them in your own ward list.")}</p>
        {!session && (
          <Link to="/register" className="inline-flex min-h-11 items-center text-sm font-medium text-brand underline">
            {t("Create a free account")}
          </Link>
        )}
      </Card>
    );
  }

  return (
    <Card title={t("Follow this patient")} hint={t("Observations are saved encrypted. Use a bed or a nickname, never a name.")}>
      <form
        className="grid items-end gap-3 sm:grid-cols-[1fr_auto]"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(String(new FormData(event.currentTarget).get("label")));
        }}
      >
        <Field label={t("Bed or nickname")} name="label" maxLength={64} pattern="[^<>]*" />
        <Button type="submit" busy={save.isPending}>
          <Save aria-hidden className="size-4" /> {t("Save to my ward")}
        </Button>
      </form>
      {save.error && (
        <div className="mt-3">
          <ErrorNote error={save.error} />
        </div>
      )}
      <p role="status" className="mt-2 text-sm">
        {save.data && (
          <Link to={`/ward/${save.data.id}`} className="inline-flex min-h-11 items-center font-medium text-brand underline">
            {t("Saved. Open this patient")}
          </Link>
        )}
      </p>
    </Card>
  );
}
