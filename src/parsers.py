"""Normalize public ATS responses without following posting links."""
import html
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from .salary import salary
from .records import fingerprint, record_hash
from .settings import ENDPOINTS

DAYS = r"(?:one|two|three|four|five|[1-5])(?:\s*[-–]\s*[1-5])?\s*days?"
OFFICE = r"(?:on[- ]?site|in[- ]person|in[- ]office|(?:in|at|from|to) (?:the |our |an? )?office)"
MANDATE = re.compile(
    rf"#LI[-‐‑](?:Hybrid|Onsite)\b|\b(?:return(?:ing)? to (?:the |our |an? )?office|"
    rf"(?:hybrid (?:schedule|work model|role|position)|(?:role|position) is (?:a |an? )?(?:hybrid|on[- ]?site))|"
    rf"(?:required|expected|mandatory|must)[^.;!?]{{0,48}}?{OFFICE}|"
    rf"{DAYS}[^.;!?]{{0,36}}?{OFFICE}|{OFFICE}[^.;!?]{{0,36}}?{DAYS})\b", re.I)
OPTIONAL = re.compile(r"\b(?:optional(?:ly)?|voluntary|not (?:required|expected|mandatory)|"
                      r"no (?:obligation|requirement|need)|do(?:es)? not (?:require|expect)|"
                      r"if you (?:wish|want|prefer)|may (?:use|attend)|no return to office)\b", re.I)
REGION = re.compile(r"\b(?:candidates|applicants|employees) (?:must be|should be|are required to be) "
                    r"(?:based|located|resident) in [^.;!?\n]{2,90}", re.I)
REGION_LABEL = re.compile(r"(?:Americas|North America|South America|Latin America|Europe|EMEA|APAC|"
                          r"Asia Pacific|Oceania|Africa|LATAM|USA|United States|Canada|United Kingdom)", re.I)
AGENCY = re.compile(r"\b(?:on behalf of (?:our|a) client|our client is (?:seeking|hiring|looking for)|"
                    r"we are (?:a|an) (?:staffing|recruitment|recruiting) agency)\b", re.I)
TECH = ("Python", "SQL", "JavaScript", "TypeScript", "React", "Java", "Go", "Rust", "C++", "C#",
        "AWS", "Azure", "GCP", "Kubernetes", "Docker", "PostgreSQL", "PyTorch", "TensorFlow")
TECH_PATTERNS = {tag: re.compile(r"(?<!\w)" + (r"(?:Golang|Go(?= developer| engineer| programming|,|/))"
                 if tag == "Go" else re.escape(tag)) + r"(?!\w)", re.I) for tag in TECH}
LEVELS = (
    ("exec", r"\b(?:chief|cto|ceo|cfo|vp|vice president|director|head of)\b"),
    ("intern", r"\b(?:intern(?:ship)?|co-op)\b"), ("staff", r"\b(?:staff|principal|distinguished)\b"),
    ("lead", r"\b(?:lead|manager)\b"), ("senior", r"\b(?:senior|sr)\b"),
    ("junior", r"\b(?:junior|jr|entry[- ]level|new grad(?:uate)?)\b"),
    ("mid", r"\b(?:mid[- ]level|intermediate|ii)\b"),
)
ROLE_PATTERNS = (
    ("ai_ml", r"\b(?:ai|ml|machine learning|artificial intelligence|deep learning)\b"),
    ("security", r"\b(?:cybersecurity|security)\b"),
    ("mobile", r"\b(?:mobile|ios|android)\b"),
    ("fullstack", r"\bfull[- ]?stack\b"), ("frontend", r"\bfront[- ]?end\b"),
    ("backend", r"\bback[- ]?end\b"), ("data", r"\b(?:data|analytics)\b"),
    ("infra_devops", r"\b(?:devops|infrastructure|site reliability|sre)\b"),
    ("product_design", r"\b(?:product designer|product design|product manager|ux|ui)\b"),
    ("gtm_ops", r"\b(?:sales|marketing|revenue operations|account executive)\b"),
    ("research", r"\bresearch(?:er)?\b"),
)
VISA_NO = re.compile(r"\b(?:no visa sponsorship|visa sponsorship (?:is )?(?:not available|not offered)|"
                     r"(?:cannot|do not|does not|unable to) (?:provide|offer) visa sponsorship)\b", re.I)
VISA_YES = re.compile(r"\b(?:visa sponsorship (?:is available|is offered)|we (?:offer|provide) visa sponsorship)\b", re.I)


def plain(value):
    value = html.unescape(str(value or ""))
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split())


