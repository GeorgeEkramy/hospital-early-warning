/** Observations from a spreadsheet export: a row per hour, a column per thing measured. */
import { msg } from "../i18n";
import { AppError } from "./errors";
import type { HourIn, Signal } from "./types";

const HOUR_NAMES = ["hour", "iculos", "hours"];
export const MOST_HOURS = 336;

const tidy = (name: string) => name.toLowerCase().replace(/[^a-z0-9]/g, "");

/** Accepts commas, semicolons, tabs or the bars of the PhysioNet files; unknown columns are ignored. */
export function readSheet(text: string, signals: Signal[]): HourIn[] {
  const lines = text.split(/\r?\n/).filter((line) => line.trim());
  if (lines.length < 2) throw new AppError(msg("The file needs a row of column names and at least one row of numbers."), {}, 0);
  const separator = ["\t", "|", ";", ","].find((mark) => lines[0]!.includes(mark)) ?? ",";
  const known = new Map(signals.flatMap((s) => [[tidy(s.key), s], [tidy(s.label), s]] as const));
  const header = lines[0]!.split(separator).map(tidy);
  const columns = header.map((name) => known.get(name));
  const flags = header.map((name) => (name === "confused" || name === "oxygen" ? name : null));
  if (!columns.some(Boolean)) throw new AppError(msg("No column is named after a vital sign or a laboratory test this app reads."), {}, 0);
  const hourColumn = header.findIndex((name) => HOUR_NAMES.includes(name));

  const hours = lines.slice(1).map((line, row) => {
    const cells = line.split(separator).map((cell) => cell.trim());
    const values: Record<string, number> = {};
    columns.forEach((signal, i) => {
      const cell = cells[i];
      if (!signal || !cell || /^(nan|na|-)$/i.test(cell)) return;
      // A semicolon file usually writes a decimal comma.
      const number = Number(separator === "," ? cell : cell.replace(",", "."));
      if (!Number.isFinite(number) || number < signal.low || number > signal.high) {
        throw new AppError(msg("Row {row}: {value} is not a possible value of {name}."), { row: row + 2, value: cell, name: signal.label }, 0);
      }
      values[signal.key] = number;
    });
    const asked: Pick<HourIn, "confused" | "oxygen"> = {};
    flags.forEach((flag, i) => {
      const cell = cells[i]?.toLowerCase();
      if (!flag || !cell || /^(nan|na|-)$/.test(cell)) return;
      if (!/^(yes|no|true|false|1|0)$/.test(cell)) throw new AppError(msg("Row {row}: {value} should be yes or no."), { row: row + 2, value: cells[i]! }, 0);
      asked[flag] = /^(yes|true|1)$/.test(cell);
    });
    const hour = hourColumn < 0 ? row + 1 : Number(cells[hourColumn]);
    if (!Number.isInteger(hour) || hour < 0 || hour > 1000) throw new AppError(msg("Row {row}: the hour must be a whole number from 0 to 1000."), { row: row + 2 }, 0);
    return { hour, values, ...asked };
  });
  if (hours.length > MOST_HOURS) throw new AppError(msg("A stay can hold at most {limit} hours."), { limit: MOST_HOURS }, 0);
  if (hours.some((h, i) => i > 0 && h.hour <= hours[i - 1]!.hour)) throw new AppError(msg("List the hours in order, each one once."), {}, 0);
  return hours;
}
