"""RateXp SDK: qualify your agent with human evals, asked where the run happened.

Install it with pip, or put ratexp in requirements.txt:

    pip install ratexp

Or download this one file from your RateXp core, with the address of that core inside:

    curl -fsSL https://ratexp-core.azurewebsites.net/sdk/python/ratexp.py -o ratexp.py

At the end of a run, your agent posts the rating question where the person is (the chat,
the pull request, the Jira ticket). The person answers any of the evals in their own words.
Then your agent sends the reply to RateXp, with the chat history:

    from ratexp import RateXp

    rx = RateXp(agent="pr-review-agent")
    post_comment(rx.rating_question())  # every eval of core, or rating_question([...])
    ...  # the person replies, for example "satisfied yes, store, great review"
    rating = rx.send_reply(reply_text, session_id="pr-42", messages=messages)
    if rating is None:
        ...  # the reply answers no eval: handle the reply as usual

The SDK talks to the hosted core, or to the core in the RATEXP_URL environment variable, or
to the core_url you give RateXp. Python 3.9 or later, standard library only. The guide:
https://ratexp-core.azurewebsites.net/guide/docs/sdk/
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass

__version__ = "0.1.1"

# The core to talk to when neither core_url nor RATEXP_URL names one: the hosted core. A
# download from a core holds that core's address here instead.
CORE_URL = "https://ratexp-core.azurewebsites.net"


@dataclass(frozen=True)
class Rating:
    """The ratings in a person's reply. answers maps each eval that the person answered to
    True for its good answer (for example True) and False for its bad one; store is True
    when the person allowed RateXp to store the run's messages; comment is the whole reply."""

    answers: dict[str, bool]
    store: bool
    comment: str


class RateXpError(Exception):
    """RateXp core did not take a request. status is core's HTTP status, or 0 when core did
    not answer."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(f"RateXp core answered {status}: {detail}")
        self.status = status
        self.detail = detail


class RateXp:
    """Asks for and sends the ratings of one agent, named by `agent` on the dashboard."""

    def __init__(
        self, agent: str, core_url: str | None = None, timeout_seconds: float = 30
    ) -> None:
        self.agent = agent
        self.core_url = (core_url or os.environ.get("RATEXP_URL") or CORE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds

    def evals(self) -> dict:
        """The evals of core: {"default_eval": <name>, "evals": [{"name", "question",
        "good_label", "good_description", "bad_label", "bad_description"}, ...]}. One HTTP
        call."""
        return self._call("GET", "/evals")

    def rating_question(self, evals: list[str] | None = None) -> str:
        """The text for your agent to post: one line for each eval named in `evals`, or for
        every eval of core, then how to share and comment. One HTTP call."""
        query = f"?{urllib.parse.urlencode({'evals': evals}, doseq=True)}" if evals else ""
        return self._call("GET", f"/rating-question{query}")["text"]

    def send_reply(
        self,
        reply: str,
        *,
        session_id: str,
        messages: list | None = None,
        evals: list[str] | None = None,
        skill_name: str | None = None,
    ) -> Rating | None:
        """Send the person's reply to the rating question; give the same `evals` as to
        rating_question. core reads the reply and stores one rating for each eval answered.
        Returns None when the reply answers no eval. When the reply says store, also sends
        `messages`, your agent's message list, with each rating. One HTTP call, plus one for
        each rating when the messages go along."""
        fields = self._run_fields(session_id, skill_name)
        body = {**fields, "request_id": str(uuid.uuid4()), "reply": reply}
        if evals:
            body["evals"] = list(evals)
        answer = self._call("POST", "/reply", body)
        if answer["rating"] is None:
            return None
        rating = Rating(**answer["rating"])
        if rating.store and messages:
            for eval_name, value in rating.answers.items():
                rated = self._rated(eval_name, value, rating.comment)
                # The request_id core gave this rating, so a repeat stores nothing twice.
                rated["request_id"] = answer["request_ids"][eval_name]
                self._call("POST", "/transcript", {**fields, **rated, "messages": messages})
        return rating

    def send_rating(
        self,
        answers: dict[str, bool],
        *,
        session_id: str,
        comment: str | None = None,
        store: bool = False,
        messages: list | None = None,
        skill_name: str | None = None,
    ) -> None:
        """Store the answers that your own buttons collected: `answers` maps each eval name to
        True for its good answer and False for its bad one. One rating for each eval, with
        the same comment. When `store` is True, also sends `messages` with each rating; set
        it only when the person allowed it. One HTTP call per eval, two with the messages."""
        fields = self._run_fields(session_id, skill_name)
        for eval_name, value in answers.items():
            # One request_id for the rating and its messages, so a repeat stores nothing twice.
            rated = {**self._rated(eval_name, value, comment), "request_id": str(uuid.uuid4())}
            self._call("POST", "/feedback", {**fields, **rated})
            if store and messages:
                self._call("POST", "/transcript", {**fields, **rated, "messages": messages})

    def _run_fields(self, session_id: str, skill_name: str | None) -> dict:
        fields = {"agent": self.agent, "session_id": session_id}
        if skill_name:
            fields["skill_name"] = skill_name
        return fields

    @staticmethod
    def _rated(eval_name: str, value: bool, comment: str | None) -> dict:
        # The messages carry the rating too: core labels them with it.
        return {"eval_name": eval_name, "score": 1 if value else 2, "comment": comment}

    def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        data = None if body is None else json.dumps(body).encode()
        headers = {} if data is None else {"Content-Type": "application/json"}
        request = urllib.request.Request(
            self.core_url + path, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as e:
            raise RateXpError(e.code, e.read().decode("utf-8", "replace")) from e
        except OSError as e:  # no connection, or no answer in time
            raise RateXpError(0, str(e)) from e
