/** An SBAR handover written from what is on screen. It is put together in the browser and sent nowhere. */
import { ClipboardCopy, Printer } from "lucide-react";
import { useState } from "react";
import { createPortal, flushSync } from "react-dom";
import { chance, dateTime, listOf, whole } from "../lib/format";
import type { Answer, HourIn, Sex, Signal, Watch } from "../lib/types";
import { ASKED, DECISIONS, inputName, RESPONSES, signalName, STEPS } from "../lib/words";
import { t } from "../i18n";
import { Button, Card } from "./ui";

interface Props {
  name: string;
  age: number;
  sex: Sex;
  hours: HourIn[];
  signals: Signal[];
  watch: Watch;
  answer?: Answer;
}

/** The last value of everything that was ever measured, with the hour it was measured at. */
function latest(hours: HourIn[], signals: Signal[]): string[] {
  const last = (has: (h: HourIn) => boolean) => [...hours].reverse().find(has);
  const measured = signals.flatMap((s) => {
    const at = last((h) => s.key in h.values);
    return at ? [`${signalName(s.key)} ${at.values[s.key]} ${s.unit} (${t("hour {hour}", { hour: whole(at.hour) })})`] : [];
  });
  const asked = ASKED.flatMap(([key, name]) => {
    // A saved patient's unasked question comes back as null, which must not read as "No".
    const at = last((h) => h[key] != null);
    return at ? [`${t(name)}: ${at[key] ? t("Yes") : t("No")} (${t("hour {hour}", { hour: whole(at.hour) })})`] : [];
  });
  return [...measured, ...asked];
}

function note({ name, age, sex, hours, signals, watch, answer }: Props): [heading: string, lines: string[]][] {
  const now = watch.hours.at(-1)!;
  const rings = watch.hours.filter((h) => h.alarm);
  const done = answer ? (Object.keys(STEPS) as (keyof typeof STEPS)[]).filter((step) => step in answer.steps).map((step) => t(STEPS[step])) : [];
  return [
    [
      t("Situation"),
      [
        t("{name}, {age} years old, {sex}.", { name, age: whole(age), sex: sex === "male" ? t("Male") : t("Female") }),
        t("Estimated chance of sepsis within 6 hours: {risk} (usual for any hour: {usual}).", { risk: chance(now.risk), usual: chance(watch.usual) }),
        `NEWS2: ${whole(now.news2)}`,
      ],
    ],
    [t("Background"), [t("{hours} hours of observations recorded. Alarms: {count}.", { hours: whole(now.hour), count: whole(rings.length) })]],
    [
      t("Assessment"),
      [...latest(hours, signals), t("Moved the estimate most: {inputs}.", { inputs: listOf(watch.reasons.map(([input]) => inputName(input))) })],
    ],
    [
      t("Recommendation"),
      [
        t(RESPONSES[now.response]),
        answer ? `${t(DECISIONS[answer.decision])}: ${answer.by}, ${dateTime(answer.at)}.` : t("The alarm has not been answered."),
        ...done.map((step) => `✓ ${step}`),
      ],
    ],
  ];
}

export function HandoverNote(props: Props) {
  const [copied, setCopied] = useState<string>();
  const [open, setOpen] = useState(false);
  const [printing, setPrinting] = useState(false);
  if (!props.watch.enough) return null;
  const parts = open ? note(props) : [];
  const warning = t("Written by software from the recorded observations. Check it before you hand over.");

  async function copy() {
    const text = [...parts.flatMap(([heading, lines]) => [heading.toUpperCase(), ...lines, ""]), warning].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied(t("Copied."));
    } catch {
      setCopied(t("Copying is not allowed here. Select the text and copy it."));
    }
  }

  const body = (
    <>
      {parts.map(([heading, lines]) => (
        <section key={heading}>
          <h3 className="font-semibold">{heading}</h3>
          <ul>
            {lines.map((line) => (
              <li key={line} className="wrap-anywhere">
                {line}
              </li>
            ))}
          </ul>
        </section>
      ))}
      <p className="text-ink-soft">{warning}</p>
    </>
  );

  function print() {
    // The note goes straight under <body> while printing, where the print style shows it alone.
    flushSync(() => setPrinting(true));
    window.print();
    setPrinting(false);
  }

  return (
    <Card title={t("Handover note (SBAR)")} hint={t("Written here in your browser. Nothing is sent anywhere.")}>
      {!open && <Button onClick={() => setOpen(true)}>{t("Write the note")}</Button>}
      {open && (
        <div className="space-y-3">
          <div className="space-y-3 text-sm">{body}</div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => void copy()}>
              <ClipboardCopy aria-hidden className="size-4" /> {t("Copy")}
            </Button>
            <Button onClick={print}>
              <Printer aria-hidden className="size-4" /> {t("Print")}
            </Button>
          </div>
          <p role="status" className="text-sm">
            {copied}
          </p>
          {printing && createPortal(<div className="print-only space-y-3 p-6 text-sm">{body}</div>, document.body)}
        </div>
      )}
    </Card>
  );
}
