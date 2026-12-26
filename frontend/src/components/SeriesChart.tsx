/** One line over time or a number axis, with level lines. The facts it shows are also given in words. */
import { CartesianGrid, Line, LineChart, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { decimal } from "../lib/format";

interface Props {
  x: number[];
  y: number[];
  summary: string;
  xLabel: string;
  levels?: { value: number; label: string }[];
  xFormat?: (x: number) => string;
  /** Points to single out, each drawn as a larger dot. */
  marks?: { x: number; y: number }[];
  yFormat?: (y: number) => string;
}

export function SeriesChart({ x, y, summary, xLabel, levels = [], xFormat = (v) => decimal(v, 0), marks = [], yFormat = (v) => decimal(v, 3) }: Props) {
  const data = x.map((at, i) => ({ at, value: y[i] }));
  return (
    <figure>
      {/* Numbers run left to right in every language. */}
      <div dir="ltr" className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 16, right: 8, bottom: 0, left: 0 }} accessibilityLayer>
            <CartesianGrid stroke="var(--line)" vertical={false} />
            <XAxis dataKey="at" type="number" domain={["dataMin", "dataMax"]} tickFormatter={xFormat} minTickGap={24} stroke="var(--ink-soft)" fontSize={12} />
            <YAxis width={44} domain={["auto", "auto"]} tickFormatter={yFormat} stroke="var(--ink-soft)" fontSize={12} />
            <Tooltip
              formatter={(v) => [yFormat(Number(v)), ""]}
              labelFormatter={(v) => `${xLabel}: ${xFormat(Number(v))}`}
              separator=""
              itemStyle={{ color: "var(--ink)" }}
              contentStyle={{ background: "var(--surface)", borderColor: "var(--line)", borderRadius: 8 }}
            />
            {levels.map((level) => (
              <ReferenceLine key={level.label} y={level.value} stroke="var(--series-mark)" strokeDasharray="4 4" ifOverflow="extendDomain" />
            ))}
            <Line dataKey="value" stroke="var(--series-line)" strokeWidth={2} dot={x.length < 30} isAnimationActive={false} />
            {marks.map((mark) => (
              <ReferenceDot key={mark.x} x={mark.x} y={mark.y} r={6} fill="var(--series-mark)" stroke="var(--surface)" strokeWidth={2} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-2 text-sm text-ink-soft">
        {summary}
        {levels.map((level) => (
          <span key={level.label} className="block">
            {level.label}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}
