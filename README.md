# RateXp
<p align="center">
  <img src="./assets/banner.png" alt="RateXp - get human evals on the agentic experience" width="720">
</p>

<p align="center">
  <a href="https://github.com/HikmetB1/RateXp/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/HikmetB1/RateXp/ci.yml?branch=main&style=flat-square&label=CI&labelColor=30363d&logo=github&logoColor=white" alt="CI status"></a>
  <a href="https://ratexp-app.azurewebsites.net/"><img src="https://img.shields.io/badge/RateXp%20app-dashboard-8957e5?style=flat-square&labelColor=30363d" alt="The RateXp app dashboard"></a>
  <a href="https://ratexp-app.azurewebsites.net/"><img src="https://img.shields.io/badge/status-live-3fb950?style=flat-square&labelColor=30363d" alt="Service status: live"></a>
  <a href="https://ratexp-core.azurewebsites.net/guide/"><img src="https://img.shields.io/badge/docs-guide-ff8a1e?style=flat-square&labelColor=30363d" alt="Docs: the RateXp docs site"></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-source%20available-1f6feb?style=flat-square&labelColor=30363d" alt="License: RateXp Source Available License 1.0"></a>
</p>

<p align="center">
  <a href="#intro">Intro</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-does-a-human-eval-include">What a human eval includes</a> ·
  <a href="#showcases-ratexp-in-action">Showcases</a> ·
  <a href="#available-human-evals-the-question-of-each-eval">Available human evals</a> ·
  <a href="#how-ratexp-works-from-hook-to-destination">How RateXp works</a> ·
  <a href="#features-what-you-get">Features</a> ·
  <a href="#the-ratexp-dynatrace-app-read-and-export-the-feedback">RateXp Dynatrace app</a> ·
  <a href="#the-ratexp-app-read-and-export-the-feedback">RateXp app</a> ·
  <a href="#contact-how-to-reach-me">Contact</a> ·
  <a href="#acknowledgements-and-citations-projects-ratexp-builds-on">Acknowledgements</a> ·
  <a href="#license-what-you-may-do-with-ratexp">License</a>
</p>

<a id="intro"></a>
**The problem:** In benchmarks and automated evals, a machine is the judge, but in a real
session, the human end user is the judge, who often has no meaningful way to describe their
pain.

