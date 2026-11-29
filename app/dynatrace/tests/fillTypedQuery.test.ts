import { describe, expect, it } from "vitest";
import { ALL_FILTERS, fillFilters } from "../ui/app/dashboard/fillFilters";
import { fillTypedQuery } from "../ui/app/dashboard/fillTypedQuery";
import { dashboard, FILTER_KEYS } from "../ui/app/dashboard/loadDashboard";

const feedback = dashboard.panels.find((p) => p.id === "feedback")!.dql;
const TYPED = 'fetch logs | filter ratexp.record_type == "feedback" and ratexp.agent == "cursor"';
const VARIABLE_LEFT = new RegExp(`\\$(${FILTER_KEYS.join("|")})\\b`);

describe("fillTypedQuery", () => {
  it("runs the typed query in place of the records the feedback panel fetches", () => {
    const dql = fillTypedQuery(feedback, TYPED);
    expect(dql.startsWith(`${TYPED}\n| lookup [`)).toBe(true);
    expect(dql).not.toContain('fetch logs | filter ratexp.record_type == "feedback" | lookup');
  });

  it("keeps the panel's columns, sort and limit, with every dropdown on all", () => {
    const dql = fillTypedQuery(feedback, TYPED);
    const rest = fillFilters(feedback, dashboard.filters.dql, ALL_FILTERS);
    expect(dql.endsWith(rest.slice(rest.indexOf("| lookup [")))).toBe(true);
    expect(dql).not.toMatch(VARIABLE_LEFT);
    expect(dql).toContain("Comment=ratexp.comment, request_id=transcript.request_id");
  });

  it("starts the rest on a new line, so a comment at the end of the typed query ends there", () => {
    expect(fillTypedQuery(feedback, `${TYPED} // cursor only`)).toContain("// cursor only\n| lookup [");
  });

  it("gives the download the typed query's ratings, up to its own limit", () => {
    const dql = fillTypedQuery(dashboard.download.dql, TYPED);
    expect(dql.startsWith(`${TYPED}\n`)).toBe(true);
    expect(dql).toMatch(/\| limit \d+ \| fields created_at=timestamp/);
  });

  it("refuses DQL without a {filters} slot", () => {
    expect(() => fillTypedQuery("fetch logs | limit 1", TYPED)).toThrow("{filters}");
  });
});
