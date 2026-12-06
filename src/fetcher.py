"""Bounded concurrency, per-board deadlines and isolated failures on official endpoints."""
import asyncio
import json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

from .parsers import matches, normalize
from .settings import ENDPOINTS

PAGE_SIZE = 100
MAX_BYTES = 64 * 1024 * 1024


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def retry_delay(header, attempt):
    try:
        seconds = float(header)
    except (TypeError, ValueError):
        try:
            seconds = (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            seconds = 2 ** attempt
    # The board deadline bounds long Retry-After values.
    return max(0, seconds)


async def read_json(client, url, sleep):
    for attempt in range(3):
        delay = 2 ** attempt
        try:
            async with client.stream("GET", url, follow_redirects=False) as response:
                if response.status_code == 429 or 500 <= response.status_code < 600:
                    if attempt == 2:
                        response.raise_for_status()
                    delay = retry_delay(response.headers.get("Retry-After"), attempt)
                else:
                    response.raise_for_status()
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(data) + len(chunk) > MAX_BYTES:
                            raise ValueError("board response exceeds size limit")
                        data.extend(chunk)
                    return json.loads(data)
        except httpx.TransportError:
            if attempt == 2:
                raise
        await sleep(delay)


async def board_rows(client, board, settings, captured, cap, sleep):
    provider, slug = board
    base = ENDPOINTS[provider].format(slug)
    rows, seen_pages = {}, set()
    offset = scanned = invalid = 0
    while True:
        url = f"{base}&limit={PAGE_SIZE}&skip={offset}" if provider == "lever" else base
        payload = await read_json(client, url, sleep)
        jobs = payload if provider == "lever" else payload.get("jobs") if isinstance(payload, dict) else None
        if not isinstance(jobs, list):
            raise ValueError("unexpected board response")
        if provider != "lever" and (payload.get("moreDataAvailable") or payload.get("nextPageUrl") or payload.get("nextCursor")):
            raise ValueError("unexpected board pagination")
        company = payload.get("name") if provider == "workable" else None
        scanned += len(jobs)
        for job in jobs:
            try:
                row = normalize(provider, slug, job, captured, company=company)
            except (AttributeError, TypeError, ValueError, KeyError):
                invalid += 1
                continue
            if row and matches(row, settings):
                rows.setdefault(row["key"], row)
            if len(rows) >= cap:
                break
        if len(rows) >= cap or provider != "lever" or len(jobs) < PAGE_SIZE:
            break
        page_ids = tuple(str(j.get("id")) if isinstance(j, dict) else "" for j in jobs)
        if page_ids in seen_pages:
            raise ValueError("posting API repeated a page")
        seen_pages.add(page_ids)
        offset += len(jobs)
    return list(rows.values()), {"status": "ok", "scanned": scanned, "malformed": invalid, "matched": len(rows)}


async def collect(settings, cap, client=None, *, sleep=asyncio.sleep, deadline=75):
    if client is None:
        async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "CrossATSJobs/0.3",
                                     "Accept": "application/json"}) as http:
            return await collect(settings, cap, http, sleep=sleep, deadline=deadline)
    captured = now()
    gate = asyncio.Semaphore(4)

    async def one(board):
        async with gate:
            try:
                return await asyncio.wait_for(board_rows(client, board, settings, captured,
                                               min(cap, settings.per_board), sleep), timeout=deadline)
            except httpx.HTTPStatusError as exc:
                error = f"HTTP {exc.response.status_code}"
            except (httpx.TransportError, asyncio.TimeoutError) as exc:
                error = type(exc).__name__
            except (ValueError, UnicodeError) as exc:
                error = str(exc)[:200]
            return [], {"status": "error", "error": error}

    rows, reports = [], []
    # Preserve input order even if the fastest board completes first.
    for start in range(0, len(settings.boards), 4):
        boards = settings.boards[start:start+4]
        results = await asyncio.gather(*(one(b) for b in boards)) if len(rows) < cap else []
        for i, (provider, slug) in enumerate(boards):
            data, report = results[i] if results else ([], {"status": "skipped_limit"})
            picked = data[:cap-len(rows)]
            rows.extend(picked)
            reports.append({"provider": provider, "slug": slug, **report, "selected": len(picked)})
    return rows, reports
