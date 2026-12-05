"""Convert a message list in the OpenAI Chat Completions shape to ATIF steps (see converter_interface.py).

  {"role": "system", "content": "You review pull requests."}
  {"role": "user", "content": "Review PR #42: <description> <diff>"}
  {"role": "assistant", "content": null,
   "tool_calls": [{"id": "call_1", "type": "function",
                   "function": {"name": "read_file", "arguments": "{\\"path\\": \\"a.py\\"}"}}]}
  {"role": "tool", "tool_call_id": "call_1", "content": "<file>"}
  {"role": "assistant", "content": "3 issues: ..."}

`content` is a string or a list of parts; only the text parts are kept. Azure OpenAI,
LangChain's ``convert_to_openai_messages`` and most OpenAI-compatible APIs use this shape.
"""

from __future__ import annotations

import json

_ROLES = frozenset({"system", "developer", "user", "assistant", "tool"})


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts = (
        str(part.get("text", ""))
        for part in content
        if isinstance(part, dict) and part.get("type") == "text"
    )
    return "\n".join(part for part in parts if part)


def _tool_calls(message: dict) -> list[dict]:
    calls: list[dict] = []
    for call in message.get("tool_calls") or []:
        function = call.get("function") if isinstance(call, dict) else None
        if not isinstance(function, dict):
            continue
        arguments = function.get("arguments")
        # The API sends the arguments as a JSON string; keep the string when it is not JSON.
        try:
            arguments = json.loads(arguments)
        except (TypeError, ValueError):
            pass
        calls.append(
            {"tool_call_id": call.get("id"), "name": function.get("name"), "arguments": arguments}
        )
    return calls


class OpenAIMessagesConverter:
    def recognizes(self, messages: list) -> bool:
        return all(isinstance(m, dict) and m.get("role") in _ROLES for m in messages)

    def convert_steps(self, messages: list) -> list[dict]:
        steps: list[dict] = []
        for message in messages:
            role = message["role"]
            text = _text(message.get("content"))
            if role == "assistant":
                step: dict = {"source": "agent"}
                if text:
                    step["message"] = text
                tool_calls = _tool_calls(message)
                if tool_calls:
                    step["tool_calls"] = tool_calls
                if len(step) > 1:
                    steps.append(step)
            elif role == "tool":
                steps.append({"source": "system", "observation": text})
            elif text:
                steps.append({"source": "user" if role == "user" else "system", "message": text})
        return steps
