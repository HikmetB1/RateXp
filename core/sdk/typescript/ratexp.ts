/**
 * RateXp SDK: qualify your agent with human evals, asked where the run happened.
 *
 * Install it with npm, or put @ratexp/ratexp in package.json:
 *
 *     npm install @ratexp/ratexp
 *
 * Or download this one file from your RateXp core, with the address of that core inside:
 *
 *     curl -fsSL https://ratexp-core.azurewebsites.net/sdk/typescript/ratexp.ts -o ratexp.ts
 *
 * At the end of a run, your agent posts the rating question where the person is (the chat,
 * the pull request, the Jira ticket). The person answers any of the evals in their own words.
 * Then your agent sends the reply to RateXp, with the chat history:
 *
 *     import { RateXp } from "@ratexp/ratexp"; // or "./ratexp" for the downloaded file
 *
 *     const rx = new RateXp({ agent: "pr-review-agent" });
 *     await postComment(await rx.ratingQuestion()); // every eval of core, or ratingQuestion([...])
 *     // ... the person replies, for example "satisfied yes, store, great review"
 *     const rating = await rx.sendReply(replyText, { sessionId: "pr-42", messages });
 *     if (rating === null) {
 *       // the reply answers no eval: handle the reply as usual
 *     }
 *
 * The SDK talks to the hosted core, or to the core in the RATEXP_URL environment variable, or
 * to the coreUrl you give RateXp. Node.js 20 or later (or any runtime with fetch), no
 * dependencies. The guide: https://ratexp-core.azurewebsites.net/guide/docs/sdk/
 */

// The core to talk to when neither coreUrl nor RATEXP_URL names one: the hosted core. A
// download from a core holds that core's address here instead.
export const CORE_URL: string = "https://ratexp-core.azurewebsites.net";

/**
 * The ratings in a person's reply. answers maps each eval that the person answered to true for
 * its good answer (for example True) and false for its bad one; store is true when the person
 * allowed RateXp to store the run's messages; comment is the whole reply.
 */
export interface Rating {
  answers: Record<string, boolean>;
  store: boolean;
  comment: string;
}

/** One eval of core: its question, and the label and meaning of each answer. */
export interface Eval {
  name: string;
  question: string;
  good_label: string;
  good_description: string;
  bad_label: string;
  bad_description: string;
}

/** The evals of core, and the one it asks when nobody names an eval. */
export interface EvalList {
  default_eval: string;
  evals: Eval[];
}

/** RateXp core did not take a request. status is core's HTTP status, or 0 when core did not answer. */
export class RateXpError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(`RateXp core answered ${status}: ${detail}`);
    this.name = "RateXpError";
    this.status = status;
    this.detail = detail;
  }
}

/** What the ratings are about: the run, and optionally its messages and skill. */
export interface RunOptions {
  sessionId: string;
  messages?: unknown[];
  skillName?: string;
}

/** Asks for and sends the ratings of one agent, named by `agent` on the dashboard. */
export class RateXp {
  readonly agent: string;
  readonly coreUrl: string;
  readonly timeoutMs: number;

  constructor(options: { agent: string; coreUrl?: string; timeoutMs?: number }) {
    this.agent = options.agent;
    this.coreUrl = (options.coreUrl || environmentCoreUrl() || CORE_URL).replace(/\/+$/, "");
    this.timeoutMs = options.timeoutMs ?? 30_000;
  }

  /** The evals of core, each with its question and the label and meaning of each answer. One HTTP call. */
  async evals(): Promise<EvalList> {
    return this.call("GET", "/evals");
  }

  /**
   * The text for your agent to post: one line for each eval named in `evals`, or for every
   * eval of core, then how to share and comment. One HTTP call.
   */
  async ratingQuestion(evals?: string[]): Promise<string> {
    const query = evals?.length
      ? `?${new URLSearchParams(evals.map((name) => ["evals", name]))}`
      : "";
    const answer = await this.call("GET", `/rating-question${query}`);
    return answer.text;
  }

  /**
   * Send the person's reply to the rating question; give the same `evals` as to
   * ratingQuestion. core reads the reply and stores one rating for each eval answered.
   * Resolves to null when the reply answers no eval. When the reply says store, also sends
   * `messages`, your agent's message list, with each rating. One HTTP call, plus one for each
   * rating when the messages go along.
   */
  async sendReply(
    reply: string,
    options: RunOptions & { evals?: string[] },
  ): Promise<Rating | null> {
    const fields = this.runFields(options);
    const body: Record<string, unknown> = { ...fields, request_id: crypto.randomUUID(), reply };
    if (options.evals?.length) {
      body.evals = options.evals;
    }
    const answer = await this.call("POST", "/reply", body);
    if (answer.rating === null) {
      return null;
    }
    const rating: Rating = {
      answers: answer.rating.answers,
      store: answer.rating.store,
      comment: answer.rating.comment,
    };
    if (rating.store && options.messages?.length) {
      for (const [evalName, value] of Object.entries(rating.answers)) {
        await this.call("POST", "/transcript", {
          ...fields,
          ...rated(evalName, value, rating.comment),
          // The request_id core gave this rating, so a repeat stores nothing twice.
          request_id: answer.request_ids[evalName],
          messages: options.messages,
        });
      }
    }
    return rating;
  }

  /**
   * Store the answers that your own buttons collected: `answers` maps each eval name to true
   * for its good answer and false for its bad one. One rating for each eval, with the same
   * comment. When `store` is true, also sends `messages` with each rating; set it only when
   * the person allowed it. One HTTP call per eval, two with the messages.
   */
  async sendRating(
    answers: Record<string, boolean>,
    options: RunOptions & { comment?: string; store?: boolean },
  ): Promise<void> {
    const fields = this.runFields(options);
    for (const [evalName, value] of Object.entries(answers)) {
      // One request_id for the rating and its messages, so a repeat stores nothing twice.
      const rating = {
        ...rated(evalName, value, options.comment ?? null),
        request_id: crypto.randomUUID(),
      };
      await this.call("POST", "/feedback", { ...fields, ...rating });
      if (options.store && options.messages?.length) {
        await this.call("POST", "/transcript", { ...fields, ...rating, messages: options.messages });
      }
    }
  }

  private runFields(options: RunOptions): Record<string, string> {
    const fields: Record<string, string> = { agent: this.agent, session_id: options.sessionId };
    if (options.skillName) {
      fields.skill_name = options.skillName;
    }
    return fields;
  }

  // The answer's shape depends on the endpoint, so the callers above read it field by field.
  private async call(method: string, path: string, body?: object): Promise<any> {
    let response: Response;
    try {
      response = await fetch(this.coreUrl + path, {
        method,
        headers: body === undefined ? {} : { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: AbortSignal.timeout(this.timeoutMs),
      });
    } catch (error) {
      // No connection, or no answer in time.
      throw new RateXpError(0, String(error));
    }
    if (!response.ok) {
      throw new RateXpError(response.status, await response.text());
    }
    return response.json();
  }
}

// The messages carry the rating too: core labels them with it.
function rated(evalName: string, value: boolean, comment: string | null) {
  return { eval_name: evalName, score: value ? 1 : 2, comment };
}

// RATEXP_URL where the runtime has environment variables (Node.js, Deno, Bun); none in a browser.
function environmentCoreUrl(): string | undefined {
  const runtime = globalThis as { process?: { env?: Record<string, string | undefined> } };
  return runtime.process?.env?.RATEXP_URL;
}
