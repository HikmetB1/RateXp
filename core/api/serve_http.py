"""Serve the plugin's hook settings, the SDK files and the docs site; take feedback, rating
replies and consented transcripts."""

from __future__ import annotations

import json
import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from api.build_trajectory import jsonl_to_atif
from api.ingest_records import ingest_feedback, ingest_transcript
from api.limit_request_rate import RateLimiter
from api.record_schemas import Feedback, Reply, Transcript
from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from load_config import (
    DEFAULT_SURVEY_EVAL,
    DEFAULT_SURVEY_EVERY,
    EVALS,
    MAX_BODY_BYTES,
    RATE_LIMIT_PER_MINUTE,
    Eval,
)
from modules.atif_conversion.convert_to_atif import convert_to_atif
from modules.rating_extraction.extract_ratings import (
    extract_ratings,
    is_rating_extraction_on,
    rating_question_text,
)
from modules.redaction.redact_trajectory import warm_up_redaction
from modules.write.dispatch_to_adapters import WriteError, close_adapters, prepare_adapters
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.formparsers import MultiPartException
from starlette.middleware.base import BaseHTTPMiddleware

# core/, one level up from this package. Resolved from __file__ so the working
# directory doesn't matter.
CORE_DIR = Path(__file__).resolve().parent.parent
# The Claude Code plugin's manifest, in plugins/ beside core/ in the repo. The Dockerfile
# copies it to the same place beside /app, so this path holds in the image too. The Cursor
# plugin always has the same version.
PLUGIN_MANIFEST = CORE_DIR.parent / "plugins" / "claude-code" / ".claude-plugin" / "plugin.json"
# The newest plugin version. A hook from an older plugin shows the user how to update.
PLUGIN_VERSION: str = json.loads(PLUGIN_MANIFEST.read_text(encoding="utf-8"))["version"]
# The RateXp SDK, one file per language, for any agent to ask for a rating where the run
# happened (see sdk/base/sdk_contract.md). pip and npm ship the same files; core serves them
# too, for a download with this core's address inside.
SDK_PY = CORE_DIR / "sdk" / "python" / "ratexp.py"
SDK_TS = CORE_DIR / "sdk" / "typescript" / "ratexp.ts"
# The hosted core's address, a double-quoted literal once in each SDK file: the default that
# pip and npm ship. A download from this core gets this core's own address in its place.
SDK_CORE_URL_LITERAL = '"https://ratexp-core.azurewebsites.net"'
PUBLIC_URL = os.environ.get("RATEXP_PUBLIC_URL", "http://localhost:8000").rstrip("/")

logger = logging.getLogger(__name__)

_limiter = RateLimiter(RATE_LIMIT_PER_MINUTE)
BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Build and prepare the enabled write adapters now, so the PostgreSQL migrations run
    # before the RateXp app reads a table they change. Both are best-effort (a bad adapter
    # is skipped, one that is not ready tries again on its first write), so this never
    # crash-loops at boot.
    try:
        prepare_adapters()
    except Exception:  # noqa: BLE001 - a destination may not be ready at boot
        pass
    # In the background, so core answers /healthz while presidio loads its models.
    threading.Thread(target=warm_up_redaction, name="warm-up-redaction", daemon=True).start()
    yield
    close_adapters()


app = FastAPI(title="ratexp-core", version="1.0.0", lifespan=lifespan)


class SecurityMiddleware(BaseHTTPMiddleware):
    """Caps request body size, rate-limits per client IP, adds safe headers."""

    async def dispatch(self, request: Request, call_next):
        length = request.headers.get("content-length")
        if length is not None and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return PlainTextResponse("request body too large", status_code=413)

        client_ip = (request.client.host if request.client else "") or "unknown"
        if not _limiter.allow(client_ip):
            return PlainTextResponse("rate limit exceeded", status_code=429)

        # Enforce the cap for streamed uploads without Content-Length too.
        if request.method in BODY_METHODS:
            body = bytearray()
            async for chunk in request.stream():
                body += chunk
                if len(body) > MAX_BODY_BYTES:
                    return PlainTextResponse("request body too large", status_code=413)
            # Starlette replays the cached body to the route.
            request._body = bytes(body)

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response


