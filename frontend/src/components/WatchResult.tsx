/** What a ward needs from a stay: is it ringing, how the risk moved, and what moved it. */
import { BellRing, TrendingDown, TrendingUp } from "lucide-react";
import { chance, decimal, whole } from "../lib/format";
import type { Watch } from "../lib/types";
import { inputName, RESPONSES } from "../lib/words";
import { t } from "../i18n";
import { SeriesChart } from "./SeriesChart";
import { Badge, Card, Stat, Table, Warning } from "./ui";

export function WatchResult({ watch }: { watch: Watch }) {
  if (!watch.enough) {
    return (
      <Warning>
        {t("Too little was measured to say anything. Record at least three kinds of vital sign. Only {count} so far.", { count: whole(watch.vitals_seen) })}
      </Warning>
    );
  }
  const now = watch.hours.at(-1)!;
  const rings = watch.hours.filter((h) => h.alarm);
  const above = now.risk >= watch.threshold;
  return (
    <div className="space-y-4">
      <div role="status" className="grid gap-3 sm:grid-cols-3">
        <Stat
          label={t("Sepsis within 6 hours, hour {hour}", { hour: whole(now.hour) })}
          value={chance(now.risk)}
          note={
            <>
              {above ? <Badge tone="danger">{t("Review this patient now")}</Badge> : <Badge tone="neutral">{t("Below the alarm setting")}</Badge>}
              <span className="mt-1 block">{t("Usual for any hour: {level}", { level: chance(watch.usual) })}</span>
            </>
          }
        />
        <Stat label={t("Alarms so far")} value={whole(rings.length)} note={rings.length ? t("Last at hour {hour}", { hour: whole(rings.at(-1)!.hour) }) : t("None")} />
        <Stat
          label={watch.consciousness ? t("NEWS2 score") : t("NEWS2 score, without consciousness")}
          value={whole(now.news2)}
          note={
            <>
              <span className="block font-medium text-ink">{t(RESPONSES[now.response])}</span>
              <span className="mt-1 block">{t("Response levels from the Royal College of Physicians, NEWS2 (2017).")}</span>
            </>
          }
        />
      </div>
      <Card title={t("Risk hour by hour")} hint={t("Large dots are alarms. After one, the same patient does not ring again for 8 hours.")}>
        <SeriesChart
          x={watch.hours.map((h) => h.hour)}
          y={watch.hours.map((h) => h.risk)}
          xLabel={t("Hour")}
          yFormat={chance}
          marks={rings.map((h) => ({ x: h.hour, y: h.risk }))}
          levels={[{ value: watch.threshold, label: t("Dashed line: the alarm setting, {level}.", { level: chance(watch.threshold) }) }]}
          summary={t("Highest estimate {level}, at hour {hour}.", {
            level: chance(Math.max(...watch.hours.map((h) => h.risk))),
            hour: whole(watch.hours.reduce((a, b) => (b.risk > a.risk ? b : a)).hour),
          })}
        />
      </Card>
      <Card title={t("What moved the latest estimate")}>
        <ul className="space-y-2 text-sm">
          {watch.reasons.map(([input, moved]) => (
            <li key={input} className="flex items-center gap-2">
              {moved > 0 ? <TrendingUp aria-hidden className="size-4 shrink-0 text-danger" /> : <TrendingDown aria-hidden className="size-4 shrink-0 text-ok" />}
              <span className="min-w-0 flex-1 wrap-anywhere">{inputName(input)}</span>
              <span className="text-ink-soft">{moved > 0 ? t("raises it") : t("lowers it")}</span>
            </li>
          ))}
        </ul>
      </Card>
      <details className="rounded-xl border border-line bg-surface p-4">
        <summary className="flex min-h-11 cursor-pointer items-center text-sm font-medium">{t("All hours as a table")}</summary>
        <Table caption={t("All hours as a table")} head={[t("Hour"), t("Risk"), "NEWS2", t("Alarm")]}>
          {watch.hours.map((h) => (
            <tr key={h.hour}>
              <td>{whole(h.hour)}</td>
              <td>{chance(h.risk)}</td>
              <td>{decimal(h.news2, 0)}</td>
              <td>{h.alarm ? <BellRing role="img" aria-label={t("Alarm")} className="size-4 text-danger" /> : "–"}</td>
            </tr>
          ))}
        </Table>
      </details>
    </div>
  );
}
