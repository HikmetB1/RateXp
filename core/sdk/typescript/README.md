# @ratexp/ratexp: the RateXp SDK for TypeScript and JavaScript

<!-- quick-start:start: copied from the root README.md by ../base/copy_readme_quick_start.py; edit it there -->
A developer builds their own agent or agentic app, for example, a chatbot, a pull request
review agent, an agent that summarizes Jira tickets, etc. The developer ships the agent with
the RateXp SDK. At the end of a run, the agent asks its users the human evals where the run
happened, and the users answer in their own words.

1. **Install the SDK:** Type the command, or add the package to the dependencies of the
   agent (`requirements.txt` or `package.json`).

   ```bash
   npm install @ratexp/ratexp
   ```

2. **Ask for a rating at the end of a run:** Post the question where the person is, then
   send the reply of the person to RateXp.

   ```typescript
   import { RateXp } from "@ratexp/ratexp";

   const rx = new RateXp({ agent: "acme-review-bot" });

   // At the end of the run: post the question where the person is.
   await postComment(await rx.ratingQuestion());

   // When the person replies:
   const rating = await rx.sendReply(replyText, { sessionId: "pr-42", messages });
   if (rating === null) {
     // The reply answers no eval: handle the reply as usual.
   }
   ```

- **The code of the agent:** These names stand for the code that the agent already has:
  - **TypeScript:** `postComment`, `replyText` and `messages`.
- **The reply:** RateXp stores one rating for each eval that the person answered. RateXp
  stores the messages only when the person says so.
<!-- quick-start:end -->

- **Guide:** [SDK: qualify your agent with human evals](https://ratexp-core.azurewebsites.net/guide/docs/sdk/).
- **License:** The [RateXp Source Available License 1.0](./LICENSE). RateXp is not open
  source.
