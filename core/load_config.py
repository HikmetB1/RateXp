"""Loads runtime config from config.yaml, and the evals from evals/.

Resolved relative to this file so the working directory doesn't matter. Every
key is required - no in-code fallbacks, so a missing key fails loudly at startup.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import NamedTuple

import yaml

_HERE = Path(__file__).resolve().parent
_CONFIG_FILE = _HERE / "config.yaml"
_config: dict = yaml.safe_load(_CONFIG_FILE.read_text(encoding="utf-8")) or {}


def _require(key: str):
    if key not in _config:
        raise RuntimeError(f"config.yaml is missing required key: {key!r}")
    return _config[key]


def _require_in(parent: dict, parent_name: str, key: str):
    if not isinstance(parent, dict) or key not in parent:
        raise RuntimeError(f"config.yaml is missing required key: {parent_name}.{key!r}")
    return parent[key]


SCHEMA_VERSION: str = _require("schema_version")
MAX_BODY_BYTES: int = _require("max_body_bytes")
MAX_TRANSCRIPT_BYTES: int = _require("max_transcript_bytes")
RATE_LIMIT_PER_MINUTE: int = _require("rate_limit_per_minute")
DEFAULT_SURVEY_EVERY: int = _require("default_survey_every")
if DEFAULT_SURVEY_EVERY < 1:
    raise RuntimeError(f"default_survey_every must be >= 1, got {DEFAULT_SURVEY_EVERY}")


class Eval(NamedTuple):
    """One survey: its question, and the label and description of each answer.

    The plugin's hooks read these fields by these names, in this order, right after the
    eval's name (see api/serve_http.py). So a field is added, moved or renamed only
    together with the hooks.
    """

    question: str
    good_label: str
    good_description: str
    bad_label: str
    bad_description: str


# An eval's name. The Cursor agent hands it to the plugin's hook script as one word.
_EVAL_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
# What every eval shares, in evals/<this>.yaml; never an eval itself, so the name is taken.
_BASE_EVAL = "base"


def _eval_text(source: str, field: str, value, limit: int) -> str:
    """One piece of an eval's wording: a single line of text, at most `limit` long."""
    if not isinstance(value, str) or not value.strip():
        # YAML reads a bare yes, no, true or false as a boolean, and a leading { as a mapping.
        raise RuntimeError(
            f"{source}: {field} must be text - quote a yes, no, true, false or {{..."
        )
    if len(value) > limit or value != value.strip() or re.search(r"[\x00-\x1f\x7f]", value):
        raise RuntimeError(f"{source}: {field} must be one line of at most {limit} characters")
    return value


def _laid_over(base, own):
    """`own` laid over `base`: key by key where both are mappings, else `own` as it is."""
    if isinstance(base, dict) and isinstance(own, dict):
        return {**base, **{key: _laid_over(base.get(key), value) for key, value in own.items()}}
    return own


def load_evals(folder: Path) -> dict[str, Eval]:
    """Every eval in `folder`, by name: its file's name, which each rating carries.

    Each file is laid over the folder's base.yaml, when it has one, so an eval writes only
    what differs from the base; a value it does write wins over the base's.
    """
    base_path = folder / f"{_BASE_EVAL}.yaml"
    # No base, or one holding only comments (read as None), shares nothing.
    base = (
        yaml.safe_load(base_path.read_text(encoding="utf-8")) if base_path.is_file() else None
    ) or {}
    if not isinstance(base, dict):
        raise RuntimeError(f"evals/{base_path.name}: must hold the fields every eval shares")
    evals: dict[str, Eval] = {}
    for path in sorted(folder.glob("*.yaml")):
        if path == base_path:
            continue
        source = f"evals/{path.name}"
        if not _EVAL_NAME.fullmatch(path.stem):
            raise RuntimeError(f"{source}: an eval's name is lowercase letters, digits and -")
        survey = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(survey, dict):
            raise RuntimeError(f"{source}: must hold a question, good and bad")
        survey = _laid_over(base, survey)
        question = _eval_text(source, "question", survey.get("question"), 300)
        answers: list[str] = []
        for answer in ("good", "bad"):
            given = survey.get(answer)
            if not isinstance(given, dict):
                raise RuntimeError(f"{source}: {answer} must hold a label and a description")
            label = _eval_text(source, f"{answer}.label", given.get("label"), 40)
            # Claude Code hands back the ticked labels joined by ", ", quoting any
            # label that holds a comma - a label with either could not be read back.
            if "," in label or '"' in label:
                raise RuntimeError(f"{source}: {answer}.label may not hold a comma or a quote")
            description = _eval_text(source, f"{answer}.description", given.get("description"), 200)
            answers += [label, description]
        if answers[0] == answers[2]:
            raise RuntimeError(f"{source}: good and bad need different labels")
        evals[path.stem] = Eval(question, *answers)
    if not evals:
        raise RuntimeError(f"{folder} holds no eval - add one as <name>.yaml")
    return evals


