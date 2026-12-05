"""Reading a person's reply to a rating question with the AI model: the answer to each
eval on offer, consent only when the reply clearly gives it, and a masked reply for the model.

No model is reached: the HTTP call and the token are replaced where a test needs the model.
"""

from __future__ import annotations

import io
import json

import pytest
from load_config import Eval, SdkQuestion
from modules.ai_model_call import call_ai_model
from modules.rating_extraction import extract_ratings as extraction
from modules.rating_extraction.extract_ratings import (
    NOT_ANSWERED,
    ExtractedRatings,
    extract_ratings,
    rating_question_text,
)

ON_OFFER = {
    "human-satisfaction": Eval(
        "Overall, are you satisfied and did it meet your expectations?",
        "True",
        "I'm satisfied; it met my expectations.",
        "False",
        "I'm not satisfied; it fell short of my expectations.",
    ),
    "human-task-success": Eval(
        "Did the agent actually solve what I wanted?",
        "True",
        "It did what I wanted.",
        "False",
        "It missed what I wanted.",
    ),
}


@pytest.fixture
def model(monkeypatch) -> dict:
    """Switch the AI model on against a fake; return what it was sent and will answer."""
    sent: dict = {
        "answer": {
            "is_rating": True,
            "store": True,
            "answers": {"human-satisfaction": "True", "human-task-success": NOT_ANSWERED},
        }
    }

    def fake_urlopen(request, timeout):
        sent["request"] = request
        if "error" in sent:
            raise sent["error"]
        reply = {"choices": [{"message": {"content": json.dumps(sent["answer"])}}]}
        return io.BytesIO(json.dumps(reply).encode())

    monkeypatch.setattr(call_ai_model, "MODEL_ENDPOINT", "https://aoai.example/")
    monkeypatch.setattr(call_ai_model, "_bearer_token", lambda: "tok")
    monkeypatch.setattr(call_ai_model.urllib.request, "urlopen", fake_urlopen)
    return sent


def _body(model) -> dict:
    return json.loads(model["request"].data)


def test_the_question_lists_each_eval_on_offer_with_its_labels():
    assert rating_question_text(ON_OFFER) == (
        "How did this go? Answer any of these:\n"
        "- Overall, are you satisfied and did it meet your expectations? True / False\n"
        "- Did the agent actually solve what I wanted? True / False\n"
        "Say store if I may share what I saw and did, and add any comment."
    )


def test_a_question_with_one_eval_asks_only_that_one():
    survey = Eval("Did {subject} help?", "Yes", "It helped.", "No", "It did not help.")
    assert rating_question_text({"helped": survey}) == (
        "How did this go?\n"
        "- Did this run help? Yes / No\n"
        "Say store if I may share what I saw and did, and add any comment."
    )


def test_the_question_takes_its_words_from_config_yaml(monkeypatch):
    """An admin may reword the question, in any language, in config.yaml sdk.question."""
    monkeypatch.setattr(
        extraction,
        "SDK_QUESTION",
        SdkQuestion(
            one_eval="Wie lief es?",
            many_evals="Wie lief es? Antworte auf eine dieser Fragen:",
            last_line="Sag speichern, wenn ich teilen darf, was ich sah und tat.",
            subject="dieser Lauf",
        ),
    )
    survey = Eval("Hat {subject} geholfen?", "Ja", "Es half.", "Nein", "Es half nicht.")
    assert rating_question_text({"helped": survey}) == (
        "Wie lief es?\n"
        "- Hat dieser Lauf geholfen? Ja / Nein\n"
        "Sag speichern, wenn ich teilen darf, was ich sah und tat."
    )
    assert rating_question_text(ON_OFFER).startswith(
        "Wie lief es? Antworte auf eine dieser Fragen:\n"
    )


