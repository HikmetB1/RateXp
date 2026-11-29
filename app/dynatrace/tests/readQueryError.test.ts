import { describe, expect, it } from "vitest";
import { readQueryError } from "../ui/app/dashboard/readQueryError";

// An error as the query client throws it for a refused query: the full text in its message,
// the parts in its body.
function refusedQuery(errorType: string, errorMessage: string): Error {
  return Object.assign(new Error(`${errorType}. exceptionType: "DQL-...". queryString: "fetch logs | ..."`), {
    isApiClientError: true,
    isClientRequestError: true,
    isErrorEnvelopeError: true,
    body: { error: { code: 400, message: errorType, details: { errorType, errorMessage } } },
  });
}

describe("readQueryError", () => {
  it("keeps only Dynatrace's short message, without the query text", () => {
    const error = readQueryError(refusedQuery("PARSE_ERROR", "'transcript' isn't allowed here."));
    expect(error).toEqual({ message: "'transcript' isn't allowed here.", missingField: false });
  });

  it("marks a query that reads a field its records lack, as a summarized typed query does", () => {
    const error = readQueryError(
      refusedQuery("JOIN_SOURCE_FIELD_DOES_NOT_EXIST", "In the source, there is no field ratexp.request_id."),
    );
    expect(error.missingField).toBe(true);
    expect(error.message).toBe("In the source, there is no field ratexp.request_id.");
  });

  it("falls back to the message of any other error", () => {
    expect(readQueryError(new Error("the query ended FAILED"))).toEqual({
      message: "the query ended FAILED",
      missingField: false,
    });
  });
});
