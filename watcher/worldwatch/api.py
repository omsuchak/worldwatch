import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .cams import load_cams
from .config import THUMB_DIR, WEB_DIR

log = logging.getLogger(__name__)

EVENT_TYPES = ["wildlife", "birds", "animals", "transport", "weather", "sky", "nature"]


def create_app(watch: bool = True) -> FastAPI:
    cams = load_cams()
    subscribers: set[asyncio.Queue] = set()

    def _offer(q: asyncio.Queue, event: dict):
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass  # slow subscriber: drop rather than buffer without limit

    def broadcast(event: dict):
        for q in list(subscribers):
            loop.call_soon_threadsafe(_offer, q, event)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal loop
        loop = asyncio.get_running_loop()
        task = None
        if watch:
            from .engine import Engine

            engine = await asyncio.to_thread(Engine, cams, [broadcast])
            task = asyncio.create_task(engine.run_forever())
        yield
        if task:
            task.cancel()

    loop: Optional[asyncio.AbstractEventLoop] = None
    app = FastAPI(title="Worldwatch", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])
    app.mount("/thumbs", StaticFiles(directory=THUMB_DIR), name="thumbs")

    @app.get("/api/events")
    def events(
        type: Optional[str] = Query(None, description="Comma-separated event types"),
        q: Optional[str] = None,
        country: Optional[str] = None,
        cam: Optional[str] = None,
        after_id: Optional[int] = None,
        before_id: Optional[int] = None,
        limit: int = 50,
    ):
        types = [t for t in (type or "").split(",") if t]
        return {"events": db.query_events(types, q, country, cam, after_id, before_id, limit)}

    @app.get("/api/facets")
    def facets():
        return {**db.facets(), "event_types": EVENT_TYPES}

    @app.get("/api/cams")
    def list_cams():
        status = db.statuses()
        return {"cams": [{**c.to_dict(), **{k: v for k, v in status.get(c.id, {}).items() if k != "cam_id"}}
                         for c in cams]}

    @app.get("/api/stream")
    async def stream(request: Request):
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        subscribers.add(q)

        async def gen():
            try:
                yield ": connected\n\n"
                while not await request.is_disconnected():
                    try:
                        event = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"data: {json.dumps(event)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
            finally:
                subscribers.discard(q)

        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")

    return app
