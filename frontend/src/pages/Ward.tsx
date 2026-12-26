/** The saved patients, highest risk first. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Link } from "react-router";
import { Badge, Button, Card, Empty, ErrorNote, Loading, PageHeader, Table } from "../components/ui";
import { WardRecordCard } from "../components/WardRecordCard";
import * as api from "../lib/api";
import { chance, dateTime, whole } from "../lib/format";
import type { Patient } from "../lib/types";
import { t } from "../i18n";

export const nameOf = (patient: Patient) => patient.label || t("Patient {id}", { id: whole(patient.id) });

export default function Ward() {
  const ward = useQuery({ queryKey: ["patients"], queryFn: () => api.get<{ items: Patient[]; total: number }>("/patients?limit=200"), refetchInterval: 60_000 });
  const exporting = useMutation({ mutationFn: () => api.download("/patients/export.csv", "ward.csv") });
  const items = ward.data?.items ?? [];
  return (
    <>
      <PageHeader
        title={t("My ward")}
        subtitle={ward.data && t("{count} patients, highest risk first", { count: whole(ward.data.total) })}
        actions={
          items.length > 0 && (
            <Button busy={exporting.isPending} onClick={() => exporting.mutate()}>
              <Download aria-hidden className="size-4" /> {t("Export CSV")}
            </Button>
          )
        }
      />
      {exporting.error && <ErrorNote error={exporting.error} />}
      {ward.error && <ErrorNote error={ward.error} onRetry={() => void ward.refetch()} />}
      {ward.isPending && <Loading />}
      {ward.data && !items.length && (
        <Card>
          <Empty title={t("No patients yet")}>
            <Link to="/" className="inline-flex min-h-11 items-center font-medium text-brand underline">
              {t("Watch a patient")}
            </Link>
          </Empty>
        </Card>
      )}
      {items.length > 0 && (
        <Card>
          <Table caption={t("My ward")} head={[t("Patient"), t("Sepsis risk"), t("Alarm"), "NEWS2", t("Last updated")]}>
            {items.map((patient) => (
              <tr key={patient.id}>
                <td>
                  <Link to={`/ward/${patient.id}`} className="inline-flex min-h-11 min-w-11 items-center font-medium wrap-anywhere text-brand underline">
                    {nameOf(patient)}
                  </Link>
                </td>
                <td>{patient.risk === null ? t("Too little measured") : chance(patient.risk)}</td>
                <td>
                  {patient.alarm ? (
                    patient.seen ? <Badge tone="warn">{t("Answered")}</Badge> : <Badge tone="danger">{t("Ringing")}</Badge>
                  ) : (
                    <Badge tone="neutral">{t("Quiet")}</Badge>
                  )}
                </td>
                <td>{whole(patient.news2)}</td>
                <td className="whitespace-nowrap">{dateTime(patient.updated_at)}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {items.length > 0 && (
        <div className="mt-4">
          <WardRecordCard />
        </div>
      )}
    </>
  );
}