# The surveys a rating can answer, sent to the plugin's hooks at /hook-settings.
EVALS: dict[str, Eval] = load_evals(_HERE / "evals")
# The one the Claude Code picker asks, where Claude Code has no rating panel.
DEFAULT_SURVEY_EVAL: str = _require("default_survey_eval")
if DEFAULT_SURVEY_EVAL not in EVALS:
    raise RuntimeError(
        f"default_survey_eval {DEFAULT_SURVEY_EVAL!r} is not in evals/ - pick one of {list(EVALS)}"
    )

# PII redaction config (see modules/redaction/).
_REDACTION: dict = _require("redaction")
REDACTION_ENABLED: bool = bool(_require_in(_REDACTION, "redaction", "enabled"))
# Which adapter handles redaction: "presidio" (self-hosted) or "azure" (AI Language).
# RATEXP_REDACTION_PROVIDER overrides config.yaml so a deployment can flip provider
# without a rebuild (both adapters' deps ship in the image).
_REDACTION_PROVIDER_ENV = os.getenv("RATEXP_REDACTION_PROVIDER")
REDACTION_PROVIDER: str = (
    (
        _REDACTION_PROVIDER_ENV
        if _REDACTION_PROVIDER_ENV is not None
        else str(_require_in(_REDACTION, "redaction", "provider"))
    )
    .strip()
    .lower()
)
if REDACTION_PROVIDER not in ("presidio", "azure"):
    raise RuntimeError(
        f"redaction provider must be 'presidio' or 'azure', got {REDACTION_PROVIDER!r}"
    )
# Azure AI Language endpoint - required only when provider is "azure".
REDACTION_ENDPOINT: str = str(_REDACTION.get("azure_endpoint") or "")
if REDACTION_ENABLED and REDACTION_PROVIDER == "azure" and not REDACTION_ENDPOINT:
    raise RuntimeError("redaction.provider is 'azure' but redaction.azure_endpoint is empty")
_REDACTION_LANGUAGES = _require_in(_REDACTION, "redaction", "languages")
if not isinstance(_REDACTION_LANGUAGES, list) or not _REDACTION_LANGUAGES:
    raise RuntimeError("config.yaml redaction.languages must be a non-empty list")
# Accepted PII languages; the first is the fallback when detection misses.
REDACTION_LANGUAGES: list[str] = [str(x) for x in _REDACTION_LANGUAGES]
REDACTION_LANGUAGE: str = REDACTION_LANGUAGES[0]

# The AI model that labeling and SDK replies share (see modules/ai_model_call/).
_MODEL: dict = _require("model")
# Set per deployment, so read from the env var this names rather than the file.
MODEL_ENDPOINT: str = os.environ.get(str(_require_in(_MODEL, "model", "endpoint_env")), "").strip()
MODEL_DEPLOYMENT: str = str(_require_in(_MODEL, "model", "deployment"))
MODEL_API_VERSION: str = str(_require_in(_MODEL, "model", "api_version"))
MODEL_TIMEOUT_SECONDS: float = float(_require_in(_MODEL, "model", "timeout_seconds"))
MODEL_MAX_INPUT_CHARS: int = int(_require_in(_MODEL, "model", "max_input_chars"))

# Trajectory labeling (see modules/labeling/).
_LABELING: dict = _require("labeling")
LABELING_ENABLED: bool = bool(_require_in(_LABELING, "labeling", "enabled"))

