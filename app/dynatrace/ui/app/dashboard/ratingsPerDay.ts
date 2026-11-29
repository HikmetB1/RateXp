// The good_bad_over_time record - makeTimeseries' timeframe, its interval in nanoseconds
// and one count per interval in good and bad - as two series with a datapoint for every
// day of the timeframe, as the published dashboard and the web app's stacked bars draw it.

type Row = Record<string, unknown>;

// An index signature, so a DaySeries is a Strato Timeseries as it stands.
export interface DaySeries extends Record<string, unknown> {
  name: "good" | "bad";
  datapoints: { start: Date; end: Date; value: number }[];
}

const counts = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);

export function ratingsPerDay(rows: Row[]): DaySeries[] {
  const good: DaySeries = { name: "good", datapoints: [] };
  const bad: DaySeries = { name: "bad", datapoints: [] };
  const series = rows[0];
  const timeframe = series?.timeframe as { start?: unknown } | undefined;
  const start = Date.parse(String(timeframe?.start));
  // DQL hands back a duration as nanoseconds in a string.
  const step = Number(series?.interval) / 1e6;
  if (series && !Number.isNaN(start) && step > 0) {
    const bads = counts(series.bad);
    counts(series.good).forEach((value, i) => {
      const span = { start: new Date(start + i * step), end: new Date(start + (i + 1) * step) };
      good.datapoints.push({ ...span, value: Number(value) || 0 });
      bad.datapoints.push({ ...span, value: Number(bads[i]) || 0 });
    });
  }
  return [good, bad];
}

/** Whether any day of the series has a rating. */
export const anyRated = (series: DaySeries[]): boolean =>
  series.some((s) => s.datapoints.some((d) => d.value > 0));
