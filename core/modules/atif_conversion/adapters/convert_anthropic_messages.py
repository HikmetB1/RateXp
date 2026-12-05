"""Convert a message list in the Anthropic Messages shape to ATIF steps (see converter_interface.py).

  {"role": "user", "content": "Review PR #42: <description> <diff>"}
  {"role": "assistant", "content": [
      {"type": "thinking", "thinking": "..."},
      {"type": "tool_use", "id": "toolu_1", "name": "read_file", "input": {"path": "a.py"}}]}
  {"role": "user", "content": [
      {"type": "tool_result", "tool_use_id": "toolu_1", "content": "<file>"}]}
  {"role": "assistant", "content": [{"type": "text", "text": "3 issues: ..."}]}

`content` is a string or a list of typed blocks. The Claude Agent SDK and the Anthropic
client libraries use this shape. The system prompt is a separate API field, not a message.
"""

from __future__ import annotations

# Claude Code's .jsonl carries its messages in this same shape, so the block readers of
# the Claude Code reader apply here unchanged.
from api.build_trajectory import (
    _has_block,
    _observation_from_content,
    _reasoning_from_content,
    _text_from_content,
    _tool_calls_from_content,
)

_ROLES = frozenset({"user", "assistant"})


def _is_anthropic_message(message) -> bool:
    if not isinstance(message, dict) or message.get("role") not in _ROLES:
        return False
    # An OpenAI assistant message carries its tool calls beside the content instead.
    if "tool_calls" in message:
        return False
    content = message.get("content")
    return isinstance(content, str) or (
        isinstance(content, list) and all(isinstance(block, dict) for block in content)
    )


class AnthropicMessagesConverter:
    def recognizes(self, messages: list) -> bool:
        return all(_is_anthropic_message(m) for m in messages)

    def convert_steps(self, messages: list) -> list[dict]:
        steps: list[dict] = []
        for message in messages:
            content = message["content"]
            text = _text_from_content(content)
            if message["role"] == "assistant":
                step: dict = {"source": "agent"}
                if text:
                    step["message"] = text
                reasoning = _reasoning_from_content(content)
                if reasoning:
                    step["reasoning_content"] = reasoning
                tool_calls = _tool_calls_from_content(content)
                if tool_calls:
                    step["tool_calls"] = tool_calls
                if len(step) > 1:
                    steps.append(step)
                continue
            # A user message carries the tool results back to the model.
            observation = _observation_from_content(content)
            if observation is not None and not _has_block(content, "text"):
                steps.append({"source": "system", "observation": observation})
            elif text or observation is not None:
                step = {"source": "user", "message": text}
                if observation is not None:
                    step["observation"] = observation
                steps.append(step)
        return steps
