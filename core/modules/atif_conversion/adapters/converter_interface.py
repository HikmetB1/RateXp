"""The interface every message converter adapter implements.

An agent that uses the RateXp SDK keeps its conversation as the message list it sends to
its model, in the shape of that model's API. One adapter in this package converts one
shape: convert_openai_messages.py the OpenAI Chat Completions shape,
convert_anthropic_messages.py the Anthropic Messages shape. An adapter only recognizes its shape and turns the messages into
ATIF steps; ../convert_to_atif.py picks the adapter and builds the ATIF around the steps.

To add a shape: drop a ``convert_<shape>_messages.py`` here with a class implementing both
methods, and add it to ``CONVERTERS`` in ../convert_to_atif.py.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class MessageConverter(Protocol):
    def recognizes(self, messages: list) -> bool:
        """True when every message in `messages` has this adapter's shape."""
        ...

    def convert_steps(self, messages: list) -> list[dict]:
        """The ATIF steps of `messages`, in order, without step_id: each step a dict with
        a `source` ("user", "agent" or "system") and at least one of `message`,
        `reasoning_content`, `tool_calls` and `observation`."""
        ...
