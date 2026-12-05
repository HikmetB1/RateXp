import { ALL_FILTERS, fillFilters } from "./fillFilters";
import { dashboard } from "./loadDashboard";

/** The feedback or download DQL with the typed query in place of everything before its
 * {filters} slot, and every dropdown left on all: the typed query's records then get the
 * same transcript lookup, environment, sort, limit and columns as the dropdowns' ratings.
 * A query that returns no rating fields leaves those columns empty. */
export function fillTypedQuery(dql: string, typedQuery: string): string {
  const slot = dql.indexOf("{filters}");
  if (slot < 0) throw new Error("the DQL has no {filters} slot for a typed query");
  // The rest starts on a line of its own, so a // comment that ends the typed query
  // cannot swallow it.
  return fillFilters(`${typedQuery}\n${dql.slice(slot)}`, dashboard.filters.dql, ALL_FILTERS);
}
