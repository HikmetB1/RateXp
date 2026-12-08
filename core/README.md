# core

<!-- shared ../README.md how-ratexp-works -->
## How RateXp works: from hook to destination

See [How RateXp works](../README.md#how-ratexp-works-from-hook-to-destination) in the README.
<!-- /shared -->

<!-- shared ../README.md quick-start -->
## Quick start: install RateXp

See [Quick start](../README.md#quick-start-install-ratexp) in the README.
<!-- /shared -->

## Layout: what this folder holds

```text
core/
├── sdk/                   the RateXp SDK for your own agent: one file per language over a shared base, the pip and npm packages
├── api/                   routes, record schemas, rate limits, the ATIF trajectory builder and the local hourly delete
├── modules/
│   ├── ai_model_call/     sends a question to the AI model and gets the answer back; labeling and rating_extraction both use it
│   ├── atif_conversion/   converts your agent's messages (OpenAI or Anthropic format) into RateXp's conversation format (ATIF): one file per format
│   ├── dashboard/         the dashboards: a shared base, one file for each destination, the publish command
│   ├── labeling/          gives each rating and each stored conversation a value for each label group
│   ├── rating_extraction/ takes the ratings out of the person's answer in their own words: good, bad or no answer for each eval, and yes or no to storing the messages; also writes the question to ask
│   ├── redaction/         masks PII before storage: the presidio adapter or the azure adapter
│   └── write/             the destinations, the fan-out and the SQL migrations
├── tests/                 the tests of core: mocked, with no network and no database
├── evals/                 the surveys that users answer: one file for each eval, over a shared base (see Config)
├── config.yaml            the settings below; load_config.py reads config.yaml
├── retention_function/    the hourly timer of the retention Function, its host.json and its dependencies
├── Dockerfile             builds in the docs site and all optional adapters (config.yaml selects the adapters that run)
└── Dockerfile.retention   builds the image of the retention Function: the Azure Functions base, the code of core, the timer
```

- **Plugins:** The hook scripts are in the plugins, in `plugins/claude-code/` and
  `plugins/cursor/` at the repo root. At the start of each session, the hook scripts read the
  evals and the number of turns from `/hook-settings`. core reads the newest plugin version
  from `plugins/claude-code/.claude-plugin/plugin.json`.

## Run locally: start core on your machine

To start core on <http://localhost:8000>, with PostgreSQL and the dashboard, run this command
from the repo root:

```bash
docker compose up --build -d
```

- **Live reload:** Compose mounts the `core/` folder. core reloads when you save a file, and
  core reads the SDK files again for each request.
- **Docs site:** core also serves the docs site at `/guide/`. For the copy of the docs site
  that core serves, see [docs-server](../docs-server/README.md#run-locally-start-docs-server-on-your-machine).

To run core without compose, install the extras that your `config.yaml` switches on:

- **Dockerfile:** The Dockerfile installs all extras.
- **`uv sync`:** `uv sync` installs no extras.
- **Presidio:** Presidio also needs the spaCy model of each language. The Dockerfile downloads
  the spaCy models.

```bash
uv sync --extra redaction-presidio --extra dynatrace-otlp
DATABASE_URL=postgresql://ratexp:ratexp@localhost:5432/ratexp uv run uvicorn api.serve_http:app --reload
```

To label ratings and conversations, and to read SDK replies, also add `--extra labeling` and
set `AZURE_OPENAI_ENDPOINT`. core connects to the AI model with your `az login`. Your account
needs the "Cognitive Services OpenAI User" role on the Azure OpenAI account.

The web app of core never deletes old ratings. To delete old ratings on your machine, start
the opt-in `retention` profile:

- **When:** The `retention` service deletes one time at start, then one time each hour.
- **Where:** The `retention` service deletes from each destination that has the `retention`
  switch on in `core/config.yaml`. The `app_be_psql` destination is the database of the stack.
- **Credentials:** `core/.env` gives each destination its credentials.

Run this command from the repo root:

```bash
docker compose --profile retention up --build -d
```

## Config: every key in config.yaml

Each key in [`config.yaml`](./config.yaml) is necessary. If a key is missing, core stops at
startup with an error.

| Key | What the key does | Env override |
|---|---|---|
| `schema_version` | The ATIF version that core writes on each stored transcript. | |
| `max_body_bytes` | The largest request body that core accepts, in bytes. The limit protects `/transcript`. If a body is larger, core returns `413` and keeps nothing, not even a stub. Thus, set `max_body_bytes` higher than `max_transcript_bytes`. The hook script never sends more than 4 MiB in one request. | |
| `max_transcript_bytes` | The largest trajectory that core stores in full. For a larger trajectory, core stores only a stub with the metadata. Thus, a small number of very large conversations cannot make the database too large. | |
| `rate_limit_per_minute` | The number of requests that one IP address can send in one minute. `0` switches the rate limit off. | |
| `default_survey_every` | The number of turns between two session ratings (the N in "every Nth turn"). core sends the number to the plugin at `/hook-settings`. | `RATEXP_EVERY`, on the machine of the user |
| `default_survey_eval` | The eval that RateXp asks where Claude Code has no rating panel, on `/ratexp:rate` and every Nth turn. The value is the name of one file in [`evals/`](./evals/). | |
| `redaction.enabled` | Switches the masks for personal data on or off. | |
| `redaction.provider` | Selects the adapter: `presidio` (in-process, free) or `azure` (AI Language, billed for each 1,000 records). The image contains both adapters. To change the adapter, change one value and restart core. You do not have to build the image again. | `RATEXP_REDACTION_PROVIDER` |
| `redaction.languages` | The languages of the masks. When core cannot detect the language of a text, or detects a language that is not in the list, core uses a fallback language. For `azure`, the fallback is the first language in the list. For `presidio`, the fallback is the first listed language among `en`, `es`, `fr`, `pt` and `ru`, or `en` when the list holds none of them. `presidio` masks names only in the listed languages among `en`, `es`, `fr`, `pt` and `ru`. When the list contains `en`, `presidio` also masks emails, phone numbers and card numbers in each language. `azure` masks names in each listed language. | |
| `redaction.azure_endpoint` | The endpoint of the AI Language account of the `azure` adapter. When redaction is on, the provider is `azure` and the endpoint is empty, core does not start. On Azure, see [Custom deploy](../docs/custom-deploy.md#terraform-and-configyaml-which-one-counts). | |
| `model` | The AI model that labeling and the SDK replies share. | |
| `model.endpoint_env` | The env var that holds the address of the Azure OpenAI account. When the env var is not set, core labels nothing and reads no SDK reply. | |
| `model.deployment` and `model.api_version` | The Azure OpenAI deployment, and the API version that core calls the deployment with. On Azure, `deployment` must be the same as `labeling_model` in `infra/` (see [Custom deploy](../docs/custom-deploy.md)). | |
| `model.timeout_seconds` | How long core waits for one answer of the model. | |
| `model.max_input_chars` | The longest text that core sends to the model. | |
| `labeling` | core gives each rating, and again each stored conversation, one value from each label group in `groups`. The shipped groups are `business_case`, `language`, `task_type` and `feedback_theme`. | |
| `labeling.enabled` | Switches labeling on or off. The SDK replies have their own switch. | |
| `labeling.groups.<group>` | A label group: a key under `groups`, with `means` and either `values`, or `when_good` and `when_bad`. | |
| `labeling.groups.<group>.means` | Tells the model what the group tells about a rating. | |
| `labeling.groups.<group>.values` | A list of values, or a mapping of each value to a one-line description that the model reads. Each value is 1-40 characters, in the words that the dashboards show (for example `Go` or `Bug fix`). | |
| `labeling.groups.<group>.when_good` and `labeling.groups.<group>.when_bad` | A good rating gets only a `when_good` value. A bad rating gets only a `when_bad` value. A rating without a score can get a value from both lists. The dashboards show **Top complaints** and **Top praise** for each group with `when_good` and `when_bad`, and show a `when_good` value in green and a `when_bad` value in red. | |
| `labeling.groups.feedback_theme` | Tells what the user praises or complains about, in pairs of opposite values (for example `Process is easy` and `Process is complex`). | |
| `sdk` | The replies to the rating question that an agent asks with the RateXp SDK. See [SDK](../docs/sdk.md#the-reply-any-of-the-evals-in-the-persons-own-words). | |
| `sdk.enabled` | Switches the SDK replies on or off. When `enabled` is false, or the endpoint of `model` is not set, `POST /reply` answers 503. When the model fails, `POST /reply` answers 502. | |
| `sdk.question` | The words of the question at `/rating-question`. The question is the first line, one line for each eval (the question of the eval and its two labels), then the last line. Each value is one line of 1-300 characters. core does not start when a value breaks the rule. | |
| `sdk.question.one_eval` and `sdk.question.many_evals` | The first line when the question asks one eval, and when the question asks more than one. | |
| `sdk.question.last_line` | Tells the person how to allow core to store the messages, and asks for a comment. Keep a clear way to say yes, for example "Say store". Without one, the model finds no consent, and core stores no messages. | |
| `sdk.question.subject` | The words that replace `{subject}` in the question of each eval, for example "this run". | |
| `sdk.reply_prompt` | The prompt of the AI model that reads each reply. core adds one line for each eval on offer at the end of the prompt: the name, the question, and the meaning of each label. | |
| `retention` | How many of the newest ratings a destination keeps. | |
| `retention.keep_newest` | The number of the newest ratings that each destination keeps when the `retention` switch of the destination is on. | |
| `write_adapters` | The destinations that core writes each submission to. The destinations are independent: core logs a failure of one destination and continues with the other destinations. If no destination accepts the submission, the request fails with `503`. Each adapter makes a different record, as the top of each file in [`modules/write/adapters/`](./modules/write/adapters/) tells. | |
| `write_adapters.<name>.enabled` | Switches the destination on or off. For a destination that is on but has no values, see [Env](#env-the-secrets-core-reads). | |
| `write_adapters.app_be_psql` and `write_adapters.custom_psql` | Each adapter makes one table row. | |
| `write_adapters.app_be_dynatrace`, `write_adapters.custom_dynatrace` and `write_adapters.bluebox` | Each adapter makes one OTLP log line. | |
| `write_adapters.phoenix` | The adapter makes one span. | |
| `write_adapters.<name>.retention` | `app_be_psql`, `custom_psql` and `phoenix` each have a `retention` switch (see `retention`). With the switch on, `phoenix` deletes each old trace in its project. Thus, give RateXp a Phoenix project of its own. The OTLP destinations never delete. | |
| `write_adapters.<name>.*_env` | The env var that holds one value of the destination: a DSN, a tenant URL, an endpoint, a token, an API key or a project name (for example `token_env: DT_ACCESS_TOKEN`). `app_be_psql` has no `*_env` key, because `app_be_psql` writes to `DATABASE_URL` (see [Env](#env-the-secrets-core-reads)). | |

- **`default_survey_eval`, Eval file:** Each file in `evals/` is one eval. The file name is the
  name of the eval. The plugins send the name with each rating.
- **`default_survey_eval`, eval `question`:** The question of the eval. The plugin replaces
  `{subject}` with "this Claude Code session" in the Claude Code picker, and with "it" in the
  rating panel and the Cursor CLI survey, where one question is for the session and for the
  skill. In the SDK rating question, core replaces `{subject}` with `sdk.question.subject`.
- **`default_survey_eval`, eval `label` and `description`:** The label (with no commas) and the
  description of the `good` answer and of the `bad` answer.
- **`default_survey_eval`, Base file:** core puts each eval file over
  [`evals/base.yaml`](./evals/base.yaml). The base file holds the values that all evals share:
  the True and False labels. An eval file holds only the values that are different. A value in
  the eval file wins over the value in the base file.
- **`default_survey_eval`, New eval:** To start a new eval, copy the base file. `base` itself is
  never an eval.
- **`default_survey_eval`, New question:** A rating keeps only the name of the eval. Thus, a
  survey with a new question needs a new name.
- **`default_survey_eval`, Hook update:** core sends the evals to the plugin at
  `/hook-settings`. Thus, users get a new or a changed eval at the start of their next session,
  with no new install.
- **`model`, Prompts:** The prompt that reads the SDK replies is `sdk.reply_prompt`. The prompt
  of labeling is in the code: you shape what labeling reads with the label groups.
- **`labeling`, Model:** The AI model of `model` selects the values. For a rating, the model
  reads the score, the skill, the eval and the comment. For a stored conversation, the model
  also reads a digest of the masked conversation. core cuts the digest to
  `model.max_input_chars`.
- **`labeling`, Comment:** core masks the personal data in the comment before the model reads
  the comment. core stores the comment as the user typed the comment.
- **`labeling`, Labels that win:** In the dashboards and in the `feedback_with_labels` view, the
  labels of a stored conversation win over the labels of its rating, group by group.
- **`labeling`, No value:** When the input does not tell the value of a group, the label of the
  group stays empty. A rating without a comment and without a stored conversation gets no
  labels.
- **`labeling`, Group names:** 1-40 lowercase letters, digits and `_`, with a letter first. A
  group cannot have the name of a record field or of a filter (for example `agent`, `score` or
  `type`), because each group is a key of the `labels` column, a `ratexp.<group>` attribute and
  a dashboard filter.
- **`labeling`, Limits:** At most 8 groups, and at most 30 values in each group. core does not
  start when a group breaks a rule.
- **`labeling`, After a change:** Deploy the core image and the RateXp app image again, because
  the app image copies `config.yaml`. For each environment, publish the Dynatrace dashboard
  again and deploy the RateXp Dynatrace app again. Stored ratings keep their values.
- **`labeling`, Older words:** In PostgreSQL, migration `006` changes the older words of the
  shipped groups to the words of `config.yaml` (for example `go` to `Go` and `fix` to
  `Bug fix`). Dynatrace and Phoenix keep the older words in older records.
- **`labeling`, Empty labels:** Labeling never stops a save. The labels stay empty in these
  cases: labeling is off, the endpoint is not set, the masks or the model fail, the model takes
  longer than `model.timeout_seconds`, or the conversation is an oversized stub.
- **`sdk.reply_prompt`, Words to keep:** `answers`, `is_rating`, `store` and `"not answered"`.
  core reads the answer of the model back with these words, and does not start when one is
  missing. The prompt is at most 4,000 characters.
- **`sdk.reply_prompt`, Consent:** The rule for `store` in the prompt decides when core keeps
  the messages. core counts `store` only when the model answers exactly `true`.
- **`sdk`, Other languages:** The model reads replies in any language. To ask in another
  language, change the four values of `question`, and the questions and labels of the evals.
  `reply_prompt` can stay in English.
- **`retention`, Deletion:** The destination also keeps the conversations from the same time
  span, and deletes the older ratings and conversations permanently, one time each hour.
- **`retention`, Who deletes:** The retention Function deletes (`retention_function/`). The web
  app of core never deletes. On your machine, the opt-in `retention` profile in Run locally
  deletes.
- **`retention`, Between two runs:** A destination can hold the ratings of up to one hour more
  than `keep_newest`.

## Env: the secrets core reads

`core/.env` holds the secrets and the settings that change for each environment
([example](./.env.example)):

| Variable | What the variable does |
|---|---|
| `DATABASE_URL` / `RATEXP_DB_AUTH` | The PostgreSQL database that `app_be_psql` writes to, and how core authenticates: `password` on your machine, `entra` (Managed Identity) on Azure. |
| `RATEXP_PUBLIC_URL` | The address that core writes into the SDK files that core serves for download. With the address, a downloaded SDK file sends the ratings back to the correct core. |
| `RATEXP_REDACTION_PROVIDER` | Overrides `redaction.provider` for one deployment. |
| `AZURE_OPENAI_ENDPOINT` | The Azure OpenAI account of the AI model (`model` in `config.yaml`). If `AZURE_OPENAI_ENDPOINT` is not set, core does not label ratings and conversations, and does not read SDK replies. Do not set `AZURE_OPENAI_ENDPOINT` under compose, because the container has no Azure identity to call the account. |
| `DT_TENANT_URL` / `DT_ACCESS_TOKEN`, `CUSTOM_PSQL_DSN`, `CUSTOM_DT_TENANT_URL` / `CUSTOM_DT_TOKEN`, `BLUEBOX_OTLP_ENDPOINT` / `BLUEBOX_OTLP_TOKEN`, `PHOENIX_COLLECTOR_ENDPOINT` / `PHOENIX_API_KEY` / `PHOENIX_PROJECT_NAME` | One group for each destination. `config.yaml` names each variable, but never holds the value. If a destination has no value, core skips the destination with a warning and does not fail. |
| `OTEL_RESOURCE_ATTRIBUTES` | The OpenTelemetry attributes on each record that core writes to Dynatrace and Bluebox. Set `deployment.environment.name=prod` or `deployment.environment.name=dev` there. A record without `deployment.environment.name` counts as `prod`. Terraform sets the value on Azure. For the Dynatrace views of each environment, see [View options](../docs/read-the-feedback.md#view-options-where-to-see-the-human-evals). |
| `DT_QUERY_URL` / `DT_DASHBOARD_TOKEN` | The apps host and the token to publish the Dynatrace dashboard. Only `modules/dashboard/publish_to_dynatrace.py` reads `DT_QUERY_URL` and `DT_DASHBOARD_TOKEN`, and the docstring of `publish_to_dynatrace.py` gives the scopes. The running core service never reads `DT_QUERY_URL` or `DT_DASHBOARD_TOKEN`. |

## Tests: how to run them

```bash
uv sync --extra test --extra dynatrace-otlp && uv run pytest
```

- **Mocked:** The tests use no network and no database. The tests also run the hook scripts,
  with a fake `curl`.
- **Rating panel tests:** `test_rating_panel.py` runs `rating-panel.test.tsx` with
  `claude plugin test`, the mod test kit of Claude Code. Without the `claude` CLI, pytest skips
  the rating panel tests and shows no error.
- **SDK:** pytest also runs the shared cases of the Python SDK (`sdk/python/test_ratexp.py`).
  The TypeScript SDK runs the same cases with Node.js 22 or later:

  ```bash
  node --experimental-strip-types --test sdk/typescript/ratexp.test.ts
  ```
- **Dynatrace tests:** Without `dynatrace-otlp`, pytest skips the Dynatrace writer tests and
  shows no error.

## Deploy: how core gets to Azure

- **core:** core is one of the two web apps in the Terraform stack. See
  [Deploy to Azure](../docs/custom-deploy.md#deploy-to-azure-from-zero-to-live).
- **Retention Function:** `Dockerfile.retention` builds the retention Function from this
  folder. For the deploy steps of the retention Function, see
  [Deploy to Azure](../docs/custom-deploy.md#deploy-to-azure-from-zero-to-live).
- **Dynatrace dashboard:** You publish the Dynatrace dashboard manually. The docstring of
  `publish_to_dynatrace.py` in [`modules/dashboard/`](./modules/dashboard/) tells how.

## SDK release: publish to PyPI and npm

The RateXp SDK in [`sdk/`](./sdk/) is the package `ratexp` on PyPI and `@ratexp/ratexp` on
npm. A tag `sdk-v<version>` publishes both:
[`publish-sdk.yml`](../.github/workflows/publish-sdk.yml) checks that the tag matches both
versions, runs the shared cases, and publishes with trusted publishing. No token is stored in
GitHub.

1. **One version:** Set the same version in `sdk/python/ratexp.py` (`__version__`) and in
   `sdk/typescript/package.json` (`version`). A test fails when the two are not the same.
   - **Package READMEs:** The README of each package carries the "Agent developers" quick
     start of the root `README.md`. Change the quick start there only.
     [`sdk/base/copy_readme_quick_start.py`](./sdk/base/copy_readme_quick_start.py) copies it
     into the package READMEs: npm's `prepack` and the release run the script, and CI fails
     when a copy is stale.
2. **One-time setup, PyPI:** Make an account on [pypi.org](https://pypi.org). Under Your
   projects, Publishing, add a pending publisher: project `ratexp`, owner `HikmetB1`,
   repository `RateXp`, workflow `publish-sdk.yml`, environment `pypi`.
3. **One-time setup, npm:** Make an account on [npmjs.com](https://www.npmjs.com), and add
   the organization `ratexp`. Publish the first version from your machine, in a terminal: in
   `sdk/typescript`, run `npm login`, then `npm publish --access public`. Then, in the
   settings of the package `@ratexp/ratexp`, add a trusted publisher: GitHub Actions, owner
   `HikmetB1`, repository `RateXp`, workflow `publish-sdk.yml`, environment `npm`.
4. **Release:** Push the tag, for example `git tag sdk-v0.1.0` and
   `git push origin sdk-v0.1.0`. A version that a registry already has is skipped, so the
   first version from step 3 goes to PyPI only, and each later version goes to both.