# More groups or values make the small model less accurate, each call dearer and the
# dashboards' filter row longer.
MAX_LABEL_GROUPS = 8
MAX_LABEL_VALUES = 30
# What the model answers, and the dashboards show, for a group it cannot tell.
NO_LABEL = "(none)"
_LABEL_GROUP_NAME = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
# A group is a key in the labels column, a ratexp.<group> attribute and a dashboard filter
# beside the fields and filters every record already has, so it may not take their names.
_RESERVED_LABEL_GROUP_NAMES = frozenset(
    {
        "type", "skill", "agent", "eval", "since", "limit",
        "id", "name", "created_at", "session_id", "skill_name", "eval_name", "score",
        "rating", "comment", "request_id", "record_type", "schema_version", "atif", "labels",
        "conversation", "steps", "tool_calls", "prompt_tokens", "cached_tokens",
        "completion_tokens", "model",
    }
)  # fmt: skip


class LabelGroup(NamedTuple):
    """One group of config.yaml labeling.groups."""

    means: str  # what the group tells about a rating, as the model reads it
    values: dict[str, str]  # every value -> its description ("" when it has none)
    when_good: tuple[str, ...]  # a split group's values for a good rating; () when not split
    when_bad: tuple[str, ...]  # a split group's values for a bad rating; () when not split

    def values_for(self, score: int | None) -> list[str]:
        """The values a rating with `score` may get: one side of a split group when the
        rating is good (1) or bad (2), else every value."""
        if score == 1 and self.when_good:
            return list(self.when_good)
        if score == 2 and self.when_bad:
            return list(self.when_bad)
        return list(self.values)


def _load_label_values(raw, where: str) -> dict[str, str]:
    """A list of values, or a mapping of value: description, as value -> description."""
    if isinstance(raw, dict):
        pairs = list(raw.items())
    elif isinstance(raw, list):
        pairs = [(value, None) for value in raw]
    else:
        pairs = []
    if not pairs:
        raise RuntimeError(
            f"config.yaml {where} must be a list of values or a mapping of value: description"
        )
    values: dict[str, str] = {}
    for value, description in pairs:
        if not isinstance(value, str) or not value.strip() or len(value) > 40:
            raise RuntimeError(f"config.yaml {where}: {value!r} is not a value of 1-40 characters")
        if value == NO_LABEL or value in values:
            raise RuntimeError(f"config.yaml {where}: {value!r} is reserved or listed twice")
        if description is not None and not isinstance(description, str):
            raise RuntimeError(f"config.yaml {where}.{value} must be a one-line description")
        values[value] = (description or "").strip()
    return values


def load_label_groups(groups) -> dict[str, LabelGroup]:
    """config.yaml labeling.groups, checked: 1 to MAX_LABEL_GROUPS groups, each with a free
    name, a `means` line, and either `values` or `when_good` and `when_bad`, of at most
    MAX_LABEL_VALUES values in all."""
    if not isinstance(groups, dict) or not 1 <= len(groups) <= MAX_LABEL_GROUPS:
        raise RuntimeError(f"config.yaml labeling.groups must hold 1-{MAX_LABEL_GROUPS} groups")
    loaded: dict[str, LabelGroup] = {}
    for name, group in groups.items():
        where = f"labeling.groups.{name}"
        if (
            not isinstance(name, str)
            or not _LABEL_GROUP_NAME.match(name)
            or name in _RESERVED_LABEL_GROUP_NAMES
        ):
            raise RuntimeError(
                f"config.yaml {where}: a group name is 1-40 lowercase letters, digits and _, "
                f"starts with a letter, and is none of {sorted(_RESERVED_LABEL_GROUP_NAMES)}"
            )
        means = group.get("means") if isinstance(group, dict) else None
        if not isinstance(means, str) or not means.strip():
            raise RuntimeError(f"config.yaml {where}.means must say what the group tells")
        if set(group) == {"means", "values"}:
            values = _load_label_values(group["values"], f"{where}.values")
            when_good = when_bad = ()
        elif set(group) == {"means", "when_good", "when_bad"}:
            good = _load_label_values(group["when_good"], f"{where}.when_good")
            bad = _load_label_values(group["when_bad"], f"{where}.when_bad")
            if set(good) & set(bad):
                raise RuntimeError(
                    f"config.yaml {where}: {sorted(set(good) & set(bad))} on both sides"
                )
            values = {**good, **bad}
            when_good, when_bad = tuple(good), tuple(bad)
        else:
            raise RuntimeError(
                f"config.yaml {where} needs means and values, or means, when_good and when_bad"
            )
        if len(values) > MAX_LABEL_VALUES:
            raise RuntimeError(f"config.yaml {where} has more than {MAX_LABEL_VALUES} values")
        loaded[name] = LabelGroup(means.strip(), values, when_good, when_bad)
    return loaded


