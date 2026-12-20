"""Job scraper powered by python-jobspy.

Supports LinkedIn, Indeed, Glassdoor, and ZipRecruiter (public listings only).
"""
import datetime
import hashlib
import os
import re
from typing import Optional

from dotenv import load_dotenv
from jobspy import scrape_jobs

load_dotenv()

# Sites supported by jobspy
SUPPORTED_SITES = ["linkedin", "indeed", "glassdoor", "zip_recruiter"]

# Target roles (defaults)
DEFAULT_TERMS = [
    "staff machine learning engineer",
    "machine learning platform",
    "mlops engineer",
    "ml infrastructure",
    "engineering manager machine learning",
    "machine learning lead",
    "engineering manager",
    "engineering lead",
]

# (location, remote_only): AB and BC on-site/hybrid, plus Canada-wide remote
DEFAULT_LOCATIONS = [
    ("Alberta, Canada", False),
    ("British Columbia, Canada", False),
    ("Canada", True),
]


# A job must mention one of these to count: filters out civil/mechanical "engineering lead" roles.
_RELEVANT = re.compile(
    r"\b(machine learning|mlops|kubernetes|python|software engineering|distributed systems|data platform)\b",
    re.IGNORECASE,
)


def is_relevant(job: dict) -> bool:
    return bool(_RELEVANT.search(f"{job.get('title', '')} {job.get('description') or ''}"))


def _make_job_id(site: str, url: str, title: str, company: str) -> str:
    """Deterministic ID so re-scraping does not create duplicates."""
    raw = f"{site}:{url or ''}:{title}:{company}"
    return hashlib.md5(raw.encode()).hexdigest()


def _to_datetime(val) -> Optional[datetime.datetime]:
    if val is None:
        return None
    if isinstance(val, datetime.datetime):
        return val
    if isinstance(val, datetime.date):
        return datetime.datetime(val.year, val.month, val.day)
    try:
        return datetime.datetime.fromisoformat(str(val))
    except Exception:
        return None


def _safe_float(val) -> Optional[float]:
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def search_jobs(
    search_term: str,
    location: str = "Canada",
    sites: list[str] | None = None,
    results_wanted: int = 50,
    hours_old: int = 168,  # 1 week default
    remote_only: bool = False,
    country_indeed: str = "canada",
    linkedin_fetch_description: bool = True,
) -> list[dict]:
    """
    Search for jobs across multiple job boards.

    Returns a list of dicts with normalized job data ready to be persisted.
    """
    if sites is None:
        sites = SUPPORTED_SITES

    proxy = os.getenv("PROXY")

    kwargs = dict(
        site_name=sites,
        search_term=search_term,
        location=location,
        results_wanted=results_wanted,
        hours_old=hours_old,
        is_remote=remote_only,
        country_indeed=country_indeed,
        linkedin_fetch_description=linkedin_fetch_description,
    )

    if proxy:
        kwargs["proxies"] = [proxy]

    try:
        df = scrape_jobs(**kwargs)
    except Exception as exc:
        raise RuntimeError(f"Scrape failed: {exc}") from exc

    if df is None or df.empty:
        return []

    jobs = []
    for _, row in df.iterrows():
        site = str(row.get("site", "unknown")).lower()
        title = str(row.get("title", "")).strip()
        company = str(row.get("company", "")).strip()
        url = str(row.get("job_url", "")).strip()

        job = {
            "job_id": _make_job_id(site, url, title, company),
            "site": site,
            "title": title,
            "company": company,
            "location": str(row.get("location", "")).strip(),
            "job_type": str(row.get("job_type", "")).strip() or None,
            "is_remote": bool(row.get("is_remote", False)),
            "salary_min": _safe_float(row.get("min_amount")),
            "salary_max": _safe_float(row.get("max_amount")),
            "salary_currency": str(row.get("currency") or "CAD"),
            "salary_interval": str(row.get("interval", "") or "").strip() or None,
            "description": str(row.get("description", "") or "").strip() or None,
            "job_url": url or None,
            "date_posted": _to_datetime(row.get("date_posted")),
        }
        jobs.append(job)

    return jobs


def search_default_jobs(
    location: str | None = None,
    sites: list[str] | None = None,
    results_per_term: int = 25,
    hours_old: int = 168,
    remote_only: bool = False,
    terms: list[str] | None = None,
) -> list[dict]:
    """
    Run each term (default: DEFAULT_TERMS) across DEFAULT_LOCATIONS (or one given location).
    Deduplicates by job_id before returning.
    """
    terms = terms or DEFAULT_TERMS
    locations = [(location, remote_only)] if location else DEFAULT_LOCATIONS

    seen: set[str] = set()
    all_jobs: list[dict] = []

    for term in terms:
        for loc, remote in locations:
            try:
                results = search_jobs(
                    search_term=term,
                    location=loc,
                    sites=sites,
                    results_wanted=results_per_term,
                    hours_old=hours_old,
                    remote_only=remote,
                )
            except RuntimeError as exc:
                # Surface errors without aborting the whole run
                print(f"[warn] term='{term}' location='{loc}': {exc}")
                continue
            for job in results:
                # LinkedIn ignores is_remote, so drop non-remote hits from the remote pass
                if remote and not job.get("is_remote"):
                    continue
                if not is_relevant(job):
                    continue
                if job["job_id"] not in seen:
                    seen.add(job["job_id"])
                    all_jobs.append(job)

    return all_jobs
