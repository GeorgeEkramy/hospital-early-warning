/** The bedside chart: a row per thing measured, a column per hour. Empty cells are allowed. */
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { whole } from "../lib/format";
import type { HourIn, Signal } from "../lib/types";
import { ASKED, signalName } from "../lib/words";
import { t } from "../i18n";
import { Button, cx } from "./ui";

interface Props {
  signals: Signal[];
  hours: HourIn[];
  onChange: (hours: HourIn[]) => void;
}

const SHOWN = 8; // hours on screen; earlier ones are kept and still counted

export function ObservationSheet({ signals, hours, onChange }: Props) {
  const measured = new Set(hours.flatMap((h) => Object.keys(h.values)));
  const [labs, setLabs] = useState(false);
  const rows = signals.filter((s) => s.vital || labs || measured.has(s.key));
  const first = Math.max(hours.length - SHOWN, 0);
  const shown = hours.slice(first);

  function set(index: number, key: string, text: string) {
    const values = { ...hours[index]!.values };
    if (text === "") delete values[key];
    else values[key] = Number(text);
    onChange(hours.map((h, i) => (i === index ? { ...h, values } : h)));
  }

  function answer(index: number, key: "confused" | "oxygen", text: string) {
    onChange(hours.map((h, i) => (i === index ? { ...h, [key]: text === "" ? undefined : text === "yes" } : h)));
  }

  const next = () => onChange([...hours, { hour: (hours.at(-1)?.hour ?? 0) + 1, values: {} }]);

  return (
    <div className="space-y-3">
      {first > 0 && <p className="text-sm text-ink-soft">{t("Showing the last {count} hours. {earlier} earlier hours are counted too.", { count: whole(SHOWN), earlier: whole(first) })}</p>}
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={t("Observations")}>
        <table className="text-sm">
          <caption className="sr-only">{t("Observations")}</caption>
          <thead>
            <tr>
              <th scope="col" className="sticky start-0 z-10 bg-surface px-2 py-1 text-start font-medium">
                {t("Hour")}
              </th>
              {shown.map((h) => (
                <th key={h.hour} scope="col" className="px-1 py-1 text-center font-medium">
                  {whole(h.hour)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((signal) => (
              <tr key={signal.key}>
                <th scope="row" className="sticky start-0 z-10 bg-surface px-2 py-1 text-start font-normal">
                  <span className="block max-w-40 wrap-anywhere sm:max-w-none">{signalName(signal.key)}</span>
                  {signal.unit && <span dir="ltr" className="block text-xs text-ink-soft">{signal.unit}</span>}
                </th>
                {shown.map((h, i) => (
                  <td key={h.hour} className="p-1">
                    <input
                      type="number"
                      inputMode="decimal"
                      step="any"
                      min={signal.low}
                      max={signal.high}
                      aria-label={t("{name}, hour {hour}", { name: signalName(signal.key), hour: whole(h.hour) })}
                      value={h.values[signal.key] ?? ""}
                      onChange={(event) => set(first + i, signal.key, event.target.value)}
                      className={cx("tabular min-h-11 w-20 rounded-lg border border-line bg-surface px-2 text-base sm:text-sm")}
                    />
                  </td>
                ))}
              </tr>
            ))}
            {ASKED.map(([key, name]) => (
              <tr key={key}>
                <th scope="row" className="sticky start-0 z-10 bg-surface px-2 py-1 text-start font-normal">
                  <span className="block max-w-40 wrap-anywhere sm:max-w-none">{t(name)}</span>
                </th>
                {shown.map((h, i) => (
                  <td key={h.hour} className="p-1">
                    <select
                      aria-label={t("{name}, hour {hour}", { name: t(name), hour: whole(h.hour) })}
                      value={h[key] === undefined ? "" : h[key] ? "yes" : "no"}
                      onChange={(event) => answer(first + i, key, event.target.value)}
                      className="min-h-11 w-20 rounded-lg border border-line bg-surface px-1 text-base sm:text-sm"
                    >
                      <option value="">–</option>
                      <option value="no">{t("No")}</option>
                      <option value="yes">{t("Yes")}</option>
                    </select>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button onClick={next} disabled={(hours.at(-1)?.hour ?? 0) >= 1000 || hours.length >= 336}>
          <Plus aria-hidden className="size-4" /> {t("Add an hour")}
        </Button>
        <Button onClick={() => onChange(hours.slice(0, -1))} disabled={hours.length < 2}>
          <Trash2 aria-hidden className="size-4" /> {t("Remove the last hour")}
        </Button>
        <Button aria-pressed={labs} onClick={() => setLabs(!labs)}>
          {labs ? t("Hide laboratory results") : t("Add laboratory results")}
        </Button>
      </div>
    </div>
  );
}
