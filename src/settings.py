import math
import re
from dataclasses import dataclass

ENDPOINTS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}?includeCompensation=true",
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{}?details=true",
}
STARTER = (("greenhouse", "figma"), ("lever", "zoox"), ("ashby", "linear"))
SLUG = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}")
MODES = ("all", "remote", "hybrid", "onsite", "unknown")
REMOTE_TYPES = ("all", "any_remote", "global_remote", "us_remote", "eu_remote", "apac_remote",
                "regional_remote", "hybrid", "onsite", "unknown")
SENIORITIES = ("intern", "junior", "mid", "senior", "staff", "lead", "exec", "unknown")
ROLES = ("ai_ml", "backend", "frontend", "fullstack", "infra_devops", "data", "security",
         "mobile", "product_design", "gtm_ops", "research", "other")
FEED_FILTERS = {"query", "remoteType", "minSalaryUsd", "maxSalaryUsd", "seniority", "roleCategory",
                "techStack", "atsPlatforms", "visaSponsorship", "companySlugs", "postedWithinDays", "enrichedOnly"}


@dataclass(frozen=True)
class Settings:
    boards: tuple
    mode: str
    workplace: str
    keywords: tuple
    exclude_agencies: bool
    min_salary: float | None
    per_board: int
    total: int
    feed_filters: dict

    @property
    def demo(self):
        return self.mode == "demo"


def parse_input(value):
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ValueError("Input must be an object")
    for name in ("demoMode", "authorized", "excludeAgencies", "enrichedOnly"):
        if name in value and type(value[name]) is not bool:
            raise ValueError(f"{name} must be a boolean")
    preset = value.get("preset", "none")
    if preset not in ("none", "ai_tech_starter", "demo_synthetic"):
        raise ValueError("Unknown preset")
    boards = {}
    if preset == "ai_tech_starter":
        boards.update({(p, s): (p, s) for p, s in STARTER})
    items = value.get("boards", [])
    if not isinstance(items, list) or len(items) > 50:
        raise ValueError("Supply at most 50 board entries")
    for board in items:
        if not isinstance(board, dict) or not isinstance(board.get("provider"), str):
            raise ValueError("Provide a provider and slug for each board")
        provider, slug = board["provider"], board.get("slug")
        if provider not in ENDPOINTS or not isinstance(slug, str) or not SLUG.fullmatch(slug):
            raise ValueError("Unknown provider or invalid board slug")
        boards.setdefault((provider, slug.lower()), (provider, slug))
    mode = value.get("mode")
    if "mode" in value and mode not in ("feed", "direct", "demo"):
        raise ValueError("Unsupported mode")
    if value.get("demoMode") or preset == "demo_synthetic":
        mode = "demo"
    elif mode is None:
        if boards:
            mode = "direct"
        else:
            mode = "feed" if FEED_FILTERS.intersection(value) else "demo"
    if mode == "direct" and not boards:
        raise ValueError("Direct mode requires boards or ai_tech_starter preset")
    if mode == "direct" and value.get("authorized") is not True:
        raise ValueError("Confirm authorization for all selected public boards")
    workplace = value.get("workplaceFilter", "all")
    if workplace not in MODES:
        raise ValueError("Unsupported workplaceFilter")

    def strings(name, allowed=None):
        items = value.get(name, [])
        if not isinstance(items, list) or any(not isinstance(k, str) or not k.strip() for k in items):
            raise ValueError(f"{name} must be a list of nonempty strings")
        items = [k.strip() for k in items]
        if allowed and any(k not in allowed for k in items):
            raise ValueError(f"Unsupported {name} value")
        return items

    def choice(name, default, options):
        item = value.get(name, default)
        if item not in options:
            raise ValueError(f"Unsupported {name}")
        return item

    def amount(name):
        item = value.get(name)
        if item is not None and (type(item) not in (int, float) or item < 0 or
                                 isinstance(item, float) and not math.isfinite(item)):
            raise ValueError(f"{name} must be a finite nonnegative number")
        return item

    def limit(name, default, maximum):
        v = value.get(name, default)
        if type(v) is not int or not 1 <= v <= maximum:
            raise ValueError(f"{name} must be an integer from 1 to {maximum}")
        return v

    keywords = strings("keywords")
    query = value.get("query", " ".join(keywords))
    if not isinstance(query, str):
        raise ValueError("query must be a string")
    low, high = amount("minSalaryUsd"), amount("maxSalaryUsd")
    if low is not None and high is not None and low > high:
        raise ValueError("maxSalaryUsd must be at least minSalaryUsd")
    exclude_agencies = value.get("excludeAgencies", True)
    legacy_remote = "any_remote" if workplace == "remote" else workplace
    filters = {
        "query": query.strip(), "remoteType": choice("remoteType", legacy_remote, REMOTE_TYPES),
        "minSalaryUsd": low, "maxSalaryUsd": high,
        "seniority": strings("seniority", SENIORITIES), "roleCategory": strings("roleCategory", ROLES),
        "techStack": strings("techStack"), "techMatchMode": choice("techMatchMode", "any", ("any", "all")),
        "atsPlatforms": strings("atsPlatforms", ENDPOINTS), "companySlugs": strings("companySlugs"),
        "visaSponsorship": choice("visaSponsorship", "any", ("any", "yes", "no")),
        "postedWithinDays": limit("postedWithinDays", None, 365) if "postedWithinDays" in value else None,
        "excludeAgencies": exclude_agencies, "enrichedOnly": value.get("enrichedOnly", False),
        "sortBy": choice("sortBy", "relevance", ("relevance", "newest", "salary_desc")),
    }
    return Settings(tuple(boards.values()), mode, workplace, tuple(k.casefold() for k in keywords),
                    exclude_agencies, low, limit("maxJobsPerBoard", 200, 1000),
                    limit("maxTotalJobs", 500, 5000), filters)