**How RateXp solves the problem:**
- **The concept, human evals:** RateXp collects human evals (human feedback) on the agentic
  experience, from the person who had the experience. Each eval asks specific
  questions with specific objectives: satisfaction, task success, requirement adherence or time
  saved. See [Available human evals](#available-human-evals-the-question-of-each-eval).
- **The vehicle that delivers the human evals, RateXp:** RateXp brings the human eval to the
  user, in the coding agent. The user rates the whole session or a skill that the user ran.
  See [Write adapters](#feature-write-adapters), [Dashboard](#feature-dashboard) and
  [Redaction](#feature-redaction).

**Who RateXp is for:**
- **Companies:** A company that rolls out a coding agent from a vendor to its employees, and
  wants to understand the experience of the employees: their satisfaction, the time they save
  and other factors.
- **Human end users:** A person who works with a coding agent, a skill or an agentic solution,
  and wants to tell in seconds what worked and what did not.
- **Agent developers:** A developer who builds an agent and wants to stay close to the users
  of the agent: how people rate the agent in real work, not only in tests.
- **Skill authors:** A skill author who wants to stay close to the users of the skill: how
  people rate the skill in real work, not only in tests.

**Easy to adopt:** Each end user of a coding agent installs the RateXp plugin one time. OR the
developer bundles the RateXp SDK with their own agent one time. See
[Quick start](#quick-start).

<!-- shared:start quick-start -->
## Quick start

### <strong style="color: #0f9b67">Either</strong> agentic solution end users install the RateXp plugin into their coding agent

<!-- tab -->

**Claude Code:**

1. **Install the plugin:**

   <!-- tabs -->
   **All your projects:**

   ```bash
   claude plugin install ratexp --marketplace https://raw.githubusercontent.com/HikmetB1/RateXp/main/.claude-plugin/marketplace.json
   ```

   **One repository:**

   ```bash
   # In the folder of the repository:
   claude plugin install ratexp --marketplace https://raw.githubusercontent.com/HikmetB1/RateXp/main/.claude-plugin/marketplace.json --scope local
   ```

2. **Start Claude Code:**

   ```bash title="Claude Code"
   /ratexp:rate
   ```

<!-- tab -->

**Cursor CLI:**

1. **Add the RateXp marketplace:**

   ```bash
   agent plugin marketplace add https://github.com/HikmetB1/RateXp
   ```

2. **Install the plugin:** Start the Cursor CLI with `agent` and type `/plugin`. Press → to
   open Marketplace, type `ratexp` and press Enter. Then pick the tab that fits:

   <!-- tabs -->
   **All your projects:**

   Pick **Install for you**.

   **One repository:**

   Pick **Install for all collaborators on this repository** (shared with everyone on the
   repository).

3. **Restart the Cursor CLI:**

   ```bash title="Cursor CLI"
   /ratexp:rate
   ```

<!-- tab -->

**Side notes:**

- **Cursor hooks file:** The plugin changes `~/.cursor/hooks.json` and keeps a copy of your
  old file as `~/.cursor/hooks.json.ratexp-backup`. Only the Cursor CLI needs the copy,
  because RateXp changes a Cursor file. RateXp changes no file of other coding agents, for
  example Claude Code.
- **Updates:** When a newer version of the plugin is available, RateXp shows a message that
  tells how to update.
- <strong style="color: #e23a2e">Oh yes, it is annoying to always be asked for a rating.</strong>
  <strong style="color: #0f9b67">We solved the problem 😉 with the `RATEXP_EVERY` parameter.</strong>
  See [Session rating](#feature-session-rating).

<!-- /tabs -->

### <strong style="color: #0f9b67">Or</strong> agent developers bundle the RateXp SDK with the agent

<!-- shared:start sdk-quick-start -->
A developer builds their own agent or agentic app, for example, a chatbot, a pull request
review agent, an agent that summarizes Jira tickets, etc. The developer bundles their agent
with the RateXp SDK. At the end of a run, the agent asks its users the human evals where the
run happened, and the users answer in their own words.

1. **Install the SDK:** Type the command, or add the package to the dependencies of the
   agent (`requirements.txt` or `package.json`).

   <!-- tabs -->
   **Python:**

   ```bash
   pip install ratexp
   ```

   **TypeScript:**

   ```bash
   npm install @ratexp/ratexp
   ```

2. **Ask for a rating at the end of a run:** Post the question where the person is, then
   send the reply of the person to RateXp.

   <!-- tabs -->
   **Python:**

   ```python
   from ratexp import RateXp

   # The ratings go to the hosted RateXp core, for a trial.
   # For your own core, set the environment variable RATEXP_URL, or pass core_url.
   rx = RateXp(agent="pr-review-agent")

   # At the end of the run: post the question where the person is.
   post_comment(rx.rating_question())

   # When the person replies:
   rating = rx.send_reply(reply_text, session_id="pr-42", messages=messages)
   if rating is None:
       ...  # The reply answers no eval: handle the reply as usual.
   ```

   **TypeScript:**

   ```typescript
   import { RateXp } from "@ratexp/ratexp";

   // The ratings go to the hosted RateXp core, for a trial.
   // For your own core, set the environment variable RATEXP_URL, or pass coreUrl.
   const rx = new RateXp({ agent: "pr-review-agent" });

   // At the end of the run: post the question where the person is.
   await postComment(await rx.ratingQuestion());

   // When the person replies:
   const rating = await rx.sendReply(replyText, { sessionId: "pr-42", messages });
   if (rating === null) {
     // The reply answers no eval: handle the reply as usual.
   }
   ```
<!-- shared:end sdk-quick-start -->

For more about the SDK, see [SDK](./docs/sdk.md).

<!-- shared:end quick-start -->

## What does a human eval include?

When a user runs RateXp, a human eval includes these parts. All parts are opt-in.

- **Eval what:** The whole session, the most recent run of the last skill that ran, or both.
  See [Session rating](#feature-session-rating) and [Skill rating](#feature-skill-rating).
- **Eval values:** True or False. The user sees the human evals that the admin enabled. See
  [Human evals](#feature-human-evals).
- **Store trajectory:** Yes or no. See [Transcripts](#feature-transcripts) and
  [Redaction](#feature-redaction).
- **Comment:** One free-text comment. RateXp stores the comment with each rating.

## Showcases: RateXp in action

### Session: rate a whole session

1. The user types one prompt in a new Claude Code session.
2. The user types `/ratexp:rate`.
3. In the survey, the user selects the session, answers the `human-satisfaction` eval with
   True, agrees to store the conversation and adds a comment.
4. The dashboard shows the rating. The trajectory of the rating opens with the full
   conversation.

<p align="center">
  <img src="./assets/demo-session.gif" alt="RateXp demo - rating a whole Claude Code session and opening the rating on the dashboard" width="720">
</p>

### Skill: rate the run of one skill

1. The user runs the skill `/poem-creator` and selects a mood.
2. The user types `/ratexp:rate`. In the survey, the user selects the last skill,
   `poem-creator`, and answers the `human-satisfaction` eval.
3. The dashboard shows a skill rating. The trajectory contains only the part of the
   conversation that the skill ran.

<p align="center">
  <img src="./assets/demo-skill.gif" alt="RateXp demo - rating one run of the poem-creator skill and opening the rating on the dashboard" width="720">
</p>

<!-- shared:start available-human-evals -->
## Available human evals: the question of each eval

The answer to each eval is **True** or **False**.

| Eval | Question |
|---|---|
| `human-satisfaction` (default) | Overall, are you satisfied and did it meet your expectations? |
| `human-task-success` | Did the agent actually solve what I wanted? |
| `human-requirement-adherence` | Did it follow my instructions and constraints? |
| `human-time-saved` | Did the agent actually make me faster? |

<!-- shared:end available-human-evals -->

<!-- shared:start how-ratexp-works -->
## How RateXp works: from hook to destination

- RateXp core follows these steps to send a human eval value from the user to each destination
  (each write adapter that is on):

  1. core sends the evals and the number of turns to the hook script of the plugin.
  2. core receives the ratings and the conversations that the hook script sends.
  3. core masks the personal data. See [Redaction](#feature-redaction).
  4. core labels each rating and each conversation. See [Labels](#feature-labels).
  5. core writes the result to each destination that is on. See
     [Write adapters](#feature-write-adapters).

- **Endpoints:** The hook script sends data only to the `/feedback` and `/transcript` endpoints
  of core. The hook script does not know which destinations core writes to.
- **Settings from core:** At the start of each session, the hook script reads the evals, the
  default eval, the number of turns and the newest plugin version from `/hook-settings`.
- **Cursor hooks file:** Cursor runs the stop hook of a plugin only when `~/.cursor/hooks.json`
  also has a stop hook. If that file has no stop hook, the plugin adds a stop hook that does
  nothing, and keeps a copy of the old file as `hooks.json.ratexp-backup`.
- **Skill or session:** core does the same steps for a skill rating and for a session rating.
  Only the part of the conversation is different: the skill run, or the whole session.

```mermaid
sequenceDiagram
    participant A as Coding agent user
    participant H as Hook script
    participant C as core
    participant D as Destinations

    Note over A,H: One time, at installation
    A->>H: Install the RateXp plugin

    Note over H,C: At the start of each session
    H->>C: GET /hook-settings
    C-->>H: The evals, the default eval, the number of turns and the newest plugin version

    Note over H,D: On /ratexp:rate and every 5th turn, for each rated eval
    H->>C: POST /feedback (eval, rating, optional comment)
    C->>C: Add the labels from the masked comment
    opt The user gives consent
        H->>C: POST /transcript (the skill run, or the session up to now)
        C->>C: Build the conversation again, mask the personal data, add the labels from the comment and the conversation
    end
    C->>D: Write to each destination that is on
    C-->>H: 201 when stored, or 503 when no destination accepted the data
```

<!-- shared:end how-ratexp-works -->

## Features: what you get
1. <a id="feature-install"></a>**Install:** Install the RateXp plugin one time, in Claude Code
   or in the Cursor CLI, for all of your projects or for one project. See
   [Quick start](#quick-start).
2. <a id="feature-session-rating"></a>**Session rating:** A session rating covers all the
   work in the session up to now. RateXp asks when the user types `/ratexp:rate`, and also
   every `RATEXP_EVERY` turns. Without `RATEXP_EVERY`, the number of turns is the number that
   core sets: 5. To change the number of turns, set `RATEXP_EVERY`. See
   [What does a human eval include?](#what-does-a-human-eval-include).
3. <a id="feature-skill-rating"></a>**Skill rating:** A skill rating covers only the most
   recent run of the last skill that ran. The user selects the skill in the survey, alone or
   with the session. See
   [What does a human eval include?](#what-does-a-human-eval-include).
4. <a id="feature-human-evals"></a>**Human evals:** Each rating answers one eval, a survey with
   its own question. The user answers as many evals as the user wants in one survey. Where
   Claude Code has no rating panel, RateXp asks the default eval, `human-satisfaction`.
   See [Available human evals](#available-human-evals-the-question-of-each-eval). To change an
   eval or to add a new eval, edit or add one short YAML file in [`core/evals/`](./core/evals/):
   the question and the two answers. See
   [Custom human evals](./docs/human-evals.md#custom-human-evals-copy-the-base-file).
5. <a id="feature-central-settings"></a>**Central settings:** The admin of core sets the evals,
   the default eval and the number of turns for all users of the plugin. Each user gets a
   change at the start of the next session, with no new install. Each user can still change
   two values: `RATEXP_EVERY` sets the number of turns, and `RATEXP_URL` sets the core that
   gets the ratings.
6. <a id="feature-comments"></a>**Comments:** The user selects the eval values, and can add one
   optional comment. RateXp stores the comment with each rating of the survey.
7. <a id="feature-transcripts"></a>**Transcripts:** RateXp stores the conversation of the rated
   run only with the consent of the user. The conversation contains the messages, the
   reasoning, the tool calls and the tool results, in a standard format (ATIF). The hook script
   uploads the conversation directly from the machine of the user. See
   [Redaction](#feature-redaction).
8. <a id="feature-redaction"></a>**Redaction:** core masks the personal data before core stores
   the data. A pluggable adapter masks the data: self-hosted Presidio or Azure AI Language. If
   the adapter fails, core drops the data and does not store the data unmasked.
9. <a id="feature-labels"></a>**Labels:** core assigns a label to each rating and stored conversation,
   based on every label group. The admin defines the label groups and their possible values in
   `core/config.yaml`. This lets you organize ratings and conversations into labeled groups.
10. <a id="feature-write-adapters"></a>**Write adapters:** core writes each submission to each
   write adapter that is on. The write adapters work independently: if one write adapter fails,
   the other write adapters continue. See
   [Destinations](#destinations-where-core-writes-the-feedback).
11. <a id="feature-retention"></a>**Retention:** RateXp keeps only the newest ratings and
   their conversations, and deletes the older data automatically. Thus, the storage stays small.
   You set how many ratings stay.
12. <a id="feature-dashboard"></a>**Dashboard:** The dashboard shows the feedback when the
   feedback arrives. The dashboard has panels, a query box and a JSON export. See
   [The RateXp app](#the-ratexp-app-read-and-export-the-feedback).
13. <a id="feature-phone-view"></a>**Phone view:** The RateXp app has a dynamic UI that fits
   the screen when you view the results.
14. <a id="feature-sdk"></a>**SDK: qualify your agent with human evals:** Install the RateXp
   SDK in your own agent (for example, a chatbot, a pull request review agent, an agent that
   summarizes Jira tickets, etc.) with `pip install ratexp` or
   `npm install @ratexp/ratexp`. At the end of a run, the agent asks its users the human evals
   where the run happened. They answer in their own words, and you see what your agent does
   well and what to improve. See [SDK](./docs/sdk.md).

<!-- shared:start destinations -->
## Destinations: where core writes the feedback

core writes each submission to each write adapter that you switch on in
[`core/config.yaml`](./core/config.yaml). RateXp has these write adapters:

- `app_be_psql`: the PostgreSQL database of RateXp
- `custom_psql`: your own PostgreSQL database
- `app_be_dynatrace`: the Dynatrace tenant of RateXp
- `custom_dynatrace`: your own Dynatrace tenant
- `bluebox`: a Bluebox workspace
- `phoenix`: an Arize Phoenix project

<!-- shared:end destinations -->

## Tested agents and models: what the tests of RateXp ran with

The tests of RateXp ran with these coding agents and models:

| Type | Names and versions |
|------|--------------------|
| Coding agents | Claude Code, Cursor CLI |
| Models | Claude Opus 5.5, 5, 4.8, 4.7, 4.6, 4.5; Claude Sonnet 5.5, 5, 4.6, 4.5; Claude Haiku 5.5, 4.5; Fable |

## The RateXp Dynatrace app: read and export the feedback
<p align="center">
  <img src="./assets/demo-dynatrace.gif" alt="RateXp demo - rating a whole Claude Code session, opening the rating in the RateXp Dynatrace app and filtering the Feedback table with a DQL query" width="720">
</p>

The [RateXp Dynatrace app](./app/dynatrace/README.md) is one of the destinations: the RateXp
Dynatrace app shows the feedback that core writes with the `app_be_dynatrace` write adapter,
when the feedback arrives. The RateXp Dynatrace app has this view:

- **Dashboard:** panels, filters, a time range, and a Feedback table with a DQL box and
  **Download trajectories**.

See [Destinations](#destinations-where-core-writes-the-feedback) and
[View options](./docs/read-the-feedback.md#view-options-where-to-see-the-human-evals).

For each panel, filter and download, see
[docs/read-the-feedback.md](./docs/read-the-feedback.md).

## The RateXp app: read and export the feedback
<p align="center">
  <img src="./assets/dashboard.png" alt="The RateXp app in the Query & table view" width="720">
</p>

The [RateXp app](https://ratexp-app.azurewebsites.net/) is one of the destinations: the RateXp
app shows the feedback that core writes with the `app_be_psql` write adapter, when the feedback
arrives. The RateXp app has these views:

- **Dashboard:** panels, filters and **Download trajectories**.
- **Query & table:** the latest ratings, the conversation of each rating, a query box and
  **Download trajectories**.

More than one destination can be on at the same time. core writes the same data to each
destination. See [Destinations](#destinations-where-core-writes-the-feedback) and
[View options](./docs/read-the-feedback.md#view-options-where-to-see-the-human-evals).

For each panel, filter and download, see
[docs/read-the-feedback.md](./docs/read-the-feedback.md).

## Contact: how to reach me
To contact me, send an [email](mailto:hikmet.beyoglu@hotmail.com) or a message on
[LinkedIn](https://www.linkedin.com/in/hikmetb/).

## Acknowledgements and citations: projects RateXp builds on
- **Open-source projects:** RateXp uses open-source projects, and we thank the open-source
  projects. For the licenses and the formal citations of the open-source projects, see
  [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md).
- **Cite RateXp:** To cite RateXp, use [CITATION.cff](./CITATION.cff).

## License: what you may do with RateXp
RateXp has the [RateXp Source Available License 1.0](./LICENSE). The license is
source-available. RateXp is not open source.

- **Hosted service, free, with no time limit:** Install RateXp, and send ratings and
  conversations to the [live dashboard](https://ratexp-app.azurewebsites.net/). One person or
  a full team can use the hosted service, with no data limit. The
  [Terms of Service](./TERMS.md) apply.
- **Your own copy, 30-day trial:** Read, run, change and deploy RateXp on your own machines,
  for personal or internal use. Each person or organization gets one trial. The trial does
  not start again.
- **Commercial license necessary:** You need a commercial license after the trial, for
  production use, to host RateXp for other people, or to build RateXp into a product.
- **Not permitted without written permission:** Do not publish or share the code or a changed
  version of the code. Do not build a competing product. Do not train AI models on the code.
- **Binding text:** This list is a short summary. The [LICENSE](./LICENSE) is the binding text.
- **No warranty:** The software comes **as is, with no warranty**.
- **Commercial license or questions:** [Send me an email](mailto:hikmet.beyoglu@hotmail.com).

---

To run RateXp yourself or to contribute, see the
[docs](https://ratexp-core.azurewebsites.net/guide/) and [CONTRIBUTING.md](./CONTRIBUTING.md).