def link(value):
    if not isinstance(value, str) or any(c.isspace() or ord(c) < 32 for c in value):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme == "https" and parts.hostname and not parts.username and not parts.password:
            return value
    except ValueError:
        pass
    return None


def workplace(label, flag, locations, body):
    mode = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite", "on_site": "onsite",
            "on site": "onsite", "in office": "onsite", "in-office": "onsite"}.get(str(label).strip().lower())
    reason = "employer_workplace_type"
    if not mode:
        reason = "employer_location_label"
        labels = " ".join(locations)
        for word, pattern in (("hybrid", r"\bhybrid\b"), ("onsite", r"\b(?:on[- ]?site|in[- ]office)\b"),
                              ("remote", r"\bremote\b")):
            if re.search(pattern, labels, re.I):
                mode = word
                break
    if not mode and flag is True:
        mode, reason = "remote", "employer_remote_flag"
    if mode == "remote" and flag is False:
        return "unknown", "employer_fields_disagree", None
    for clause in re.split(r"(?<=[.!?;])\s+|\b(?:but|however)\b", body, flags=re.I):
        for match in MANDATE.finditer(clause):
            excerpt = clause[max(0, match.start()-60):match.end()+55].strip()
            if OPTIONAL.search(excerpt) or re.match(
                r"\s+(?:onboarding|interviews?|offsites?|retreats?|orientation)\b", clause[match.end():], re.I
            ):
                continue
            if mode == "remote":
                return "unknown", "office_requirement_conflicts_with_remote", excerpt
            if not mode:
                mode = "hybrid" if re.search(r"hybrid|days?", match.group(), re.I) else "onsite"
                reason = "office_requirement_in_description"
            return mode, reason, None
    return (mode, reason, None) if mode else ("unknown", "no_explicit_workplace_evidence", None)


def lever_date(value):
    try:
        return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat() if type(value) is int else None
    except (ValueError, OSError, OverflowError):
        return None


def remote_type(mode, evidence):
    if mode != "remote":
        return mode
    regions = set()
    for label in evidence:
        label = re.sub(r"\b(?:fully remote|remote|only|candidates must be based in|the)\b", "", label,
                       flags=re.I).strip(" ,–—-()").lower()
        if label in ("united states", "us", "usa", "u.s."):
            regions.add("us_remote")
        elif label in ("european union", "eu"):
            regions.add("eu_remote")
        elif label in ("asia pacific", "apac"):
            regions.add("apac_remote")
        elif label in ("global", "worldwide", "anywhere"):
            regions.add("global_remote")
        elif label:
            regions.add("regional_remote")
    if len(regions) == 1:
        return regions.pop()
    return "regional_remote" if regions else "any_remote"


def workable_location(location):
    if isinstance(location, dict):
        return ", ".join(str(location[k]) for k in ("city", "region", "country") if location.get(k))
    return location


