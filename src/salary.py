"""Preserve the first disclosed base-pay band and its units, without FX conversion."""
import math
import re

AMOUNT = r"\d+(?:,\d{3})*(?:\.\d+)?\s*[kK]?"
CURRENCY = r"(?:USD?\$|CAD?\$|AUD?\$|[AC]\$|[$€£]|(?:USD|CAD|AUD|EUR|GBP)\s*)"
PAY = re.compile(
    rf"(?P<unit>{CURRENCY})\s*(?P<low>{AMOUNT})(?:\s*(?:[-–—]|\bto\b)\s*"
    rf"(?P<unit2>{CURRENCY})?\s*(?P<high>{AMOUNT}))?(?:\s*(?P<code>USD|EUR|GBP|CAD|AUD)\b)?", re.I)
CODES = {"$": "USD", "US$": "USD", "USD$": "USD", "€": "EUR", "£": "GBP",
         "C$": "CAD", "CA$": "CAD", "CAD$": "CAD", "A$": "AUD", "AU$": "AUD", "AUD$": "AUD"}
HOUR = re.compile(r"\b(?:hour(?:s|ly)?|hrs?|per-hour-wage)\b", re.I)
YEAR = re.compile(r"\b(?:year(?:s|ly)?|annual(?:ly)?|annum)\b", re.I)
MONTH = re.compile(r"\bmonth(?:s|ly)?\b", re.I)
WEEK = re.compile(r"\bweek(?:s|ly)?\b", re.I)


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        text = str(value).replace(",", "").strip().lower()
        n = float(text.rstrip("k").strip()) * (1000 if text.endswith("k") else 1)
        return n if math.isfinite(n) and n >= 0 else None
    except ValueError:
        return None


def period(text):
    for label, pattern in (("hour", HOUR), ("year", YEAR), ("month", MONTH), ("week", WEEK)):
        if pattern.search(text):
            return label
    return None


def salary(provider, job, body):
    low = high = currency = unit = source = None
    if provider == "ashby":
        comp = job.get("compensation") or {}
        if job.get("shouldDisplayCompensationOnJobPostings") is False:
            comp, body = {}, ""
        tiers = [c for t in comp.get("compensationTiers") or [] for c in t.get("components") or []]
        cells = [c for c in [*tiers, *(comp.get("summaryComponents") or [])]
                 if c.get("compensationType") == "Salary"]
        if cells:
            c = cells[0]
            low, high = number(c.get("minValue")), number(c.get("maxValue"))
            currency, unit, source = c.get("currencyCode"), period(str(c.get("interval"))), c.get("summary")
        body = comp.get("scrapeableCompensationSalarySummary") or body
    elif provider == "lever":
        c = job.get("salaryRange") or {}
        low, high = number(c.get("min")), number(c.get("max"))
        currency, unit = c.get("currency"), period(str(c.get("interval")))
        source = job.get("salaryDescriptionPlain")
        body = source or body
    elif provider == "workable" and isinstance(job.get("salary"), dict):
        c = job["salary"]
        low = number(c.get("salary_from", c.get("min")))
        high = number(c.get("salary_to", c.get("max")))
        currency = c.get("salary_currency") or c.get("currency")
        unit = period(str(c.get("interval") or c.get("period")))
    elif job.get("pay_transparency_ranges"):
        c = job["pay_transparency_ranges"][0]
        lo, hi = number(c.get("min_cents")), number(c.get("max_cents"))
        low, high = None if lo is None else lo / 100, None if hi is None else hi / 100
        currency, source = c.get("currency_type"), c.get("title")
        unit = period(str(source))
    if low is None and high is None:
        for match in PAY.finditer(body):
            # Skip perks/bonuses where the publisher is not quoting base pay.
            prefix = body[max(0, match.start() - 55):match.start()]
            before = re.split(r"[.;!?\n]", prefix)[-1]
            after = body[match.end():match.end() + 50]
            if re.search(r"(?:bonus|stipend|allowance|budget|equity|funding)\s*(?:of|:|is|up to)?\s*$", before, re.I):
                continue
            if re.match(r"\s*(?:(?:monthly|annual|weekly|yearly)\s+)?"
                        r"(?:sign[- ]on|bonus|stipend|allowance|budget|equity|million|billion)\b", after, re.I):
                continue
            first, second = match["low"], match["high"]
            if second and second.strip().lower().endswith("k") and number(first) < 1000 and "k" not in first.lower():
                first = first.strip() + "k"
            raw_code = match["unit"].strip().upper()
            currency = match["code"] or CODES.get(raw_code, raw_code)
            if match["unit2"]:
                other = match["unit2"].strip().upper()
                if CODES.get(other, other) != CODES.get(raw_code, raw_code):
                    continue
            context = re.split(r"[.;!?\n]", after)[0][:35]
            unit = period(context) or period(before)
            if not unit and not second and body.strip() != match.group().strip() and not re.search(
                r"salary|compensation|base pay|pay range|rate", before, re.I
            ):
                continue
            low, high, source = number(first), number(second or first), match.group().strip()
            if unit and period(context):
                source += context.rstrip()
            break
    if low is not None or high is not None:
        if not unit and low is not None and low >= 10000:
            unit = "year"
        if not source:
            source = " ".join(str(x) for x in (currency, low, "–" if high is not None else None, high, unit) if x is not None)
    else:
        currency = unit = source = None
    currency = currency.upper() if isinstance(currency, str) else None
    factor = {"hour": 2080, "week": 52, "month": 12, "year": 1}.get(unit)
    estimate = round(low * factor, 2) if currency == "USD" and low is not None and factor else None
    upper = round(high * factor, 2) if currency == "USD" and high is not None and factor else None
    return {"salaryMinUsd": estimate, "salaryMaxUsd": upper,
            "salaryMin": low, "salaryMax": high, "salaryCurrency": currency, "salaryPeriod": unit,
            "salaryAnnualUsdEst": estimate, "salarySourceText": source[:1200] if source else None}
