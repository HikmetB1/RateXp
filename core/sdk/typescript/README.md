# ratexp: the RateXp SDK for TypeScript and JavaScript

Qualify your own agent with human evals. At the end of a run, your agent asks its users the
human evals where the run happened: in the chat, on the pull request or on the Jira ticket.
They answer in their own words, and you see what your agent does well and what to improve.

```bash
npm install ratexp
```

<!-- example:start: copied from the root README.md by ../base/copy_readme_example.py; edit it there -->
```typescript
import { RateXp } from "ratexp";

const rx = new RateXp({ agent: "acme-review-bot" });

// At the end of the run: post the question where the person is.
await postComment(await rx.ratingQuestion());

// When the person replies:
const rating = await rx.sendReply(replyText, { sessionId: "pr-42", messages });
if (rating === null) {
  // The reply answers no eval: handle the reply as usual.
}
```
<!-- example:end -->

- **Core:** The SDK sends the ratings to the hosted RateXp core. To use your own core, set
  the `RATEXP_URL` environment variable, or give `new RateXp({ agent, coreUrl })`.
- **Requirements:** Node.js 20 or later, or any other runtime with `fetch`. An ES module with
  type definitions. No dependencies.
- **Guide:** [SDK: qualify your agent with human evals](https://ratexp-core.azurewebsites.net/guide/docs/sdk/).
- **License:** The [RateXp Source Available License 1.0](./LICENSE). RateXp is not open
  source.