def test_the_model_reads_the_reply_against_every_eval_on_offer(model):
    extract_ratings("satisfied yes, store", ON_OFFER)
    body = _body(model)
    instructions = body["messages"][0]["content"]
    for name, survey in ON_OFFER.items():
        assert name in instructions and survey.question in instructions
        assert survey.good_description in instructions and survey.bad_description in instructions
    assert body["messages"][1]["content"] == "satisfied yes, store"
    schema = body["response_format"]["json_schema"]
    assert schema["strict"] is True
    answers = schema["schema"]["properties"]["answers"]
    assert answers["required"] == list(ON_OFFER)
    assert answers["properties"]["human-task-success"]["enum"] == ["True", "False", NOT_ANSWERED]


def test_the_model_gets_the_prompt_from_config_yaml_with_the_evals_after_it(model, monkeypatch):
    """An admin may rewrite the prompt in config.yaml sdk.reply_prompt."""
    monkeypatch.setattr(extraction, "SDK_REPLY_PROMPT", "Lies die Antwort. Die Evals:")
    extract_ratings("ja", ON_OFFER)
    lines = _body(model)["messages"][0]["content"].split("\n")
    assert lines[0] == "Lies die Antwort. Die Evals:"
    assert [line.split(":")[0] for line in lines[1:]] == [f"- {name}" for name in ON_OFFER]


def test_each_answered_eval_maps_to_true_or_false_and_the_rest_drop_out(model):
    model["answer"]["answers"] = {"human-satisfaction": "True", "human-task-success": "False"}
    assert extract_ratings("yes and no, store", ON_OFFER) == ExtractedRatings(
        {"human-satisfaction": True, "human-task-success": False}, True
    )
    model["answer"]["answers"] = {"human-satisfaction": NOT_ANSWERED, "human-task-success": "True"}
    assert extract_ratings("solved it", ON_OFFER) == ExtractedRatings(
        {"human-task-success": True}, True
    )


def test_store_counts_only_when_the_model_says_true(model):
    model["answer"]["store"] = False
    assert extract_ratings("satisfied", ON_OFFER).store is False


@pytest.mark.parametrize(
    "answer",
    [
        {"is_rating": False, "store": False, "answers": {"human-satisfaction": NOT_ANSWERED}},
        # is_rating, but no eval answered: still no rating.
        {
            "is_rating": True,
            "store": True,
            "answers": {"human-satisfaction": NOT_ANSWERED, "human-task-success": NOT_ANSWERED},
        },
        # An answer, but the model says the reply is no rating: fail-closed.
        {"is_rating": False, "store": True, "answers": {"human-satisfaction": "True"}},
    ],
)
def test_a_reply_that_answers_no_eval_is_not_a_rating(model, answer):
    model["answer"] = {
        **answer,
        "answers": {**dict.fromkeys(ON_OFFER, NOT_ANSWERED), **answer["answers"]},
    }
    assert extract_ratings("what about the tests?", ON_OFFER) is None


def test_an_answer_off_the_labels_raises(model):
    model["answer"]["answers"] = {"human-satisfaction": "Maybe", "human-task-success": NOT_ANSWERED}
    with pytest.raises(ValueError, match="off the labels"):
        extract_ratings("maybe", ON_OFFER)


def test_the_model_reads_the_reply_masked(model, monkeypatch):
    monkeypatch.setattr(extraction, "redact_text", lambda text: text.replace("Ann", "<PERSON>"))
    extract_ratings("yes, Ann loved it", ON_OFFER)
    assert _body(model)["messages"][1]["content"] == "yes, <PERSON> loved it"


def test_a_failing_mask_raises_and_sends_nothing(model, monkeypatch):
    def boom(_text):
        raise RuntimeError("redaction down")

    monkeypatch.setattr(extraction, "redact_text", boom)
    with pytest.raises(RuntimeError):
        extract_ratings("yes", ON_OFFER)
    assert "request" not in model


def test_an_empty_reply_is_not_a_rating_and_reaches_no_model(model):
    assert extract_ratings("   ", ON_OFFER) is None
    assert "request" not in model


def test_a_failing_model_raises_so_core_can_say_so(model):
    model["error"] = TimeoutError("read timed out")
    with pytest.raises(TimeoutError):
        extract_ratings("yes, loved it", ON_OFFER)
