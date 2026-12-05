# ratexp: the RateXp SDK for Python

Qualify your own agent with human evals. At the end of a run, your agent asks its users the
human evals where the run happened: in the chat, on the pull request or on the Jira ticket.
They answer in their own words, and you see what your agent does well and what to improve.

```bash
pip install ratexp
```

<!-- example:start: copied from the root README.md by ../base/copy_readme_example.py; edit it there -->
```python
from ratexp import RateXp

rx = RateXp(agent="acme-review-bot")

# At the end of the run: post the question where the person is.
post_comment(rx.rating_question())

# When the person replies:
rating = rx.send_reply(reply_text, session_id="pr-42", messages=messages)
if rating is None:
    ...  # The reply answers no eval: handle the reply as usual.
```
<!-- example:end -->

- **Core:** The SDK sends the ratings to the hosted RateXp core. To use your own core, set
  the `RATEXP_URL` environment variable, or give `RateXp(agent, core_url=...)`.
- **Requirements:** Python 3.9 or later. No dependencies.
- **Guide:** [SDK: qualify your agent with human evals](https://ratexp-core.azurewebsites.net/guide/docs/sdk/).
- **License:** The [RateXp Source Available License 1.0](./LICENSE). RateXp is not open
  source.
