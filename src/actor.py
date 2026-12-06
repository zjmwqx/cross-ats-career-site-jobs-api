"""Apify entry point. The platform bills default-dataset inserts automatically."""
import asyncio
import json
import os
from decimal import Decimal

from .fetcher import collect
from . import feed_client
from .preview import preview
from .settings import parse_input

EVENT = "apify-default-dataset-item"
PRICE = Decimal("0.0025")
STATE = "CROSS-ATS-DELIVERY"


def budget_limit(manager, requested, env_limit=None):
    info = manager.get_pricing_info()
    if not info.is_pay_per_event:
        return requested
    # Store Discounts can lower the effective dataset item price.
    price = info.per_event_prices.get(EVENT)
    if price is None or not 0 < price <= PRICE or any(
        v > 0 for k, v in info.per_event_prices.items() if k != EVENT
    ):
        raise ValueError("Use only the default dataset item event, at or below USD 0.0025")
    remaining = manager.compute_chargeable()[EVENT]
    cap = requested if remaining is None else min(requested, remaining)
    if env_limit is not None:
        available = Decimal(env_limit) - manager.calculate_total_charged_amount()
        if available.is_finite():
            cap = min(cap, int(max(Decimal(0), available) / price))
    return max(0, cap)


def batches(rows):
    batch, size = [], 2
    for row in rows:
        length = len(json.dumps(row, ensure_ascii=True).encode("utf-8")) + 2
        if length > 1_000_000:
            raise ValueError("Single job exceeds the upload size limit")
        if batch and (size + length > 1_000_000 or len(batch) == 100):
            yield batch
            batch, size = [], 2
        batch.append(row)
        size += length
    if batch:
        yield batch


async def execute(actor, value, *, collector=collect, feed_collector=None):
    settings = parse_input(value)
    if settings.demo:
        output = preview(settings)
        await actor.set_value("OUTPUT", output)
        return output
    state = await actor.get_value(STATE)
    if state and state["complete"]:
        await actor.set_value("OUTPUT", state["summary"])
        return state["summary"]
    manager = actor.get_charging_manager()
    if actor.is_at_home() and not manager.get_pricing_info().is_pay_per_event:
        raise ValueError("Configure pay-per-event pricing before a live cloud run")
    if state is None:
        limit = budget_limit(manager, settings.total, os.getenv("ACTOR_MAX_TOTAL_CHARGE_USD"))
        summary = {"mode": settings.mode, "demo": False, "datasetItems": 0, "itemLimit": limit}
        if settings.mode == "feed":
            fetch = feed_collector or feed_client.fetch_feed_jobs
            rows, summary["indexMeta"] = await fetch(settings, limit)
        else:
            rows, summary["boards"] = await collector(settings, limit)
        keys = [row["key"] for row in rows]
        if len(keys) != len(set(keys)) or len(keys) > limit:
            raise ValueError("Collector exceeded the unique paid-item limit")
        parts = []
        for i, batch in enumerate(batches(rows)):
            await actor.set_value(f"CROSS-ATS-BATCH-{i}", batch)
            parts.append([row["key"] for row in batch])
        state = {"parts": parts, "next": 0, "pending": False, "complete": False,
                 "summary": summary}
        await actor.set_value(STATE, state)

    dataset = await actor.open_dataset()
    if state["pending"]:
        # A network interruption can arrive after a billable POST. Only a fully
        # observed batch is safe to acknowledge. Never replay an ambiguous POST.
        expected = [k for part in state["parts"][:state["next"]+1] for k in part]
        observed = [r.get("key") async for r in dataset.iterate_items(fields=["key"])]
        if observed != expected:
            await actor.set_value("OUTPUT", {**state["summary"], "datasetItems": len(observed),
                                  "deliveryStatus": "ambiguous_write", "pendingBatch": state["next"]})
            raise RuntimeError("Pending dataset insert is ambiguous. Inspect the dataset before any replay.")
        state.update(next=state["next"]+1, pending=False)
        state["summary"]["datasetItems"] = len(expected)
        await actor.set_value(STATE, state)

    # One default KVS and one writer per run. Persist each batch's keys and
    # pending marker before its POST. Disable transport retries for cloud inserts.
    append = actor.push_data
    if actor.is_at_home():
        writer = actor.new_client(max_retries=0).dataset(os.environ["APIFY_DEFAULT_DATASET_ID"])
        append = writer.push_items
    remaining = budget_limit(manager, settings.total - state["summary"]["datasetItems"],
                             os.getenv("ACTOR_MAX_TOTAL_CHARGE_USD"))
    while state["next"] < len(state["parts"]) and remaining:
        i = state["next"]
        rows = await actor.get_value(f"CROSS-ATS-BATCH-{i}")
        if [r["key"] for r in rows] != state["parts"][i]:
            raise RuntimeError("Staged keys differ from the delivery journal")
        batch = rows[:remaining]
        state["parts"][i] = [r["key"] for r in batch]
        state["pending"] = True
        await actor.set_value(STATE, state)
        await append(batch)
        remaining -= len(batch)
        state["summary"]["datasetItems"] += len(batch)
        state.update(next=i+1, pending=False)
        await actor.set_value(STATE, state)
    state["complete"] = True
    state["summary"]["deliveryStatus"] = "complete"
    await actor.set_value(STATE, state)
    await actor.set_value("OUTPUT", state["summary"])
    return state["summary"]


async def run():
    try:
        from apify import Actor
    except ModuleNotFoundError as exc:
        if exc.name != "apify" or os.environ.get("APIFY_IS_AT_HOME"):
            raise
        from .cli import main
        await main()
        return
    async with Actor:
        await execute(Actor, await Actor.get_input())


if __name__ == "__main__":
    asyncio.run(run())
