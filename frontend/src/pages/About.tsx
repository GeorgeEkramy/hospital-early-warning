/** How good the two models measured, and where they should not be trusted. */
import { Card, ErrorNote, Loading, PageHeader, Stat, Table, Warning } from "../components/ui";
import { chance, decimal, percent, whole } from "../lib/format";
import type { Group } from "../lib/types";
import { msg, t } from "../i18n";
import { useModels } from "./Alarms";

const GROUPS: Record<string, string> = {
  women: msg("Women"),
  men: msg("Men"),
  "age under 45": msg("Age under 45"),
  "age 45-64": msg("Age 45 to 64"),
  "age 65 and over": msg("Age 65 and over"),
  "hospital A": msg("Hospital A"),
  "hospital B": msg("Hospital B"),
  Caucasian: msg("Recorded as White"),
  AfricanAmerican: msg("Recorded as Black"),
  Hispanic: msg("Recorded as Hispanic"),
  Asian: msg("Recorded as Asian"),
  Other: msg("Recorded as another group"),
  "not recorded": msg("Group not recorded"),
};

function Groups({ groups }: { groups: Group[] }) {
  return (
    <Table caption={t("Inside each group")} head={[t("Group"), t("Cases"), t("Ranking score (AUC)"), t("Estimated"), t("Happened")]}>
      {groups.map((g) => (
        <tr key={g.group}>
          <td>{GROUPS[g.group] ? t(GROUPS[g.group]!) : g.group}</td>
          <td>{percent(g.rate, 1)}</td>
          <td>{decimal(g.auc)}</td>
          <td>{chance(g.said)}</td>
          <td>{chance(g.rate)}</td>
        </tr>
      ))}
    </Table>
  );
}

export default function About() {
  const models = useModels();
  if (models.error) return <ErrorNote error={models.error} onRetry={() => void models.refetch()} />;
  if (!models.data) return <Loading />;
  const { sepsis, readmission } = models.data;
  return (
    <>
      <PageHeader title={t("How good is it")} subtitle={t("Measured on patients the models never saw while learning.")} />
      <div className="space-y-4">
        <Warning>{t("This is a research demonstration. It is not a medical device and must not guide the care of a real patient.")}</Warning>
        {sepsis && (
          <>
            <h2 className="text-lg font-semibold">{t("Sepsis warning")}</h2>
            <div className="grid gap-3 sm:grid-cols-3">
              <Stat label={t("Ranking score (AUC)")} value={decimal(sepsis.auc)} note={t("1 is perfect, 0.5 is guessing. NEWS2 scores {score}.", { score: decimal(sepsis.news2.auc) })} />
              <Stat label={t("Patients learnt from")} value={whole(sepsis.patients)} note={t("{count} of them developed sepsis", { count: whole(sepsis.septic_patients) })} />
              <Stat label={t("Hours of observations")} value={whole(sepsis.hours)} />
            </div>
            <p className="text-sm text-ink-soft">
              {t("Part of the score comes from how long the patient has been in the unit: leaving that out lowers it from {full} to {without}.", {
                full: decimal(sepsis.ablation.all_inputs.auc),
                without: decimal(sepsis.ablation.without_hours_in_unit.auc),
              })}
            </p>
            <Card title={t("In a hospital it never saw")} hint={t("Each model learnt from one hospital only and was tested on the other.")}>
              <Table caption={t("In a hospital it never saw")} head={[t("Tested in"), t("Rule"), t("Ranking score (AUC)"), t("Found in time"), t("False alarms a day")]}>
                {sepsis.external.flatMap((e) => [
                  <tr key={`${e.tested_on}-model`}>
                    <td>{t(GROUPS[`hospital ${e.tested_on}`]!)}</td>
                    <td>{t("This model")}</td>
                    <td>{decimal(e.elsewhere.auc)}</td>
                    <td>{percent(e.elsewhere.sensitivity)}</td>
                    <td>{decimal(e.elsewhere.false_alarms_per_patient_day)}</td>
                  </tr>,
                  <tr key={`${e.tested_on}-news2`}>
                    <td>{t(GROUPS[`hospital ${e.tested_on}`]!)}</td>
                    <td>{t("NEWS2 of 5 or more")}</td>
                    <td>{decimal(e.news2_elsewhere.auc)}</td>
                    <td>{percent(e.news2_elsewhere.sensitivity)}</td>
                    <td>{decimal(e.news2_elsewhere.false_alarms_per_patient_day)}</td>
                  </tr>,
                ])}
              </Table>
              <p className="mt-3 text-sm text-ink-soft">{t("The same alarm setting rings more often in one hospital than in another. A ward should check its own alarm rate before trusting one.")}</p>
            </Card>
            <Card title={t("Inside each group")}>
              <Groups groups={sepsis.groups} />
            </Card>
          </>
        )}
        {readmission && (
          <>
            <h2 className="text-lg font-semibold">{t("Return within 30 days")}</h2>
            <div className="grid gap-3 sm:grid-cols-3">
              <Stat label={t("Ranking score (AUC)")} value={decimal(readmission.auc)} note={t("A score added up by hand gets {score}.", { score: decimal(readmission.simple_score.auc) })} />
              <Stat label={t("The tenth ranked highest")} value={percent(readmission.top_tenth.returned)} note={t("came back, holding {share} of all returns", { share: percent(readmission.top_tenth.share_of_all) })} />
              <Stat label={t("Hospital stays learnt from")} value={whole(readmission.stays)} />
            </div>
            <Warning>{t("Coming back to hospital is hard to foresee: most of the reasons are not in a discharge record. Use it to order a follow-up list, not to decide about one person.")}</Warning>
            <Card title={t("Inside each group")}>
              <Groups groups={readmission.groups} />
            </Card>
          </>
        )}
      </div>
    </>
  );
}
