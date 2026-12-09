"""An agent's message list becomes ATIF: each shape through its own reader adapter."""

from __future__ import annotations

import pytest
from load_config import SCHEMA_VERSION
from modules.atif_conversion.adapters.convert_anthropic_messages import AnthropicMessagesConverter
from modules.atif_conversion.adapters.convert_openai_messages import OpenAIMessagesConverter
from modules.atif_conversion.adapters.converter_interface import MessageConverter
from modules.atif_conversion.convert_to_atif import CONVERTERS, convert_to_atif

# A pull request review in the OpenAI Chat Completions shape.
OPENAI_REVIEW = [
    {"role": "system", "content": "You review pull requests."},
    {"role": "user", "content": "Review PR #42: add login\n+ query = f'... {name}'"},
    {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_1",
                "type": "function",
                "function": {"name": "read_file", "arguments": '{"path": "login.py"}'},
            }
        ],
    },
    {"role": "tool", "tool_call_id": "call_1", "content": "def login(name): ..."},
    {"role": "assistant", "content": [{"type": "text", "text": "1 issue: SQL injection."}]},
]

# The same review in the Anthropic Messages shape, with the model's thinking.
ANTHROPIC_REVIEW = [
    {"role": "user", "content": "Review PR #42: add login\n+ query = f'... {name}'"},
    {
        "role": "assistant",
        "content": [
            {"type": "thinking", "thinking": "Check how the query is built."},
            {
                "type": "tool_use",
                "id": "toolu_1",
                "name": "read_file",
                "input": {"path": "login.py"},
            },
        ],
    },
    {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": "toolu_1", "content": "def login(name): ..."}
        ],
    },
    {"role": "assistant", "content": [{"type": "text", "text": "1 issue: SQL injection."}]},
]


def _steps(atif: dict) -> list[dict]:
    return [{k: v for k, v in step.items() if k != "step_id"} for step in atif["steps"]]


def test_every_reader_implements_the_interface():
    assert all(isinstance(reader, MessageConverter) for reader in CONVERTERS)


def test_an_openai_review_becomes_its_steps_in_order():
    atif = convert_to_atif(OPENAI_REVIEW, session_id="pr-42", agent="pr-review-agent gpt-5")
    assert _steps(atif) == [
        {"source": "system", "message": "You review pull requests."},
        {"source": "user", "message": "Review PR #42: add login\n+ query = f'... {name}'"},
        {
            "source": "agent",
            "tool_calls": [
                {"tool_call_id": "call_1", "name": "read_file", "arguments": {"path": "login.py"}}
            ],
        },
        {"source": "system", "observation": "def login(name): ..."},
        {"source": "agent", "message": "1 issue: SQL injection."},
    ]
    assert [step["step_id"] for step in atif["steps"]] == [1, 2, 3, 4, 5]


def test_an_anthropic_review_keeps_the_thinking_and_the_tool_result():
    atif = convert_to_atif(ANTHROPIC_REVIEW, session_id="pr-42", agent="pr-review-agent")
    assert _steps(atif) == [
        {"source": "user", "message": "Review PR #42: add login\n+ query = f'... {name}'"},
        {
            "source": "agent",
            "reasoning_content": "Check how the query is built.",
            "tool_calls": [
                {"tool_call_id": "toolu_1", "name": "read_file", "arguments": {"path": "login.py"}}
            ],
        },
        {"source": "system", "observation": "def login(name): ..."},
        {"source": "agent", "message": "1 issue: SQL injection."},
    ]


def test_the_atif_around_the_steps_is_the_same_as_for_a_coding_agent():
    atif = convert_to_atif(OPENAI_REVIEW, session_id="pr-42", agent="pr-review-agent gpt-5")
    assert atif["schema_version"] == SCHEMA_VERSION
    assert atif["session_id"] == "pr-42"
    assert atif["agent"] == {"name": "pr-review-agent", "model_name": "gpt-5"}
    # A message list carries no token usage: unknown, not zero.
    assert atif["final_metrics"] == {
        "total_prompt_tokens": None,
        "total_completion_tokens": None,
        "total_cached_tokens": None,
        "total_steps": 5,
    }


def test_an_agent_name_without_a_model_has_no_model_name():
    atif = convert_to_atif(ANTHROPIC_REVIEW, session_id=None, agent="pr-review-agent")
    assert atif["agent"] == {"name": "pr-review-agent", "model_name": None}


def test_a_plain_chat_reads_the_same_in_both_shapes():
    chat = [{"role": "user", "content": "Plan a trip"}, {"role": "assistant", "content": "Day 1"}]
    expected = [
        {"source": "user", "message": "Plan a trip"},
        {"source": "agent", "message": "Day 1"},
    ]
    assert OpenAIMessagesConverter().convert_steps(chat) == expected
    assert AnthropicMessagesConverter().convert_steps(chat) == expected
    assert _steps(convert_to_atif(chat, session_id=None, agent="bot")) == expected


@pytest.mark.parametrize(
    "messages, reader",
    [
        (OPENAI_REVIEW, OpenAIMessagesConverter),
        (ANTHROPIC_REVIEW, AnthropicMessagesConverter),
        # A tool call beside the content is OpenAI's, even with user and assistant only.
        (OPENAI_REVIEW[1:3], OpenAIMessagesConverter),
    ],
)
def test_each_shape_goes_to_its_own_reader(messages, reader):
    assert type(next(r for r in CONVERTERS if r.recognizes(messages))) is reader


def test_arguments_that_are_not_json_stay_as_the_string():
    messages = [
        {
            "role": "assistant",
            "tool_calls": [{"id": "c", "function": {"name": "run", "arguments": "ls -la"}}],
        }
    ]
    step = convert_to_atif(messages, session_id=None, agent="bot")["steps"][0]
    assert step["tool_calls"][0]["arguments"] == "ls -la"


@pytest.mark.parametrize(
    "messages",
    [
        [],
        "not a list",
        [{"role": "model", "parts": [{"text": "hi"}]}],  # a shape core does not read
        [{"content": "no role"}],
    ],
)
def test_a_list_that_is_empty_or_in_no_known_shape_is_refused(messages):
    with pytest.raises(ValueError):
        convert_to_atif(messages, session_id=None, agent="bot")
