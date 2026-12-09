# SDK: qualify your agent with human evals

- [How the SDK works](#how-the-sdk-works-ask-where-the-run-happened)
- [Quick start](#quick-start-bundle-the-sdk-with-your-agent)
- [The calls](#the-calls-what-each-call-does)
- [The reply](#the-reply-any-of-the-evals-in-the-persons-own-words)
- [The messages](#the-messages-the-shapes-core-reads)
- [Where the ratings go](#where-the-ratings-go-hosted-core-or-your-own-core)
- [Errors](#errors-what-the-sdk-raises)

## How the SDK works: ask where the run happened

The RateXp SDK is for your own agent: for example, a chatbot, a pull request review agent,
an agent that summarizes Jira tickets, etc. The person who used the agent rates the whole run
in the same place where the run happened. The person does not open a new page.

1. **Ask:** At the end of a run, your agent gets the rating question from core, and posts the
   question where the person is: in the chat, in a comment on the pull request, or in a
   comment on the Jira ticket. The question lists the evals of core, or only the evals that
   you name.
2. **Reply:** The person answers any of the evals in the same place, in their own words, for
   example `satisfied yes, store, great review`.
3. **Send:** Your agent gives the reply and its message list to the SDK, in one call. core
   reads the reply and stores one rating for each eval that the person answered. Only when
   the reply says `store`, the SDK then sends the message list too. In the examples, the
   message list holds the chat, or the pull request with its diff and the review, or the
   ticket and the summary.

- **Same steps as for a coding agent:** core masks the personal data in the messages, labels
  the rating and the conversation and writes the rating and the conversation to each
  destination. See
  [How RateXp works](../README.md#how-ratexp-works-from-hook-to-destination).
- **Labels:** core labels each rating with the label groups in `core/config.yaml`, and labels
  the conversation again when the reply says `store`. The label groups that RateXp ships
  describe coding work. For your own agent, the admin of your core can define other label
  groups. See [Labels](../README.md#feature-labels).
- **Not a rating:** When the reply answers no eval (for example, the person asks a new
  question), the SDK stores nothing and returns nothing. Your agent then handles the reply as
  usual.

## Quick start: bundle the SDK with your agent

<!-- shared ../README.md sdk-quick-start -->
See [Agent developers](../README.md#or-agent-developers-bundle-the-ratexp-sdk-with-the-agent)
in the README.
<!-- /shared -->

- **The code of the agent:** In the quick start, `post_comment`, `reply_text` and `messages`
  (in TypeScript, `postComment`, `replyText` and `messages`) stand for the code that your
  agent already has.
- **Bundle the SDK with your agent:** Put `ratexp` in the dependencies of your agent, for example
  `ratexp==0.1.0` in `requirements.txt`, or `"@ratexp/ratexp": "0.1.0"` in `package.json`.
- **Python:** Python 3.9 or later. No dependencies.
- **TypeScript:** Node.js 20 or later, or any other runtime with `fetch`. An ES module with
  type definitions. No dependencies.
- **Core:** The SDK sends the ratings to the hosted core. To send them to your own core, set
  the environment variable `RATEXP_URL` to the address of your core, or give the address in
  code (`core_url` in Python, `coreUrl` in TypeScript). See
  [Where the ratings go](#where-the-ratings-go-hosted-core-or-your-own-core).
- **Version:** Python and TypeScript have the same version number, and the same calls.

### Or download one file

To use no package, download the file for your language from the core that your agent sends
the ratings to. The file already holds the address of that core:

<!-- tabs -->
**Python:**

```bash
curl -fsSL https://ratexp-core.azurewebsites.net/sdk/python/ratexp.py -o ratexp.py
```

**TypeScript:**

```bash
curl -fsSL https://ratexp-core.azurewebsites.net/sdk/typescript/ratexp.ts -o ratexp.ts
```

- **Your own core:** Put the address of your own core in place of
  `https://ratexp-core.azurewebsites.net`.
- **Same code:** The file is the same code as the package. `RATEXP_URL` and the address in
  code also work with the downloaded file.

## The calls: what each call does

The quick start above uses `rating_question` and `send_reply`. These are all the calls of
the SDK, and the arguments that the calls share:

- **`RateXp(agent)`:** The name of your agent. The dashboards show the ratings under this
  name. To show the model too, add the model as the second word: `acme-review-bot gpt-5`.
- **`evals()`:** Returns the evals of core: the default eval, and each eval with its question
  and the meaning of its two answers. See
  [Available human evals](../README.md#available-human-evals-the-question-of-each-eval).
- **`rating_question(evals)`:** Returns the text to post: one line for each eval, then how to
  share and comment. Without eval names, the text lists every eval of core, with the default
  eval first. To ask fewer, give their names, for example
  `rating_question(["human-satisfaction"])`.
- **`send_reply(reply, session_id, ...)`:** Sends the reply. core stores one rating for each
  eval that the person answered. Returns the ratings (`answers`, `store` and `comment`), or
  nothing when the reply answers no eval. If you named evals in `rating_question`, give the
  same names in `evals`. The ratings are already stored when `send_reply` returns: the result
  only tells your agent what the person said, for example to thank the person.
- **`send_rating(answers, session_id, ...)`:** Stores answers that your own buttons
  collected, for example in your own web chat: `answers` maps each eval name to true or
  false. Set `store` to true only when the person agreed to store the messages.
- **`session_id`:** One ID for each run, for example the number of the pull request, the ID
  of the chat or the key of the Jira ticket.
- **`skill_name`:** Optional. The part of your agent that ran, for example `security-review`.
  The dashboards show the rating as a skill rating.

For the exact requests of each call, see the
[SDK contract](../core/sdk/base/sdk_contract.md).

## The reply: any of the evals, in the person's own words

The text of `rating_question` lists the evals, then asks for `store` and a comment. For
example:

```text
How did this go? Answer any of these:
- Overall, are you satisfied and did it meet your expectations? True / False
- Did the agent actually solve what I wanted? True / False
Say store if I may share what I saw and did, and add any comment.
```

| Reply of the person | Ratings | Messages stored |
|---|---|---|
| `satisfied yes, store, great review` | Satisfied: True | Yes |
| `satisfied yes, solved no, it missed the null check` | Satisfied: True, solved: False | No |
| `ja, alles gelöst, darfst du speichern` | Solved: True | Yes |
| `what about the tests?` | None | No |

- **Wording:** The admin of core can change the first line, the last line and the words
  for `{subject}`, for example to ask in another language. The admin can also change the
  prompt that the AI model reads each reply with. See `sdk` in
  [Config](../core/README.md#config-every-key-in-configyaml).
- **Read by the AI model:** core asks the AI model to read each reply, in any language. The
  model gets a copy of the reply with the personal data masked. When `sdk.enabled` is false,
  or `AZURE_OPENAI_ENDPOINT` is not set, core cannot read a reply, and `send_reply` raises an
  error with status 503.
- **One rating for each answer:** Each eval that the person answered becomes its own rating.
  The ratings of one reply have the same comment and the same `store` choice.
- **Comment:** The comment of each rating is the whole reply, as the person wrote it.
- **Consent:** The messages are stored only when the reply clearly allows it, as the prompt
  in `sdk.reply_prompt` tells the model. The SDK sends the messages only after core reads the
  reply, so messages without consent never leave your agent. With consent, the SDK sends the
  messages once for each rating, as the plugin does.
- **Cost:** Each reply costs one call to the AI model. core also labels each rating and
  each stored conversation, as for the plugin.

## The messages: the shapes core reads

Give the message list that your agent sends to its model. core reads these shapes:

- **OpenAI Chat Completions:** `system`, `user`, `assistant` and `tool` messages, with
  `tool_calls`. Azure OpenAI and most OpenAI-compatible APIs use this shape. LangChain
  converts its messages to this shape with `convert_to_openai_messages`.
- **Anthropic Messages:** `user` and `assistant` messages with `text`, `thinking`, `tool_use`
  and `tool_result` blocks. The Claude Agent SDK and the Anthropic client libraries use this
  shape.

- **What core keeps:** The text of each message, the tool calls with their arguments, the tool
  results and the thinking. core keeps no images.
- **Format:** core stores the messages as ATIF, the same format as the conversations of the
  coding agents. See [Transcripts](../README.md#feature-transcripts).
- **Tokens:** A message list holds no token counts, so the token totals of the conversation
  stay empty.
- **Other shapes:** core refuses a message list in any other shape with 422.

## Where the ratings go: hosted core or your own core

- **Try the SDK on the hosted core:** The SDK sends the ratings to the hosted core when you
  set no other core. The hosted RateXp app shows the ratings of all users together, with no
  login. Use the hosted core only for a trial.
- **Real use, on your own core:** Deploy your own copy of RateXp, and set `RATEXP_URL` to the
  address of your own core. Your ratings and conversations then go only to your own
  destinations. See [Custom deploy](./custom-deploy.md).
- **Custom evals:** Your own core can ask your own evals. See
  [Custom human evals](./human-evals.md#custom-human-evals-copy-the-base-file).
- **License:** The SDK has the same license as the rest of RateXp, the RateXp Source
  Available License. Read the license before you ship the SDK inside an agent that other
  people use: to supply RateXp code to other people, you can need written permission. See
  [License](../README.md#license-what-you-may-do-with-ratexp).

## Errors: what the SDK raises

When core does not take a request, the SDK raises a `RateXpError` (in TypeScript, the
promise rejects with a `RateXpError`). `status` holds the HTTP status of core:

- **0:** core did not answer: no connection, or no answer in time (30 seconds by default).
- **422:** An unknown eval name, or a message list in a shape that core does not read.
- **502:** The AI model could not read the reply. Ask the person again.
- **503:** core cannot turn replies into ratings (`sdk.enabled` is false, or the AI model is
  not set up), or no destination accepted the rating.
