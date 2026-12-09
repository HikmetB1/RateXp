# The SDK contract: what every language of the RateXp SDK does

The RateXp SDK lets your own agent ask a person for a rating where the run happened: in a
chat, on a pull request, on a Jira ticket. Each language is one file that follows this
contract. pip publishes the file as the package `ratexp`, and npm as `@ratexp/ratexp`; core
also serves the same file for download. The docs page for the users of the SDK is
[docs/sdk.md](../../../docs/sdk.md).

## Files

| File | What it is |
|---|---|
| `base/sdk_contract.md` | This contract. |
| `base/sdk_cases.json` | The shared test cases. The tests of every language run each case. |
| `base/copy_readme_quick_start.py` | Copies the "Agent developers" quick start of the root `README.md` into the README of each package. |
| `python/ratexp.py` | The Python SDK, Python 3.9 or later, standard library only. |
| `python/pyproject.toml`, `python/README.md`, `python/LICENSE` | The PyPI package around `ratexp.py`. |
| `python/test_ratexp.py` | Runs the shared cases against `ratexp.py`. core's `pytest` collects it. |
| `typescript/ratexp.ts` | The TypeScript SDK, Node.js 20 or later, no dependencies. |
| `typescript/package.json`, `typescript/tsconfig.json`, `typescript/README.md`, `typescript/LICENSE` | The npm package: `npm run build` compiles `ratexp.ts` to `dist/`. |
| `typescript/ratexp.test.ts` | Runs the shared cases against `ratexp.ts` with `node --test`. |

## Rules for each language

1. **One file, no dependencies:** The file uses only what the language and its runtime ship.
2. **The core address:** The SDK talks to the address given to the constructor, else to the
   `RATEXP_URL` environment variable, else to the address in the file. The file holds the
   hosted core's address as the literal `"https://ratexp-core.azurewebsites.net"` (with the
   double quotes) one time. core serves the file at `/sdk/<language>/<file>` and puts its
   own address in place of the literal (see `_serve_sdk_file` in `api/serve_http.py`).
3. **Names:** The class is `RateXp`. The calls are `evals`, `rating_question`, `send_reply`
   and `send_rating`, in the naming style of the language (`ratingQuestion` in TypeScript).
   The arguments in `sdk_cases.json` use the Python names; each test runner maps them
   to the names of its language.
4. **One request ID for each rating:** `send_reply` makes a new random `request_id` for its
   `/reply`; core gives each rating it stores its own `request_id` and answers with them.
   `send_rating` makes a new random `request_id` for each rating. The transcript request of
   a rating carries the `request_id` of that rating, so core can drop a repeated request.
5. **Errors:** Any answer from core that is not 2xx, and any failed connection, raises (or
   rejects with) a `RateXpError`. `RateXpError` carries the HTTP status, or 0 when core did
   not answer.
6. **One version:** All languages have the same version number (`__version__` in
   `ratexp.py`, `version` in `package.json`). A tag `sdk-v<version>` publishes them all (see
   `.github/workflows/publish-sdk.yml`). Each package ships the repo's `LICENSE` unchanged.

## The calls

| Call | Returns | HTTP requests to core |
|---|---|---|
| `RateXp(agent, core_url=None, timeout_seconds=30)` | The client | None. |
| `evals()` | The default eval, and each eval with its question and its two answers | `GET /evals`. |
| `rating_question(evals=None)` | The text to post: one line for each eval, then how to share and comment | `GET /rating-question`, with `?evals=<name>&evals=<name>` when names are given. |
| `send_reply(reply, session_id, messages=None, evals=None, skill_name=None)` | The ratings (`answers`, `store`, `comment`), or nothing when the reply answers no eval | `POST /reply`. Then one `POST /transcript` with the messages for each answered eval, only when the reply says `store` and messages were given. |
| `send_rating(answers, session_id, comment=None, store=False, messages=None, skill_name=None)` | Nothing | One `POST /feedback` for each eval in `answers`, with `score` 1 for true and 2 for false. After each, `POST /transcript` with the messages, only when `store` is true and messages were given. |

**Request bodies:** Each `POST` body is JSON with `agent`, `session_id` and `request_id`,
plus `skill_name` only when given. `/reply` adds `reply`, and `evals` only when given.
`/feedback` adds `eval_name`, `score` and `comment`. `/transcript` adds `eval_name`,
`score`, `comment` and `messages`: core labels the messages with the rating. In
`send_reply`, these come from the rating that `/reply` answered with, and the `comment` is
the whole reply.

## Add a programming language

1. Copy the Python or the TypeScript file to `sdk/<language>/` and translate it.
2. Write a test runner that runs every case in `base/sdk_cases.json` against a fake
   core on a local port: the fake core answers with the case's `core_answers` in order and
   records each request. Compare the recorded requests and the result with the case.
3. Package the file for the registry of the language, with the same version and the repo's
   `LICENSE`, and publish it in `.github/workflows/publish-sdk.yml`. Add a tab for the
   language to both steps of the "Agent developers" quick start of the root `README.md`, and
   a tab for the dependency file of the language to step 1. Put
   `<!-- quick-start:start -->` and `<!-- quick-start:end -->` lines in the README of the
   package, and add the README with the two tab labels to `TARGETS` in
   `base/copy_readme_quick_start.py`.
4. Serve the file: add a route next to `get_python_sdk` in `api/serve_http.py`, and a `COPY`
   line next to the other SDK files in `core/Dockerfile`.
5. Run the new tests in `.github/workflows/ci.yml`, and add a tab for the language in
   [docs/sdk.md](../../../docs/sdk.md).
