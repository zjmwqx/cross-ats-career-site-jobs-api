"""Read pre-indexed job records through the authenticated feed search endpoint."""
import asyncio
import os
from datetime import datetime, timezone

import httpx

from .records import feed_record

DEFAULT_BASE_URL = "https://api-hub.sicbot.cn/feed/v1"


class FeedClientError(RuntimeError):
    """Safe to surface to an Actor caller."""


async def search_page(client, url, token, body):
    for attempt in range(3):
        try:
            response = await client.post(url, json=body, headers={"Authorization": f"Bearer {token}"},
                                         timeout=15, follow_redirects=False)
        except httpx.TransportError:
            if attempt == 2:
                raise FeedClientError("Feed service unavailable after three attempts.") from None
        else:
            if response.is_success:
                return response.json()
            if response.status_code not in (502, 503, 504) or attempt == 2:
                raise FeedClientError(f"Feed search failed (HTTP {response.status_code}).")
        await asyncio.sleep(0.15 * (2 ** attempt))


def contains_secret(value, token):
    if isinstance(value, str):
        return token in value
    if isinstance(value, list):
        return any(contains_secret(v, token) for v in value)
    if isinstance(value, dict):
        return any(token in k or contains_secret(v, token) for k, v in value.items())
    return False


async def read_pages(client, url, token, settings, limit):
    rows, meta, seen = [], {}, set()
    offset = 0
    captured = datetime.now(timezone.utc).isoformat(timespec="seconds")
    while len(rows) < limit:
        size = min(500, limit - len(rows))
        page = await search_page(client, url, token, {**settings.feed_filters, "limit": size, "offset": offset})
        items = page.get("items") if isinstance(page, dict) else None
        if not isinstance(items, list) or any(not isinstance(item, dict) or
                not isinstance(item.get("key"), str) or not item["key"].strip() for item in items):
            raise FeedClientError("Feed returned invalid job records.")
        if contains_secret(page, token):
            raise FeedClientError("Feed returned sensitive data.")
        if "indexMeta" in page:
            if not isinstance(page["indexMeta"], dict):
                raise FeedClientError("Feed returned invalid index metadata.")
            meta.update(page["indexMeta"])
        for item in items[:size]:
            if item["key"] in seen:
                raise FeedClientError("Feed returned duplicate job keys.")
            seen.add(item["key"])
            rows.append(feed_record(item, captured))
        offset += len(items)
        if not items or page.get("hasMore") is False:
            break
        total = page.get("total")
        if isinstance(total, int) and offset >= total:
            break
        if len(items) < size and not (page.get("hasMore") or isinstance(total, int) and offset < total):
            break
    return rows, meta


async def fetch_feed_jobs(settings, limit, *, client=None):
    token = os.environ.get("INTEL_FEED_API_TOKEN", "").strip()
    if not token:
        raise FeedClientError("Pre-indexed feed service is not configured (missing INTEL_FEED_API_TOKEN). "
                              "Use mode='direct' with boards or demoMode=true.")
    base = os.environ.get("INTEL_FEED_BASE_URL", "").strip().rstrip("/") or DEFAULT_BASE_URL
    try:
        url = httpx.URL(base + "/jobs/search")
        if url.scheme not in ("https", "http") or not url.host or url.userinfo or url.query or url.fragment:
            raise FeedClientError("Invalid feed service URL.")
        if client is not None:
            return await read_pages(client, url, token, settings, limit)
        async with httpx.AsyncClient(timeout=15) as http:
            return await read_pages(http, url, token, settings, limit)
    except FeedClientError:
        raise
    except Exception:
        # Transport/configuration errors and malformed payloads can echo credentials.
        raise FeedClientError("Unable to read the pre-indexed feed response.") from None
