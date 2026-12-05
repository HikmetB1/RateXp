import React, { useState } from "react";
import { Button } from "@dynatrace/strato-components/buttons";
import { MessageContainer } from "@dynatrace/strato-components/content";
import { DQLEditor } from "@dynatrace/strato-components/editors";
import { Flex } from "@dynatrace/strato-components/layouts";
import { Code, Heading } from "@dynatrace/strato-components/typography";
import { DownloadIcon } from "@dynatrace/strato-icons";
import { downloadRows, TRANSCRIPT_RESULT_MEGABYTES, transcriptQueries } from "../dashboard/buildDownload";
import { fillFilters, type Filters } from "../dashboard/fillFilters";
import { fillTypedQuery } from "../dashboard/fillTypedQuery";
import { dashboard } from "../dashboard/loadDashboard";
import { readQueryError, type QueryError } from "../dashboard/readQueryError";
import { runDql, type QueryTimeframe } from "../dashboard/runDql";
import { Muted } from "./Panel";

// The web app's DQL example, so both apps teach the same query.
const EXAMPLE = 'fetch logs | filter ratexp.record_type == "feedback" and ratexp.skill_name == "..."';

interface FeedbackQueryProps {
  applied: string | null; // the query the table shows, or null for the dropdowns' ratings
  onApply: (query: string | null) => void;
  filters: Filters;
  timeframe: QueryTimeframe;
}

/** The Feedback table's DQL box, as the web app's Query & table view has it: an applied
 * query fills the table in place of the dropdowns, over the picked timeframe, and Download
 * trajectories saves the ratings of the last query applied - or, with none, the dropdowns'
 * ratings - each with its conversation, in the web app's shape (see buildDownload.ts). */
export const FeedbackQuery = ({ applied, onApply, filters, timeframe }: FeedbackQueryProps) => {
  const [typed, setTyped] = useState("");
  // The editor underlines a mistake in the typed query, such as an open quote.
  const [hasMistake, setHasMistake] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<QueryError | null>(null);

  const clear = () => {
    setTyped("");
    onApply(null);
  };

  const download = async () => {
    setDownloading(true);
    setDownloadError(null);
    try {
      const ratingsDql =
        applied === null
          ? fillFilters(dashboard.download.dql, dashboard.filters.dql, filters)
          : fillTypedQuery(dashboard.download.dql, applied);
      const ratings = await runDql(ratingsDql, timeframe);
      const ids = ratings.map((r) => r.request_id).filter((id): id is string => typeof id === "string");
      const transcripts = (
        await Promise.all(
          transcriptQueries(ids).map((q) => runDql(q, timeframe, TRANSCRIPT_RESULT_MEGABYTES)),
        )
      ).flat();
      saveJson(downloadRows(ratings, transcripts), "ratexp-feedback.json");
    } catch (e) {
      setDownloadError(readQueryError(e));
    } finally {
      setDownloading(false);
    }
  };

  return (
    <Flex flexDirection="column" gap={8}>
      <Heading level={6}>Filter feedback with DQL</Heading>
      <Muted>
        A DQL query that fills the table below in place of the filters on top, over the picked
        timeframe. Query one skill, agent or eval, for example <Code>{EXAMPLE}</Code> (
        <Code>skill_name</Code> can be replaced by <Code>agent</Code> or <Code>eval_name</Code>),
        then Download trajectories to save its ratings.
      </Muted>
      <DQLEditor
        value={typed}
        onChange={setTyped}
        onValidityChange={(problems) => setHasMistake(problems.some((p) => p.severity === "error"))}
        placeholder={EXAMPLE}
        lineWrap
      />
      <Flex gap={8} alignItems="center" flexWrap="wrap">
        <Button
          variant="emphasized"
          onClick={() => onApply(typed.trim())}
          disabled={!typed.trim() || hasMistake}
        >
          Apply filter
        </Button>
        <Button onClick={clear} disabled={applied === null && !typed}>
          Clear
        </Button>
        <Button onClick={() => void download()} loading={downloading}>
          <Button.Prefix>
            <DownloadIcon />
          </Button.Prefix>
          Download trajectories
        </Button>
      </Flex>
      {downloadError && <QueryErrorMessage error={downloadError} />}
    </Flex>
  );
};

/** A failed query's short message. When the query read a field its records lack - a typed
 * query that summarizes the ratings - a hint comes first: the table and the download take
 * ratings, so the query must return feedback records. */
export const QueryErrorMessage = ({ error }: { error: QueryError }) =>
  error.missingField ? (
    <MessageContainer variant="critical">
      <MessageContainer.Title>
        The table shows ratings, so the query must return feedback records, for example{" "}
        <Code>{EXAMPLE}</Code>.
      </MessageContainer.Title>
      <MessageContainer.Description>Dynatrace: {error.message}</MessageContainer.Description>
    </MessageContainer>
  ) : (
    <MessageContainer variant="critical">{error.message}</MessageContainer>
  );

function saveJson(rows: unknown, fileName: string) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(rows, null, 2)], { type: "application/json;charset=utf-8" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  a.click();
  URL.revokeObjectURL(url);
}
