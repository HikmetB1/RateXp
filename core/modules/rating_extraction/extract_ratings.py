"""Take the ratings out of a person's answer in their own words: good, bad or no answer for
each eval, and yes or no to storing the messages.

An agent that uses the RateXp SDK posts the rating question where the person already is -
a chat, a pull request, a Jira ticket - and passes the person's reply on with the SDK (see
core/sdk/). ``rating_question_text`` writes the question for the evals on offer, in the
words of config.yaml ``sdk.question``; the person answers any of them in their own words
and any language. The AI model (modules/ai_model_call/call_ai_model.py) takes the ratings out of every
reply, in one call that returns a fixed shape. The reply itself is the rating's comment, unfiltered; the
caller stores it.

The model's instructions are config.yaml ``sdk.reply_prompt``, with one line per eval on
offer added here. The schema the answer is held to stays here. Like labeling, the model
reads the reply PII-masked. Consent is fail-closed: store counts only when the model's
answer is literally true.
"""

from __future__ import annotations

from typing import NamedTuple

from load_config import (
    MODEL_MAX_INPUT_CHARS,
    NOT_ANSWERED,
    SDK_ENABLED,
    SDK_QUESTION,
    SDK_REPLY_PROMPT,
    Eval,
)
from modules.ai_model_call.call_ai_model import call_ai_model, is_ai_model_on
from modules.redaction.redact_trajectory import redact_text


class ExtractedRatings(NamedTuple):
    """answers maps each answered eval to True for its good label and False for its bad
    one; store is True when the person allowed storing the agent's messages."""

    answers: dict[str, bool]
    store: bool


def is_rating_extraction_on() -> bool:
    """True when config.yaml sdk.enabled is on and the AI model's endpoint is set."""
    return bool(SDK_ENABLED and is_ai_model_on())


def _question(survey: Eval) -> str:
    # The hooks put the session or the skill in place of {subject}; here config.yaml
    # sdk.question.subject goes there.
    return survey.question.replace("{subject}", SDK_QUESTION.subject)


def rating_question_text(evals: dict[str, Eval]) -> str:
    """The question to post: the first line, one line per eval on offer, then the last line,
    which asks how to share and for a comment."""
    head = SDK_QUESTION.many_evals if len(evals) > 1 else SDK_QUESTION.one_eval
    lines = [f"- {_question(s)} {s.good_label} / {s.bad_label}" for s in evals.values()]
    return "\n".join([head, *lines, SDK_QUESTION.last_line])


def _instructions(evals: dict[str, Eval]) -> str:
    lines = [
        f"- {name}: {_question(s)} {s.good_label} means: {s.good_description} "
        f"{s.bad_label} means: {s.bad_description}"
        for name, s in evals.items()
    ]
    return "\n".join([SDK_REPLY_PROMPT, *lines])


def _schema(evals: dict[str, Eval]) -> dict:
    labels = {name: [s.good_label, s.bad_label, NOT_ANSWERED] for name, s in evals.items()}
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["is_rating", "store", "answers"],
        "properties": {
            "is_rating": {"type": "boolean"},
            "store": {"type": "boolean"},
            "answers": {
                "type": "object",
                "additionalProperties": False,
                "required": list(labels),
                "properties": {
                    name: {"type": "string", "enum": values} for name, values in labels.items()
                },
            },
        },
    }


def extract_ratings(reply: str, evals: dict[str, Eval]) -> ExtractedRatings | None:
    """The answers in `reply` to the evals on offer, or None when the reply answers none.

    Costs one AI model call, plus masking the reply; raises when either fails, or when
    the model answers off the labels.
    """
    reply = reply.strip()
    if not reply:
        return None
    answer = call_ai_model(
        _instructions(evals),
        redact_text(reply[:MODEL_MAX_INPUT_CHARS]),
        "rating_reply",
        _schema(evals),
    )
    answers: dict[str, bool] = {}
    for name, survey in evals.items():
        picked = answer["answers"][name]
        # The schema already holds the model to the labels; this catches it if it didn't.
        if picked not in (survey.good_label, survey.bad_label, NOT_ANSWERED):
            raise ValueError(f"answer for {name} is off the labels: {picked!r}")
        if picked != NOT_ANSWERED:
            answers[name] = picked == survey.good_label
    if answer["is_rating"] is not True or not answers:
        return None
    return ExtractedRatings(answers, answer["store"] is True)
