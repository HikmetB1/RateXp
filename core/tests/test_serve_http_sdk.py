"""The HTTP surface of the RateXp SDK: the served files, GET /evals, GET /rating-question,
POST /reply and POST /transcript with a message list.

`client`, `captured_writes` and `no_destination_accepts` come from conftest.py.
"""

from __future__ import annotations

import pytest
from api import serve_http
from api.record_schemas import Feedback, Transcript
from load_config import DEFAULT_SURVEY_EVAL, EVALS
from modules.rating_extraction.extract_ratings import ExtractedRatings, rating_question_text

SDK_FILES = ("/sdk/python/ratexp.py", "/sdk/typescript/ratexp.ts")
REPLY = {"agent": "acme-review-bot", "session_id": "pr-42", "request_id": "req-1"}
MESSAGES = [
    {"role": "user", "content": "Review PR #42"},
    {"role": "assistant", "content": "1 issue: SQL injection."},
]


@pytest.mark.parametrize("path", SDK_FILES)
def test_every_downloaded_sdk_file_talks_to_this_core(client, path, monkeypatch):
    # A download works as soon as it is saved, with nothing to configure.
    monkeypatch.setattr(serve_http, "PUBLIC_URL", "https://my-core.example")
    response = client.get(path)
    assert response.status_code == 200
    assert 'https://ratexp-core.azurewebsites.net"' not in response.text
    assert ' = "https://my-core.example"' in response.text


def test_only_the_sdk_files_themselves_are_served(client):
    for path in ("python/test_ratexp.py", "python/pyproject.toml", "base/sdk_cases.json"):
        assert client.get(f"/sdk/{path}").status_code == 404


def test_the_evals_are_listed_with_the_default_and_what_each_answer_means(client):
    body = client.get("/evals").json()
    assert body["default_eval"] == DEFAULT_SURVEY_EVAL
    assert body["evals"] == [{"name": name, **survey._asdict()} for name, survey in EVALS.items()]


def test_the_rating_question_offers_the_named_evals_in_their_order(client):
    names = ["human-task-success", "human-satisfaction"]
    response = client.get("/rating-question", params={"evals": names})
    assert response.status_code == 200
    body = response.json()
    assert body["evals"] == names
    assert body["text"] == rating_question_text({name: EVALS[name] for name in names})


def test_without_evals_the_rating_question_offers_every_eval_with_the_default_first(client):
    body = client.get("/rating-question").json()
    assert body["evals"][0] == DEFAULT_SURVEY_EVAL
    assert sorted(body["evals"]) == sorted(EVALS)


def test_an_unknown_eval_is_refused_with_the_known_ones(client):
    response = client.get("/rating-question", params={"evals": ["human-satisfaction", "nope"]})
    assert response.status_code == 422
    assert "nope" in response.text and "human-task-success" in response.text


@pytest.fixture
def reader(monkeypatch) -> dict:
    """Switch reply reading on against a fake reader; return what it was given and returns."""
    seen: dict = {
        "returns": ExtractedRatings({"human-satisfaction": True, "human-task-success": False}, True)
    }

    def fake_read(reply, evals):
        seen["reply"], seen["evals"] = reply, evals
        if "error" in seen:
            raise seen["error"]
        return seen["returns"]

    monkeypatch.setattr(serve_http, "is_rating_extraction_on", lambda: True)
    monkeypatch.setattr(serve_http, "extract_ratings", fake_read)
    return seen


def test_each_answered_eval_is_stored_as_its_own_rating_with_the_whole_reply(
    client, captured_writes, reader
):
    reply = "satisfied yes, solved no, store, it missed the null check"
    response = client.post("/reply", json={**REPLY, "skill_name": "review", "reply": reply})
    assert response.status_code == 201
    assert response.json() == {
        "rating": {
            "answers": {"human-satisfaction": True, "human-task-success": False},
            "store": True,
            "comment": reply,
        },
        "request_ids": {
            "human-satisfaction": "req-1:human-satisfaction",
            "human-task-success": "req-1:human-task-success",
        },
    }
    assert all(isinstance(record, Feedback) for record in captured_writes)
    assert [
        (r.eval_name, r.score, r.comment, r.request_id, r.agent, r.session_id, r.skill_name)
        for r in captured_writes
    ] == [
        (
            "human-satisfaction",
            1,
            reply,
            "req-1:human-satisfaction",
            "acme-review-bot",
            "pr-42",
            "review",
        ),
        (
            "human-task-success",
            2,
            reply,
            "req-1:human-task-success",
            "acme-review-bot",
            "pr-42",
            "review",
        ),
    ]


