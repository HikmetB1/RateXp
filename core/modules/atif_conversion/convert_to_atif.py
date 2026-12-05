"""Convert an agent's message list into ATIF, with the adapter for its shape.

The RateXp SDK sends the message list that an agent keeps for its model (see
core/sdk/). Each shape has one converter adapter in adapters/; ``convert_to_atif`` picks
the first adapter that recognizes the list and builds around its steps the same ATIF that
api/build_trajectory.py builds from a coding agent's .jsonl.
"""

from __future__ import annotations

from load_config import SCHEMA_VERSION
from modules.atif_conversion.adapters.convert_anthropic_messages import AnthropicMessagesConverter
from modules.atif_conversion.adapters.convert_openai_messages import OpenAIMessagesConverter
from modules.atif_conversion.adapters.converter_interface import MessageConverter

# Anthropic first: a list of plain text messages has both shapes and reads the same either
# way, but a list with a system or tool message, or with tool_calls, is only OpenAI's.
CONVERTERS: tuple[MessageConverter, ...] = (AnthropicMessagesConverter(), OpenAIMessagesConverter())


def convert_to_atif(messages: list, *, session_id: str | None, agent: str | None) -> dict:
    """The ATIF trajectory of `messages`. Raises ValueError when the list is empty or no
    adapter recognizes its shape.

    `agent` is the RateXp agent label, e.g. "acme-review-bot gpt-5"; its second word, if
    any, is the model name, as for the coding agents.
    """
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages must be a non-empty list")
    converter = next((c for c in CONVERTERS if c.recognizes(messages)), None)
    if converter is None:
        raise ValueError(
            "messages are in no shape core reads: use the OpenAI Chat Completions "
            "or the Anthropic Messages shape"
        )
    steps = [{"step_id": n, **step} for n, step in enumerate(converter.convert_steps(messages), 1)]
    harness, _, model_name = (agent or "").partition(" ")
    return {
        "schema_version": SCHEMA_VERSION,
        "session_id": session_id,
        "agent": {"name": harness or "unknown", "model_name": model_name or None},
        "steps": steps,
        # A message list carries no token usage (the API reports it on each response), so
        # the totals are unknown, not zero: a zero would read as a run that cost nothing.
        "final_metrics": {
            "total_prompt_tokens": None,
            "total_completion_tokens": None,
            "total_cached_tokens": None,
            "total_steps": len(steps),
        },
    }