app.add_middleware(SecurityMiddleware)


async def _read_body(request: Request) -> dict:
    """Read JSON (seeder) or text form fields (hook), normalizing an optional score."""
    ct = (request.headers.get("content-type") or "").lower()
    if not ct.startswith(("application/x-www-form-urlencoded", "multipart/form-data")):
        try:
            data = await request.json()
        except (ValueError, RecursionError) as e:  # bad syntax, bad UTF-8, absurd nesting
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "body is not valid JSON"
            ) from e
        if not isinstance(data, dict):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "JSON body must be an object")
        return data
    try:
        # A transcript is one text field and may exceed Starlette's default 1 MiB.
        async with request.form(max_part_size=MAX_BODY_BYTES) as form:
            data = {name: value for name, value in form.multi_items() if isinstance(value, str)}
    except (ValueError, MultiPartException) as e:  # truncated or malformed parts
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "body is not a valid form") from e
    score = data.pop("score", "").strip()
    if score:
        if score not in {"1", "2"}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "score must be 1 or 2")
        data["score"] = int(score)
    return data


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/hook-settings")
def get_hook_settings() -> dict:
    """What the plugin's hooks ask for at session start: the evals, the default eval,
    how many turns pass between surveys, and the newest plugin version."""
    return {
        "plugin_version": PLUGIN_VERSION,
        "every": DEFAULT_SURVEY_EVERY,
        "default_eval": DEFAULT_SURVEY_EVAL,
        "evals": _evals_as_json(),
    }


def _evals_as_json() -> list[dict]:
    return [{"name": name, **survey._asdict()} for name, survey in EVALS.items()]


@app.get("/evals")
def get_evals() -> dict:
    """The evals this core asks, for the SDK: the default eval, and each eval's question
    and its two answers with what they mean."""
    return {"default_eval": DEFAULT_SURVEY_EVAL, "evals": _evals_as_json()}


def _serve_sdk_file(path: Path) -> str:
    """An SDK file, with this core's address as the one it talks to by default."""
    return path.read_text(encoding="utf-8").replace(SDK_CORE_URL_LITERAL, json.dumps(PUBLIC_URL))


@app.get("/sdk/python/ratexp.py", response_class=PlainTextResponse)
def get_python_sdk() -> str:
    """The Python SDK: your own agent asks for a rating where the run happened."""
    return _serve_sdk_file(SDK_PY)


@app.get("/sdk/typescript/ratexp.ts", response_class=PlainTextResponse)
def get_typescript_sdk() -> str:
    """The TypeScript SDK: your own agent asks for a rating where the run happened."""
    return _serve_sdk_file(SDK_TS)


def _offered_evals(names: list[str] | None) -> dict[str, Eval]:
    """The evals a rating question offers: the named ones, or every eval with the default
    first; 422 for a name not in evals/."""
    if not names:
        names = [DEFAULT_SURVEY_EVAL, *(name for name in EVALS if name != DEFAULT_SURVEY_EVAL)]
    unknown = [name for name in names if name not in EVALS]
    if unknown:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"unknown eval {unknown[0]!r}; use any of {list(EVALS)}",
        )
    return {name: EVALS[name] for name in names}


@app.get("/rating-question")
def get_rating_question(evals: Annotated[list[str] | None, Query()] = None) -> dict:
    """The question for the agent to post: one line for each named eval, or for every eval,
    then how to share and comment."""
    offered = _offered_evals(evals)
    return {"evals": list(offered), "text": rating_question_text(offered)}


