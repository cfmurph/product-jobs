from src.classifier.level import classify_level
from src.classifier.skills import extract_skills
from src.resume.gap import analyse_gap
from src.resume.parser import extract_keywords
from src.scrapers import jobspy_scraper


def test_levels():
    assert classify_level("Staff Machine Learning Engineer, Platform") == "Staff"
    assert classify_level("Engineering Manager, ML - Credit Risk") == "Eng Manager"
    assert classify_level("Senior MLOps Engineer") == "Senior"
    assert classify_level("Director of Engineering") == "Director"
    assert classify_level("ML Engineer", "You will have 3 direct reports") == "Eng Manager"
    assert classify_level("MLOps Engineer") == "Engineer"


def test_resume_skill_counts_as_have():
    # Was a false gap: kubernetes was a job skill but not a resume keyword.
    job = extract_skills("Requirements\n- Kubernetes and MLflow\n- Terraform")
    resume = extract_keywords("Ran Kubernetes clusters and MLflow model registry.")
    gap = analyse_gap(job["required_skills"], job["preferred_skills"], resume)
    assert gap["have"] == ["kubernetes", "mlflow"]
    assert gap["missing"] == ["terraform"]


def test_golang_not_matched_by_go_to_market():
    assert "golang" not in extract_skills("Own go-to-market for the platform")["required_skills"]


def test_default_search_fans_out_locations(monkeypatch):
    calls = []

    def fake(search_term, location, remote_only, **_):
        calls.append((search_term, location, remote_only))
        # identical relevant job everywhere -> deduped to one; the others are filtered out
        return [
            {"job_id": "same", "is_remote": True, "description": "Python and Kubernetes"},
            {"job_id": "civil", "is_remote": True, "title": "Structural Engineering Team Lead"},
            {"job_id": "onsite", "is_remote": False, "description": "machine learning"},
        ]

    monkeypatch.setattr(jobspy_scraper, "search_jobs", fake)
    jobs = jobspy_scraper.search_default_jobs(terms=["mlops engineer"])
    assert calls == [
        ("mlops engineer", "Alberta, Canada", False),
        ("mlops engineer", "British Columbia, Canada", False),
        ("mlops engineer", "Canada", True),
    ]
    assert [j["job_id"] for j in jobs] == ["same", "onsite"]  # onsite kept from AB pass only
