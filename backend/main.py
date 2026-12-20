"""Same-origin API and statically exported Next.js frontend."""

import asyncio
import base64
import hashlib
import json
import re
import secrets
import shutil
import time
from collections import deque
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import MAX_BYTES, MAX_SECONDS, ROOT, Settings
from .media import container
from .models import ClipError, Edit
from .store import Store
from .worker import worker


def create_app(settings: Settings | None = None):
    settings = settings or Settings()
    db = Store(settings.data)
    uploads = deque()

    @asynccontextmanager
    async def lifespan(app):
        db.start()
        with worker(db, settings):
            yield

    api = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    api.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["localhost", "127.0.0.1", "testserver"]
        + ([settings.host] if settings.host else []),
    )

    @api.middleware("http")
    async def boundary(request: Request, call_next):
        path = request.url.path
        if settings.password and path != "/healthz":
            auth = "Basic " + base64.b64encode(f"cook:{settings.password}".encode()).decode()
            if not secrets.compare_digest(
                auth.encode(), request.headers.get("authorization", "").encode()
            ):
                return Response(
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="Private kitchen"'},
                )
        if request.method not in {"HEAD", "GET"}:
            if (
                request.headers.get("x-andaaz") != "1"
                or request.headers.get("sec-fetch-site") == "cross-site"
            ):
                return JSONResponse({"detail": "Please submit from the app."}, 403)
            size = request.headers.get(
                "content-length", "0" if request.method == "DELETE" else ""
            )
            if not size.isdecimal() or len(size) > 12 or "transfer-encoding" in request.headers:
                return JSONResponse({"detail": "A fixed request size is required."}, 411)
            if int(size) > (MAX_BYTES + 65536 if request.method == "POST" else 1024 * 1024):
                return JSONResponse({"detail": "Upload exceeds the size limit."}, 413)
            if request.method == "POST":
                now = time.monotonic()
                while uploads and uploads[0] < now - 60:
                    uploads.popleft()
                if len(uploads) >= 20:
                    return JSONResponse(
                        {"detail": "Too many uploads. Try again in one minute."}, 429
                    )
                uploads.append(now)
        cookie = request.cookies.get("kitchen", "")
        fresh = not re.fullmatch("[a-f0-9]{64}", cookie)
        if fresh:
            cookie = secrets.token_hex(32)
        request.state.owner = hashlib.sha256(cookie.encode()).hexdigest()
        response = await call_next(request)
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "private, no-store"
            if fresh or path == "/api/config":
                response.set_cookie(
                    "kitchen",
                    cookie,
                    max_age=86400 * settings.days,
                    httponly=True,
                    samesite="strict",
                    secure=settings.secure,
                )
        response.headers.update(
            {
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
                "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            }
        )
        return response

    @api.get("/healthz")
    def health():
        return {"ok": True}

    @api.get("/api/config")
    def config():
        return {
            "engine": settings.engine,
            "days": settings.days,
            "maxBytes": MAX_BYTES,
            "maxSeconds": MAX_SECONDS,
        }

    @api.get("/api/recipes")
    def library(request: Request):
        return db.list(request.state.owner)

    @api.post("/api/recipes", status_code=202)
    def upload(
        request: Request,
        video: UploadFile,
        title: str = Form("", max_length=120),
        cook: str = Form("", max_length=80),
        language: Literal["auto", "hi", "en", "ta", "bn", "mr", "pa"] = Form("auto"),
        notes: str = Form("", max_length=12000),
        retention_days: int = Form(30, ge=1, le=365),
    ):
        if not video.size or video.size > MAX_BYTES:
            raise HTTPException(
                413, f"Choose a nonempty video under {MAX_BYTES // (1024 * 1024)} MB."
            )
        try:
            container(video.file.read(16))
            video.file.seek(0)
        except ClipError as exc:
            raise HTTPException(415, str(exc)) from exc
        if shutil.disk_usage(db.clips).free < 1024**3:
            raise HTTPException(507, "Storage is full. Please remove an older recording.")
        key = secrets.token_hex(16)
        folder = db.clips / key
        folder.mkdir(mode=0o700)
        try:
            with (folder / "upload").open("xb") as dst:
                shutil.copyfileobj(video.file, dst, 1024**2)
            db.enqueue(
                key,
                request.state.owner,
                title.strip(),
                cook.strip(),
                {"language": language, "notes": notes.strip()},
                retention=min(settings.days, retention_days),
            )
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return {"id": key}

    @api.post("/api/uploads/presign")
    def presign_upload(request: Request):
        if settings.engine != "aws" or not settings.bucket:
            raise HTTPException(
                400, "Direct S3 uploads require ENGINE=aws and TRANSCRIBE_BUCKET."
            )
        from .aws import presign_s3_upload

        return presign_s3_upload(settings.region, settings.bucket, request.state.owner, MAX_BYTES)

    @api.post("/api/recipes/from-s3", status_code=202)
    def upload_from_s3(
        request: Request,
        s3_key: str = Form(..., max_length=256),
        title: str = Form("", max_length=120),
        cook: str = Form("", max_length=80),
        language: Literal["auto", "hi", "en", "ta", "bn", "mr", "pa"] = Form("auto"),
        notes: str = Form("", max_length=12000),
        retention_days: int = Form(30, ge=1, le=365),
    ):
        if settings.engine != "aws" or not settings.bucket:
            raise HTTPException(
                400, "Direct S3 uploads require ENGINE=aws and TRANSCRIBE_BUCKET."
            )
        import boto3

        from .aws import verify_s3_upload_header

        s3 = boto3.Session(region_name=settings.region).client("s3")
        try:
            verify_s3_upload_header(s3, settings.bucket, request.state.owner, s3_key)
        except ClipError as exc:
            raise HTTPException(415, str(exc)) from exc
        key = secrets.token_hex(16)
        folder = db.clips / key
        folder.mkdir(mode=0o700)
        try:
            s3.download_file(settings.bucket, s3_key, str(folder / "upload"))
            s3.delete_object(Bucket=settings.bucket, Key=s3_key)
            with (folder / "upload").open("rb") as f:
                container(f.read(16))
            db.enqueue(
                key,
                request.state.owner,
                title.strip(),
                cook.strip(),
                {"language": language, "notes": notes.strip()},
                retention=min(settings.days, retention_days),
            )
        except ClipError as exc:
            shutil.rmtree(folder, ignore_errors=True)
            raise HTTPException(415, str(exc)) from exc
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return {"id": key}

    @api.get("/api/recipes/{key}")
    def detail(request: Request, key: str):
        return db.get(request.state.owner, key)

    @api.get("/api/recipes/{key}/events")
    async def events(request: Request, key: str):
        owner = request.state.owner
        db.status(owner, key)

        async def stream():
            last = None
            for _ in range(900):
                if await request.is_disconnected():
                    break
                try:
                    row = db.status(owner, key)
                except HTTPException:
                    break
                payload = json.dumps(row)
                if payload != last:
                    yield f"data: {payload}\n\n"
                    last = payload
                if row["state"] in {"ready", "failed"}:
                    break
                await asyncio.sleep(0.5)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @api.get("/api/recipes/{key}/media/{name}")
    def media(request: Request, key: str, name: str):
        row = db.get(request.state.owner, key)
        file = db.clips / key / name
        if (
            row["state"] != "ready"
            or not re.fullmatch(r"clip\.mp4|frame_\d{3}\.jpg|gesture_\d{2}_\d{2}\.jpg", name)
            or not file.is_file()
        ):
            raise HTTPException(404, "Media not found.")
        return FileResponse(file)

    @api.put("/api/recipes/{key}")
    def update(request: Request, key: str, edit: Edit):
        return db.update(request.state.owner, key, edit)

    @api.delete("/api/recipes/{key}", status_code=204)
    def delete(request: Request, key: str):
        db.remove(request.state.owner, key)
        return Response(status_code=204)

    site = ROOT / "frontend/out"
    if site.is_dir():
        api.mount("/", StaticFiles(directory=site, html=True), name="web")
    return api


app = create_app()