def test_the_reply_is_read_against_the_named_evals_or_every_eval(client, captured_writes, reader):
    client.post("/reply", json={**REPLY, "evals": ["human-time-saved"], "reply": "yes"})
    assert list(reader["evals"]) == ["human-time-saved"]
    client.post("/reply", json={**REPLY, "reply": "yes"})
    assert list(reader["evals"])[0] == DEFAULT_SURVEY_EVAL
    assert sorted(reader["evals"]) == sorted(EVALS)


def test_without_a_request_id_core_names_no_request_ids(client, captured_writes, reader):
    response = client.post("/reply", json={"agent": "bot", "session_id": "s", "reply": "yes"})
    assert response.json()["request_ids"] == {
        "human-satisfaction": None,
        "human-task-success": None,
    }
    # core fills in a request_id of its own for each, as for any rating without one.
    assert len({record.request_id for record in captured_writes}) == 2


def test_a_reply_that_answers_no_eval_stores_nothing_and_answers_200(
    client, captured_writes, reader
):
    reader["returns"] = None
    response = client.post("/reply", json={**REPLY, "reply": "what about the tests?"})
    assert response.status_code == 200
    assert response.json() == {"rating": None}
    assert captured_writes == []


def test_without_the_ai_model_a_reply_answers_503(client, captured_writes):
    # conftest.py switches the AI model off.
    response = client.post("/reply", json={**REPLY, "reply": "True store"})
    assert response.status_code == 503
    assert "cannot turn replies into ratings" in response.text
    assert captured_writes == []


def test_with_sdk_switched_off_a_reply_answers_503_even_with_the_ai_model_on(
    client, captured_writes, monkeypatch
):
    from modules.ai_model_call import call_ai_model
    from modules.rating_extraction import extract_ratings as extraction

    monkeypatch.setattr(call_ai_model, "MODEL_ENDPOINT", "https://aoai.example/")
    monkeypatch.setattr(extraction, "SDK_ENABLED", False)
    response = client.post("/reply", json={**REPLY, "reply": "True store"})
    assert response.status_code == 503
    assert "sdk.enabled" in response.text
    assert captured_writes == []


def test_a_reply_to_an_unknown_eval_is_refused_before_it_is_read(client, captured_writes, reader):
    response = client.post("/reply", json={**REPLY, "evals": ["nope"], "reply": "True"})
    assert response.status_code == 422
    assert "reply" not in reader
    assert captured_writes == []


def test_a_reply_without_an_agent_is_refused(client, captured_writes, reader):
    response = client.post("/reply", json={"session_id": "pr-42", "reply": "True"})
    assert response.status_code == 422
    assert captured_writes == []


def test_a_model_that_cannot_read_the_reply_answers_502(client, captured_writes, reader):
    reader["error"] = TimeoutError("model too slow")
    response = client.post("/reply", json={**REPLY, "reply": "yes, loved it"})
    assert response.status_code == 502
    assert captured_writes == []


def test_a_reply_no_destination_accepts_answers_503(client, no_destination_accepts, reader):
    assert client.post("/reply", json={**REPLY, "reply": "True"}).status_code == 503


def test_a_message_list_is_stored_as_atif(client, captured_writes):
    response = client.post(
        "/transcript",
        json={
            **REPLY,
            "agent": "acme-review-bot gpt-5",
            "eval_name": "human-satisfaction",
            "messages": MESSAGES,
        },
    )
    assert response.status_code == 201
    [record] = captured_writes
    assert isinstance(record, Transcript)
    assert record.atif["session_id"] == "pr-42"
    assert record.atif["agent"] == {"name": "acme-review-bot", "model_name": "gpt-5"}
    assert [step["source"] for step in record.atif["steps"]] == ["user", "agent"]


@pytest.mark.parametrize("messages", [[], [{"role": "model", "parts": []}], "Review PR #42"])
def test_a_message_list_core_cannot_read_is_refused(client, captured_writes, messages):
    response = client.post("/transcript", json={**REPLY, "messages": messages})
    assert response.status_code == 422
    assert captured_writes == []
