// The error the query client throws for a refused query (ErrorEnvelopeError of
// @dynatrace-sdk/client-query), read by its shape: importing the client and its own guard
// fails under vitest.
interface RefusedQuery extends Error {
  isErrorEnvelopeError: true;
  body: { error: { message: string; details?: { errorType?: string; errorMessage?: string } } };
}

const isRefusedQuery = (error: unknown): error is RefusedQuery =>
  error instanceof Error && (error as Partial<RefusedQuery>).isErrorEnvelopeError === true;

export interface QueryError {
  message: string;
  // The query read a field that its records lack, as a typed query that summarizes the
  // ratings does: the table's transcript lookup reads ratexp.request_id.
  missingField: boolean;
}

/** Dynatrace's own short message for a failed query, without the full query text, the
 * arguments and the ids that the error's message carries. */
export function readQueryError(error: unknown): QueryError {
  if (isRefusedQuery(error)) {
    const details = error.body.error.details;
    return {
      message: details?.errorMessage ?? error.body.error.message,
      missingField: details?.errorType?.endsWith("FIELD_DOES_NOT_EXIST") ?? false,
    };
  }
  return { message: error instanceof Error ? error.message : String(error), missingField: false };
}