@app.post("/reply", status_code=status.HTTP_201_CREATED)
async def post_reply(request: Request, response: Response) -> dict:
    """Take the ratings out of a person's reply to the rating question, and store one rating
    per answered eval.

    201 with the answers, store, the comment (the whole reply, unfiltered) and the request_id
    of each rating; 200 with a null rating when the reply answers no eval, so the agent
    handles the reply as usual. 503 when this core cannot turn replies into ratings
    (config.yaml sdk.enabled is off, or the AI model's endpoint is not set), 502 when the
    model fails.
    """
    data = await _read_body(request)
    try:
        reply = Reply(**data)
    except ValidationError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, e.errors()) from e
    offered = _offered_evals(reply.evals)
    if not is_rating_extraction_on():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "this core cannot turn replies into ratings: sdk.enabled is off, or the AI model is not set up",
        )
    # Reading the reply and labeling each rating wait on a model; in a worker thread, so
    # other requests go on meanwhile.
    try:
        rating = await run_in_threadpool(extract_ratings, reply.reply, offered)
    except Exception as e:
        logger.warning("the AI model could not read a rating reply", exc_info=True)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"could not read the reply: {e!r}") from e
    if rating is None:
        response.status_code = status.HTTP_200_OK
        return {"rating": None}
    request_ids = {
        name: f"{reply.request_id}:{name}" if reply.request_id else None for name in rating.answers
    }
    for name, value in rating.answers.items():
        record = Feedback(
            session_id=reply.session_id,
            skill_name=reply.skill_name,
            agent=reply.agent,
            eval_name=name,
            score=1 if value else 2,
            comment=reply.reply,
            request_id=request_ids[name],
        )
        try:
            await run_in_threadpool(ingest_feedback, record)
        except WriteError as e:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e)) from e
    return {
        "rating": {"answers": rating.answers, "store": rating.store, "comment": reply.reply},
        "request_ids": request_ids,
    }


@app.post("/feedback", status_code=status.HTTP_201_CREATED)
async def post_feedback(request: Request) -> dict[str, str]:
    """Store feedback with an optional score (1 = good, 2 = bad) and comment, labeled."""
    data = await _read_body(request)
    try:
        record = Feedback(**data)
    except ValidationError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, e.errors()) from e
    # Labeling waits on a model; in a worker thread, so other requests go on meanwhile.
    try:
        await run_in_threadpool(ingest_feedback, record)
    except WriteError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e)) from e
    return {"status": "stored"}


@app.post("/transcript", status_code=status.HTTP_201_CREATED)
async def post_transcript(request: Request) -> dict[str, str]:
    """Store a consented transcript supplied as raw JSONL, a message list or an ATIF object.
    The rating's score and comment may come along: core labels the conversation with them,
    and stores neither on the transcript."""
    data = await _read_body(request)
    raw = data.pop("transcript", None)
    messages = data.pop("messages", None)
    session_id = str(data.get("session_id") or "") or None
    agent = str(data.get("agent") or "")
    if raw is not None:
        raw = str(raw)
        if not raw.strip():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "empty transcript")
        data["atif"] = jsonl_to_atif(raw, session_id=session_id, agent=agent)
    elif messages is not None:
        try:
            data["atif"] = convert_to_atif(messages, session_id=session_id, agent=agent)
        except ValueError as e:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e)) from e
    try:
        record = Transcript(**data)
    except ValidationError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, e.errors()) from e
    # ingest_transcript size-limits, redacts (fail-closed), then stores. A dropped
    # upload is a 502; nothing accepting it is a 503. The rating is already safe.
    try:
        await run_in_threadpool(ingest_transcript, record)
    except WriteError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e)) from e
    except Exception as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"transcript ingest failed: {e!r}") from e
    return {"status": "stored"}


# The docs site docs-server/ builds. core's Dockerfile builds it into the image at the
# same path relative to core/ as on a dev machine. Mounted last so it never shadows a
# route above, and only where it was built, so core still starts without it.
GUIDE_DIR = CORE_DIR.parent / "docs-server" / "site"
if GUIDE_DIR.is_dir():
    app.mount("/guide", StaticFiles(directory=GUIDE_DIR, html=True), name="guide")
