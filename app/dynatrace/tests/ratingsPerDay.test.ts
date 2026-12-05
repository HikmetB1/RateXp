import { expect, it } from "vitest";
import { anyRated, ratingsPerDay } from "../ui/app/dashboard/ratingsPerDay";

// makeTimeseries over three days, as DQL hands it back: the interval in nanoseconds as a
// string, a count per day, zero on a day nobody rated.
const THREE_DAYS = {
  timeframe: { start: "2026-10-01T00:00:00.000000000Z", end: "2026-10-04T00:00:00.000000000Z" },
  interval: "86400000000000",
  good: [3, 0, 2],
  bad: [1, 0, 0],
};

it("draws a datapoint per day of the timeframe, a day wide", () => {
  const [good, bad] = ratingsPerDay([THREE_DAYS]);
  expect(good.name).toBe("good");
  expect(good.datapoints.map((d) => d.value)).toEqual([3, 0, 2]);
  expect(bad.datapoints.map((d) => d.value)).toEqual([1, 0, 0]);
  expect(good.datapoints[1].start.toISOString()).toBe("2026-10-02T00:00:00.000Z");
  expect(good.datapoints[1].end.toISOString()).toBe("2026-10-03T00:00:00.000Z");
  expect(anyRated([good, bad])).toBe(true);
});

it("draws no datapoints without the series", () => {
  expect(ratingsPerDay([]).map((s) => s.datapoints)).toEqual([[], []]);
});

it("counts a timeframe of zeros as nobody rated", () => {
  const zeros = { ...THREE_DAYS, good: [0, 0, 0], bad: [0, 0, 0] };
  expect(anyRated(ratingsPerDay([zeros]))).toBe(false);
});
