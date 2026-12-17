from __future__ import annotations

import asyncio
import contextlib
import json
from collections import defaultdict
from typing import Any

import redis
import redis.asyncio as aioredis

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("sse_broker")
SSE_CHANNEL = "cta:sse:topics"


class SSEBroker:
    """Thread-safe SSE pub/sub broker backed by Redis Pub/Sub with in-process fallback."""

    def __init__(self) -> None:
        self._subscribers: dict[int, set[tuple[asyncio.Queue[dict[str, Any]], asyncio.AbstractEventLoop]]] = defaultdict(set)
        self._listener_task: asyncio.Task[None] | None = None
        self._redis_listening: bool = False
        self._stop_event: asyncio.Event | None = None

    def subscribe(self, creator_id: int) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)
        loop = asyncio.get_running_loop()
        self._subscribers[creator_id].add((q, loop))
        return q

    def unsubscribe(self, creator_id: int, q: asyncio.Queue[dict[str, Any]]) -> None:
        bucket = self._subscribers.get(creator_id)
        if not bucket:
            return
        for entry in list(bucket):
            if entry[0] is q:
                bucket.discard(entry)

    def _deliver_local(self, creator_id: int, event_type: str, payload: dict[str, Any]) -> None:
        msg = {"event": event_type, "data": payload}
        for q, loop in list(self._subscribers.get(creator_id, ())):
            def _put(queue: asyncio.Queue[dict[str, Any]] = q, item: dict[str, Any] = msg) -> None:
                try:
                    queue.put_nowait(item)
                except asyncio.QueueFull:
                    pass

            try:
                running = asyncio.get_running_loop()
            except RuntimeError:
                running = None

            if running is loop:
                _put()
            else:
                loop.call_soon_threadsafe(_put)

    def publish(self, creator_id: int, event_type: str, payload: dict[str, Any]) -> None:
        """Publish to Redis Pub/Sub so Celery workers & multi-worker API fan out cleanly."""
        redis_url = get_settings().redis_url
        if redis_url:
            try:
                client = redis.Redis.from_url(redis_url, socket_connect_timeout=0.3, socket_timeout=0.3)
                encoded = json.dumps(
                    {"creator_id": creator_id, "event": event_type, "data": payload}
                )
                client.publish(SSE_CHANNEL, encoded)
                if self._redis_listening:
                    return
            except Exception:
                pass
        self._deliver_local(creator_id, event_type, payload)

    async def start(self) -> None:
        redis_url = get_settings().redis_url
        if not redis_url or self._listener_task is not None:
            return
        self._stop_event = asyncio.Event()
        self._listener_task = asyncio.create_task(self._listen_loop(redis_url))

    async def stop(self) -> None:
        self._redis_listening = False
        if self._stop_event:
            self._stop_event.set()
        if self._listener_task:
            self._listener_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._listener_task
            self._listener_task = None

    async def _listen_loop(self, redis_url: str) -> None:
        while self._stop_event and not self._stop_event.is_set():
            client: aioredis.Redis | None = None
            pubsub = None
            try:
                client = aioredis.from_url(redis_url, socket_connect_timeout=1.0)
                pubsub = client.pubsub()
                await pubsub.subscribe(SSE_CHANNEL)
                self._redis_listening = True
                while not self._stop_event.is_set():
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                    if not message:
                        await asyncio.sleep(0.05)
                        continue
                    raw_data = message.get("data")
                    if isinstance(raw_data, bytes):
                        raw_data = raw_data.decode("utf-8")
                    if not isinstance(raw_data, str):
                        continue
                    parsed = json.loads(raw_data)
                    self._deliver_local(
                        int(parsed["creator_id"]),
                        str(parsed["event"]),
                        dict(parsed.get("data") or {}),
                    )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._redis_listening = False
                logger.debug("sse_redis_listener_retrying", error=str(exc))
                await asyncio.sleep(3.0)
            finally:
                self._redis_listening = False
                if pubsub is not None:
                    with contextlib.suppress(Exception):
                        await pubsub.aclose()
                if client is not None:
                    with contextlib.suppress(Exception):
                        await client.aclose()


sse_broker = SSEBroker()
