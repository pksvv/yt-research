"""Loopback job API. Worker execution is independent of HTTP request lifetime."""

import hmac
import json
import os
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .providers import CAPTIONS
from .service import Transcription


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str | None = Field(default=None, max_length=300)
    media: str | None = Field(default=None, max_length=64)
    language: str = Field(default="und", max_length=24)
    providers: (
        list[
            Literal[
                "youtube-transcript-api",
                "yt-dlp",
                "official-captions",
                "faster-whisper",
            ]
        ]
        | None
    ) = Field(default=None, max_length=4)


def create_app(client=None, token=None):
    client = client or Transcription()
    token = token or os.getenv("YCI_API_TOKEN", "")
    if len(token) < 32 or not token.isascii():
        raise ValueError("Set an ASCII YCI_API_TOKEN of at least 32 characters")

    async def authenticate(request: Request):
        value = request.headers.get("authorization", "").encode()
        if not hmac.compare_digest(value, ("Bearer " + token).encode()):
            raise HTTPException(401, "Authentication required")

    app = FastAPI(
        dependencies=[Depends(authenticate)],
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse({"detail": "Unknown job"}, 404)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Invalid request or unavailable result"}, 422)

    @app.exception_handler(BlockingIOError)
    async def busy(request, exc):
        return JSONResponse({"detail": "Worker busy"}, 409)

    @app.get("/providers")
    async def providers():
        return {
            "captions": CAPTIONS,
            "local": ["file", "faster-whisper"],
            "remote_caption_access": os.getenv("YCI_CAPTIONS_PERMITTED") == "1",
        }

    @app.post("/jobs", status_code=202)
    async def submit(request: Request):
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 4096:
                raise HTTPException(413, "Request too large")
            body.extend(chunk)
        try:
            spec = Submission.model_validate(json.loads(body))
        except (ValueError, ValidationError):
            raise HTTPException(422, "Invalid submission") from None
        return {"id": client.submit(**spec.model_dump())}

    @app.get("/jobs/{key}")
    async def job(key: str):
        return client.status(key)

    @app.post("/jobs/{key}/retry")
    async def retry(key: str):
        return client.retry(key)

    @app.get("/jobs/{key}/transcript")
    async def transcript(
        key: str, form: Literal["record", "segments", "raw", "clean"] = "record"
    ):
        doc = client.transcript(key)
        return (
            doc
            if form == "record"
            else {"segments": doc["segments"]}
            if form == "segments"
            else {"text": doc["raw_text" if form == "raw" else "cleaned_text"]}
        )

    return app
