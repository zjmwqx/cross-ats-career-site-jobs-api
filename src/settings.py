import math
import re
from dataclasses import dataclass

ENDPOINTS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}?includeCompensation=true",
}
STARTER = (("greenhouse", "figma"), ("lever", "zoox"), ("ashby", "linear"))
SLUG = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}")
MODES = ("all", "remote", "hybrid", "onsite", "unknown")


@dataclass(frozen=True)
class Settings:
    boards: tuple
    demo: bool
    workplace: str
    keywords: tuple
    exclude_agencies: bool
    min_salary: float | None
    per_board: int
    total: int


def parse_input(value):
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ValueError("Input must be an object")
    for name in ("demoMode", "authorized", "excludeAgencies"):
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
    demo = value.get("demoMode", False) or preset == "demo_synthetic" or not boards
    if not demo and value.get("authorized") is not True:
        raise ValueError("Confirm authorization for all selected public boards")
    workplace = value.get("workplaceFilter", "all")
    if workplace not in MODES:
        raise ValueError("Unsupported workplaceFilter")
    keywords = value.get("keywords", [])
    if not isinstance(keywords, list) or any(not isinstance(k, str) or not k.strip() for k in keywords):
        raise ValueError("keywords must be a list of nonempty strings")
    salary = value.get("minSalaryUsd")
    if salary is not None and (type(salary) not in (float, int) or not math.isfinite(salary) or salary < 0):
        raise ValueError("minSalaryUsd must be a finite nonnegative number")
    def limit(name, default, maximum):
        v = value.get(name, default)
        if type(v) is not int or not 1 <= v <= maximum:
            raise ValueError(f"{name} must be an integer from 1 to {maximum}")
        return v
    return Settings(tuple(boards.values()), demo, workplace,
                    tuple(k.strip().casefold() for k in keywords), value.get("excludeAgencies", True),
                    salary, limit("maxJobsPerBoard", 200, 1000), limit("maxTotalJobs", 500, 5000))