def normalize(provider, slug, job, captured, *, company=None):
    if not isinstance(job, dict) or job.get("isListed") is False or (
        provider == "ashby" and job.get("isListed") is not True
    ):
        return None
    flag = label = None
    if provider == "greenhouse":
        title, url = job.get("title"), link(job.get("absolute_url"))
        apply = url
        departments = [d.get("name") for d in job.get("departments") or [] if isinstance(d, dict)]
        dept = ", ".join(d for d in departments if d) or None
        locations = [(job.get("location") or {}).get("name")]
        body, posted = plain(job.get("content")), job.get("first_published")
        for item in job.get("metadata") or []:
            if str(item.get("name", "")).lower() in ("workplace type", "workplace", "work arrangement"):
                label = item.get("value")
                break
    elif provider == "lever":
        cats = job.get("categories") or {}
        title, url, apply = job.get("text"), link(job.get("hostedUrl")), link(job.get("applyUrl"))
        dept, label = cats.get("department") or cats.get("team"), job.get("workplaceType")
        locations = [cats.get("location"), *(cats.get("allLocations") or [])]
        sections = [job.get("descriptionPlain") or job.get("description"),
                    *(entry.get("content") for entry in job.get("lists") or [] if isinstance(entry, dict)),
                    job.get("additionalPlain") or job.get("additional")]
        body, posted = " ".join(plain(section) for section in sections if section), lever_date(job.get("createdAt"))
    elif provider == "ashby":
        title, url, apply = job.get("title"), link(job.get("jobUrl")), link(job.get("applyUrl"))
        dept, label, flag = job.get("department") or job.get("team"), job.get("workplaceType"), job.get("isRemote")
        locations = [job.get("location"), *(d.get("location") for d in job.get("secondaryLocations") or [] if isinstance(d, dict))]
        body, posted = plain(job.get("descriptionPlain") or job.get("descriptionHtml")), job.get("publishedAt")
    elif provider == "workable":
        title = job.get("title") or job.get("full_title")
        url = link(job.get("url")) or link(job.get("shortlink"))
        apply = link(job.get("application_url")) or url
        dept = job.get("department")
        if isinstance(dept, list):
            dept = ", ".join(d for d in dept if isinstance(d, str)) or None
        label = job.get("workplace_type") or job.get("workplace")
        flag = job.get("telecommuting", job.get("remote"))
        locations = [workable_location(loc) for loc in job.get("locations") or []]
        locations.append(workable_location(job.get("location") or job))
        sections = (job.get("description"), job.get("requirements"), job.get("benefits"))
        body = " ".join(plain(s) for s in sections if s)
        posted = job.get("published_on") or job.get("created_at")
        company = job.get("company_name") or company
    else:
        raise ValueError("Unsupported ATS provider")
    job_id = job.get("id")
    if provider == "workable":
        job_id = job.get("shortcode") or job_id
    if not job_id and provider == "ashby" and url:
        job_id = urlsplit(url).path.rstrip("/").split("/")[-1]
    if not url or not isinstance(title, str) or not title.strip() or type(job_id) not in (int, str) or not job_id:
        return None
    if isinstance(label, list):
        label = ", ".join(x for x in label if isinstance(x, str))
    label = label if isinstance(label, str) else None
    flag = flag if type(flag) is bool else None
    locations = list(dict.fromkeys(s.strip() for s in locations if isinstance(s, str) and s.strip()))
    mode, reason, excerpt = workplace(label, flag, locations, body)
    region = [s for s in locations if re.search(r"\bremote\b", s, re.I) and
              re.search(r"[a-z]", re.sub(r"\b(remote|fully|only)\b", "", s, flags=re.I), re.I)]
    if mode == "remote":
        region.extend(s for s in locations if REGION_LABEL.fullmatch(s))
        if match := REGION.search(body):
            region.append(match.group())
    text = f"{title} {body}"
    row = {"key": f"{provider}:{slug.lower()}:{job_id}", "provider": provider, "companySlug": slug, "jobId": str(job_id),
           "title": title.strip(), "department": dept, "workplace": mode, "workplaceReason": reason,
           "officeContradictionExcerpt": excerpt, "locations": locations, "remoteRegionEvidence": region,
           "seniority": next((k for k, p in LEVELS if re.search(p, title, re.I)), "unknown"),
           "techTags": [tag for tag, pat in TECH_PATTERNS.items() if pat.search(text)],
           "isAgencySuspected": bool(AGENCY.search(text)), "postedAt": posted if isinstance(posted, str) else None,
           "jobUrl": url, "applyUrl": apply, "sourceApiUrl": ENDPOINTS[provider].format(slug),
           "sourceWorkplaceType": label, "sourceIsRemote": flag}
    pay = salary(provider, job, body)
    low, high = pay.pop("salaryMinUsd"), pay.pop("salaryMaxUsd")
    row.update(pay)
    # Preserve historical direct-mode content hashes for existing consumers.
    row["contentHash"] = fingerprint([row, body])
    visa = "unknown"
    if VISA_NO.search(body):
        visa = "no"
    elif VISA_YES.search(body):
        visa = "yes"
    row.update(companyName=company or slug, remoteType=remote_type(mode, region),
               salaryMinUsd=low, salaryMaxUsd=high, visaSponsorship=visa,
               seniorityLevel=row["seniority"], techStack=row["techTags"],
               roleCategory=next((k for k, p in ROLE_PATTERNS if re.search(p, title, re.I)), "other"),
               aiOneLineSummary=None, enrichmentSource="rules", firstSeenAt=captured,
               lastSeenAt=captured, capturedAt=captured)
    row["recordHash"] = record_hash(row)
    return row


def matches(row, settings):
    haystack = " ".join([row["title"], *row["techTags"]]).casefold()
    return ((settings.workplace == "all" or settings.workplace == row["workplace"])
            and (not settings.exclude_agencies or not row["isAgencySuspected"])
            and (not settings.keywords or any(k in haystack for k in settings.keywords))
            and (settings.min_salary is None or (row["salaryAnnualUsdEst"] is not None
                 and row["salaryAnnualUsdEst"] >= settings.min_salary)))
