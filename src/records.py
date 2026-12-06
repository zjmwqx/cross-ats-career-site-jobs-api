"""Shared dataset field contract and stable fingerprints."""
import hashlib
import json
import math
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / ".actor" / "dataset_schema.json"
FIELDS = json.loads(SCHEMA.read_bytes())["fields"]["properties"]
OBSERVATION_FIELDS = {"firstSeenAt", "lastSeenAt", "capturedAt", "recordHash"}


def valid_field(value, field):
    kinds = field["type"]
    if isinstance(kinds, str):
        kinds = (kinds,)
    if value is None:
        return "null" in kinds
    if isinstance(value, list):
        return "array" in kinds and all(isinstance(v, str) for v in value)
    if type(value) in (int, float):
        return "number" in kinds and (type(value) is int or math.isfinite(value))
    if isinstance(value, bool):
        return "boolean" in kinds
    return isinstance(value, str) and "string" in kinds


def fingerprint(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def record_hash(row):
    return fingerprint({k: v for k, v in row.items() if k not in OBSERVATION_FIELDS})


def feed_record(item, captured):
    # Project onto the public dataset before staging or exporting upstream data.
    row = {k: item.get(k) for k in FIELDS}
    for name in ("locations", "remoteRegionEvidence"):
        if row[name] is None:
            row[name] = []
    if row["techTags"] is None:
        row["techTags"] = row["techStack"] or []
    if row["techStack"] is None:
        row["techStack"] = row["techTags"]
    remote = row["remoteType"]
    if row["workplace"] is None:
        row["workplace"] = "remote" if str(remote).endswith("_remote") else remote or "unknown"
    row["remoteType"] = remote or ("any_remote" if row["workplace"] == "remote" else row["workplace"])
    row["seniority"] = row["seniority"] or row["seniorityLevel"] or "unknown"
    row["seniorityLevel"] = row["seniorityLevel"] or row["seniority"]
    if type(row["visaSponsorship"]) is bool:
        row["visaSponsorship"] = "yes" if row["visaSponsorship"] else "no"
    row["visaSponsorship"] = row["visaSponsorship"] or "unknown"
    row["enrichmentSource"] = row["enrichmentSource"] or "unknown"
    row["companyName"] = row["companyName"] or row["companySlug"]
    if type(row["jobId"]) is int:
        row["jobId"] = str(row["jobId"])
    if row["salaryMinUsd"] is None:
        row["salaryMinUsd"] = row["salaryAnnualUsdEst"]
    row["capturedAt"] = row["capturedAt"] or row["lastSeenAt"] or captured
    row["contentHash"] = row["contentHash"] or record_hash(row)
    row["recordHash"] = row["recordHash"] or record_hash(row)
    if any(not valid_field(row[k], field) for k, field in FIELDS.items()):
        raise ValueError("Job record does not match dataset field types")
    return row