LABEL_GROUPS: dict[str, LabelGroup] = load_label_groups(
    _require_in(_LABELING, "labeling", "groups")
)


class SdkQuestion(NamedTuple):
    """config.yaml sdk.question: the lines core writes around the evals at /rating-question,
    and the words that replace {subject} in each eval's question."""

    one_eval: str
    many_evals: str
    last_line: str
    subject: str


# What the model answers for an eval that a reply to the SDK's question leaves out.
NOT_ANSWERED = "not answered"
# The words sdk.reply_prompt must name: the keys of the model's answer, and NOT_ANSWERED;
# modules/rating_extraction/extract_ratings.py reads the answer back with them.
_REPLY_PROMPT_WORDS = ("answers", "is_rating", "store", f'"{NOT_ANSWERED}"')
_REPLY_PROMPT_MAX_CHARS = 4000

# Replies to the RateXp SDK's rating question (see modules/rating_extraction/).
_SDK: dict = _require("sdk")
SDK_ENABLED: bool = bool(_require_in(_SDK, "sdk", "enabled"))
_SDK_QUESTION = _require_in(_SDK, "sdk", "question")
SDK_QUESTION = SdkQuestion(
    *(
        _eval_text(
            "config.yaml",
            f"sdk.question.{key}",
            _require_in(_SDK_QUESTION, "sdk.question", key),
            300,
        )
        for key in SdkQuestion._fields
    )
)
_reply_prompt = _require_in(_SDK, "sdk", "reply_prompt")
if not isinstance(_reply_prompt, str) or not _reply_prompt.strip():
    raise RuntimeError("config.yaml sdk.reply_prompt must be text")
if len(_reply_prompt) > _REPLY_PROMPT_MAX_CHARS:
    raise RuntimeError(
        f"config.yaml sdk.reply_prompt must be at most {_REPLY_PROMPT_MAX_CHARS} characters"
    )
_missing_words = [word for word in _REPLY_PROMPT_WORDS if word not in _reply_prompt]
if _missing_words:
    raise RuntimeError(
        f"config.yaml sdk.reply_prompt must name {', '.join(_missing_words)}: core reads the "
        "model's answer back with these words"
    )
# The instructions of the model that reads each reply; extract_ratings.py adds the evals.
SDK_REPLY_PROMPT: str = _reply_prompt.strip()

# How many of the newest ratings a write destination with `retention: true` keeps.
KEEP_NEWEST_RATINGS: int = _require_in(_require("retention"), "retention", "keep_newest")
if not isinstance(KEEP_NEWEST_RATINGS, int) or KEEP_NEWEST_RATINGS < 1:
    raise RuntimeError(
        f"retention.keep_newest must be a whole number >= 1, got {KEEP_NEWEST_RATINGS!r}"
    )

# Write adapters (see modules/write/). Each named
# destination must be present with an `enabled` flag; a submission is written to
# every one whose flag is true.
_WRITE_ADAPTERS_RAW = _require("write_adapters")
_WRITE_ADAPTER_NAMES = (
    "app_be_psql",
    "custom_psql",
    "app_be_dynatrace",
    "custom_dynatrace",
    "bluebox",
    "phoenix",
)
# The destinations core can delete from, each with its own `retention` switch.
_DELETING_WRITE_ADAPTERS = ("app_be_psql", "custom_psql", "phoenix")
WRITE_ADAPTERS: dict[str, dict] = {}
for _name in _WRITE_ADAPTER_NAMES:
    _cfg = _require_in(_WRITE_ADAPTERS_RAW, "write_adapters", _name)
    if not isinstance(_cfg, dict) or "enabled" not in _cfg:
        raise RuntimeError(
            f"config.yaml write_adapters.{_name} must be a mapping with an 'enabled' key"
        )
    if _name in _DELETING_WRITE_ADAPTERS:
        _require_in(_cfg, f"write_adapters.{_name}", "retention")
    WRITE_ADAPTERS[_name] = dict(_cfg)
