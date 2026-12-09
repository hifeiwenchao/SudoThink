"""首次触发后固定延迟一次；等待、执行及重试期间的重复触发直接丢弃。"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
from uuid import uuid4

from app.celery_app import celery_app

_PENDING_GRACE_SECONDS = 7 * 86400
_WRAPPER_TASK = "app.tasks.delayed.execute_once"
# Entries stay here only until RabbitMQ confirms receipt. Redis time controls
# both publisher leases and the deadline across application and worker hosts.
_RECOVERY_INDEX = "delayed:unconfirmed"
_PUBLISH_LEASE_SECONDS = 30
_CLAIM_WINDOW = """
if redis.call('EXISTS', KEYS[1]) == 1 then
    return 0
end
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2])
redis.call('SET', KEYS[2], 'pending', 'EX', ARGV[2])
redis.call('HSET', KEYS[3], 'payload', ARGV[3], 'due', now + 1000 * tonumber(ARGV[4]), 'window', KEYS[1])
redis.call('EXPIRE', KEYS[3], ARGV[2])
redis.call('ZADD', KEYS[4], now + 1000 * tonumber(ARGV[5]), ARGV[1])
return 1
"""
_LEASE_UNCONFIRMED = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
local token = redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', now, 'LIMIT', 0, 1)[1]
if not token then return {} end
local key = 'delayed:dispatch:' .. token
local record = redis.call('HMGET', key, 'payload', 'due', 'window')
if not record[1] or redis.call('GET', record[3]) ~= token
        or redis.call('GET', 'delayed:job:' .. token) ~= 'pending' then
    redis.call('ZREM', KEYS[1], token)
    redis.call('DEL', key)
    return {token}
end
redis.call('ZADD', KEYS[1], now + 1000 * tonumber(ARGV[1]), token)
return {token, record[1], math.max(0, math.ceil((tonumber(record[2]) - now) / 1000))}
"""
_CONFIRM_PUBLISH = """
redis.call('ZREM', KEYS[1], ARGV[1])
return redis.call('DEL', KEYS[2])
"""


def _publish(payload, delay_seconds, execution_timeout):
    # Use a bounded, dedicated connection rather than waiting for a pooled
    # producer or retrying a broken broker while an HTTP request awaits us.
    with celery_app.connection_for_write(
        connect_timeout=5, transport_options={"read_timeout": 5, "write_timeout": 5, "confirm_publish": True},
    ) as connection:
        celery_app.send_task(
            _WRAPPER_TASK, kwargs=payload, connection=connection, retry=False,
            timeout=5, confirm_timeout=5, countdown=delay_seconds,
            time_limit=execution_timeout, soft_time_limit=max(1, execution_timeout - 10),
        )


def _validated_payload(task_name, dedupe_key, delay_seconds, args, kwargs, execution_timeout):
    if (not isinstance(task_name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,254}", task_name)):
        raise ValueError("task_name must be a valid task name")
    if not isinstance(dedupe_key, str) or not 1 <= len(dedupe_key) <= 1024:
        raise ValueError("dedupe_key must contain 1 to 1024 characters")
    if type(delay_seconds) is not int or not 1 <= delay_seconds <= 86400:
        raise ValueError("delay_seconds must be an integer from 1 to 86400")
    if type(execution_timeout) is not int or not 30 <= execution_timeout <= 86400:
        raise ValueError("execution_timeout must be an integer from 30 to 86400")
    if not isinstance(args, (list, tuple)):
        raise ValueError("args must be a list or tuple")
    if kwargs is not None and (not isinstance(kwargs, dict) or not all(isinstance(key, str) for key in kwargs)):
        raise ValueError("kwargs must be an object with string keys")
    try:
        # Snapshot before claiming: later mutation must not alter the first call's payload.
        payload = json.loads(json.dumps([args, kwargs or {}], allow_nan=False))
        digest = hashlib.sha256((task_name + "\0" + dedupe_key).encode("utf-8")).hexdigest()
    except (TypeError, ValueError, UnicodeError, RecursionError):
        raise ValueError("task arguments and business key must be valid JSON/UTF-8 values") from None
    return payload[0], payload[1], "delayed:window:" + digest


async def schedule_task_once(
    task_name: str,
    dedupe_key: str,
    delay_seconds: int,
    args: list | tuple = (),
    kwargs: dict | None = None,
    *,
    redis_client=None,
    execution_timeout: int = 300,
) -> bool:
    """首次触发返回 True，现有窗口返回 False；不延长窗口、不替换参数。

    任务成功或耗尽重试后释放窗口。调用目标必须为同步、幂等的 Celery
    任务；任务失败和 worker 中断可能造成重试，不提供恰好一次副作用保证。
    Redis 或消息投递失败向调用方传播。已写入 Redis 的未确认投递由恢复任务接管。
    """
    args, kwargs, window_key = _validated_payload(
        task_name, dedupe_key, delay_seconds, args, kwargs, execution_timeout,
    )
    if redis_client is None:
        from app.core.redis import get_redis
        redis_client = get_redis()
    token = uuid4().hex
    state_key = "delayed:job:" + token
    payload = {
        "token": token, "window_key": window_key, "task_name": task_name,
        "args": args, "kwargs": kwargs, "execution_timeout": execution_timeout,
    }
    claimed = await redis_client.eval(
        _CLAIM_WINDOW, 4, window_key, state_key, "delayed:dispatch:" + token, _RECOVERY_INDEX,
        token, delay_seconds + _PENDING_GRACE_SECONDS, json.dumps(payload, allow_nan=False),
        delay_seconds, _PUBLISH_LEASE_SECONDS,
    )
    if not claimed:
        return False
    await _publish_and_confirm(redis_client, payload, delay_seconds)
    return True


async def _publish_and_confirm(redis_client, payload, countdown):
    await asyncio.to_thread(_publish, payload, countdown, payload["execution_timeout"])
    token = payload["token"]
    await redis_client.eval(_CONFIRM_PUBLISH, 2, _RECOVERY_INDEX, "delayed:dispatch:" + token, token)


async def recover_unconfirmed(redis_client, *, batch_size=50) -> int:
    """Republish expired leases with the original token, arguments and deadline."""
    published = 0
    for _ in range(batch_size):
        entry = await redis_client.eval(_LEASE_UNCONFIRMED, 1, _RECOVERY_INDEX, _PUBLISH_LEASE_SECONDS)
        if not entry:
            break
        if len(entry) == 1:  # An expired or completed job was removed from the index.
            continue
        _, raw_payload, countdown = entry
        await _publish_and_confirm(redis_client, json.loads(raw_payload), countdown)
        published += 1
    return published
