# SDK: qualify your agent with human evals

- [How the SDK works](#how-the-sdk-works-ask-where-the-run-happened)
- [Quick start](#quick-start-bundle-the-sdk-with-your-agent)
- [The reply](#the-reply-any-of-the-evals-in-the-persons-own-words)
- [The messages](#the-messages-the-shapes-core-reads)
- [Errors](#errors-what-the-sdk-raises)

## How the SDK works: ask where the run happened

The RateXp SDK is for your own agent: for example, a chatbot, a pull request review agent,
an agent that summarizes Jira tickets, etc. The person who used the agent rates the whole run
in the same place where the run happened. The person does not open a new page.

The chart shows each call of the SDK and its requests to core:

```mermaid
sequenceDiagram
    participant P as Person
    participant A as Your agent
    participant S as RateXp SDK
    participant C as core
    participant D as Destinations

    Note over P,C: At the end of a run
    A->>S: rating_question(evals)
    S->>C: GET /rating-question
    C-->>S: The question
    S-->>A: The question
    A->>P: Post the question<br/>where the run happened

    Note over P,D: When the person replies
    P->>A: A reply in their own words
    A->>S: send_reply(reply,<br/>session_id, messages)
    S->>C: POST /reply
    C->>C: Read the masked reply<br/>with the AI model,<br/>label each rating
    C->>D: Write one rating for<br/>each answered eval
    C-->>S: The ratings<br/>(answers, store, comment)
    opt The reply says store
        S->>C: POST /transcript<br/>for each rating
        C->>C: Mask the personal data,<br/>label the conversation
        C->>D: Write the conversation
    end
    S-->>A: The ratings, or nothing when<br/>the reply answers no eval

    Note over P,D: Or, with your own buttons
    A->>S: evals()
    S->>C: GET /evals
    C-->>S: The evals and their questions
    S-->>A: The evals
    P->>A: True or False for each eval,<br/>yes or no to store
    A->>S: send_rating(answers,<br/>session_id, store, messages)
    S->>C: POST /feedback for each eval,<br/>POST /transcript when store is true
    C->>D: Write the ratings,<br/>and the conversation
```

- **`RateXp(agent)`:** The name of your agent. The dashboards show the ratings under this
  name. To show the model too, add the model as the second word: `pr-review-agent gpt-5`.
- **`evals`:** Optional. The names of the evals to ask, for example
  `rating_question(["human-satisfaction"])`. Without names, the question asks every eval of
  core, with the default eval first. When you name evals, give the same names to
  `send_reply`. See
  [Available human evals](../README.md#available-human-evals-the-question-of-each-eval).
- **`session_id`:** One ID for each run, for example the number of the pull request, the ID
  of the chat or the key of the Jira ticket.
- **`skill_name`:** Optional, in `send_reply` and `send_rating`. The part of your agent that
  ran, for example `security-review`. The dashboards show the rating as a skill rating.
- **Labels:** core labels each rating and each conversation with the label groups in
  `core/config.yaml`. The label groups that RateXp ships describe coding work. For your own
  agent, the admin of your core can define other label groups. See
  [Labels](../README.md#feature-labels).

For the exact requests of each call, see the
[SDK contract](../core/sdk/base/sdk_contract.md).

## Quick start: bundle the SDK with your agent

<!-- shared ../README.md sdk-quick-start -->
See [Agent developers](../README.md#or-agent-developers-bundle-the-ratexp-sdk-with-the-agent)
in the README.
<!-- /shared -->

- **The code of the agent:** In the quick start, `post_comment`, `reply_text` and `messages`
  (in TypeScript, `postComment`, `replyText` and `messages`) stand for the code that your
  agent already has.
- **Version:** Python and TypeScript have the same version number, and the same calls.

### Or download one file

To use no package, download the SDK file from the core that gets the ratings. core writes its
own address into the file, so the file sends the ratings to that core:

<!-- tabs -->
**Python:**

```bash
curl -fsSL https://ratexp-core.azurewebsites.net/sdk/python/ratexp.py -o ratexp.py
```

**TypeScript:**

```bash
curl -fsSL https://ratexp-core.azurewebsites.net/sdk/typescript/ratexp.ts -o ratexp.ts
```

- **Your own core:** In the command, replace `https://ratexp-core.azurewebsites.net` with the
  address of your own core. You set no variable: the downloaded file already holds the
  address of your own core.
- **Use the file:** Put the file next to the code of your agent. In Python, the import of
  the quick start stays the same. In TypeScript, import from the path of the file in place
  of `@ratexp/ratexp`.

## The reply: any of the evals, in the person's own words

This section shows what the person reads, and which ratings core stores for each reply.

The person reads the text of `rating_question`, for example:

```text
How did this go? Answer any of these:
- Overall, are you satisfied and did it meet your expectations? True / False
- Did the agent actually solve what I wanted? True / False
Say store if I may share what I saw and did, and add any comment.
```

The person answers in their own words, in any language. core asks the AI model to read each
reply:

| Reply of the person | Ratings | Messages stored |
|---|---|---|
| `satisfied yes, store, great review` | Satisfied: True | Yes |
| `satisfied yes, solved no, it missed the null check` | Satisfied: True, solved: False | No |
| `ja, alles gelöst, darfst du speichern` | Solved: True | Yes |
| `what about the tests?` | None | No |

- **Comment:** Each rating stores the whole reply as its comment.
- **Consent:** The SDK sends the messages only when the reply clearly allows it. Without
  consent, the messages never leave your agent.
- **Wording:** The admin of core can change the question and the prompt of the AI model,
  for example to ask in another language. See `sdk` in
  [Config](../core/README.md#config-every-key-in-configyaml).
- **Cost:** Each reply costs one call to the AI model.

## The messages: the shapes core reads

This section shows what to give as `messages` to `send_reply` and `send_rating`.

Give the message list that your agent already sends to its model. core reads two shapes:

- **OpenAI Chat Completions:** Azure OpenAI and most OpenAI-compatible APIs use this shape.
  LangChain converts its messages to this shape with `convert_to_openai_messages`.
- **Anthropic Messages:** The Claude Agent SDK and the Anthropic client libraries use this
  shape.

core keeps the text, the tool calls, the tool results and the thinking of each message. core
keeps no images.

## Errors: what the SDK raises

When core does not take a request, the SDK raises a `RateXpError`. In TypeScript, the promise
rejects with a `RateXpError`. `status` holds the HTTP status of core:

| Status | Cause |
|---|---|
| `0` | core did not answer: no connection, or no answer in time (30 seconds by default). |
| `422` | An unknown eval name, or a message list in a shape that core does not read. |
| `502` | The AI model could not read the reply. Ask the person again. |
| `503` | core cannot read replies (`sdk.enabled` is false, or the AI model is not set up), or no destination accepted the rating. |
