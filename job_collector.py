

import json
import re
import html
import urllib.request
import urllib.error
from pathlib import Path

BASE = Path(__file__).parent

PREFERRED_LOCATIONS = ["bangalore", "bengaluru", "hyderabad"]

SKILLS = [
    "oracle", "pl/sql", "plsql", "sql",
    "stored procedure", "procedures", "functions",
    "packages", "triggers", "cursors",
    "bulk collect", "forall", "sql tuning",
    "sql loader", "data migration",
    "oracle banking", "obpm", "obbrn",
    "obtf", "obtr", "obcl", "ob elcm"
]

JOB_TITLES = [
    "pl/sql developer",
    "plsql developer",
    "oracle developer",
    "sql developer",
    "oracle database developer",
    "oracle banking developer",
    "database developer",
    "data migration developer"
]

def fetch_json(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ChowdaryJobs/1.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

def clean_text(value):
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()

def collect_greenhouse(company):
    token = company["board"]
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    data = fetch_json(url)

    results = []
    for job in data.get("jobs", []):
        results.append({
            "company": company["name"],
            "title": job.get("title", ""),
            "location": job.get("location", {}).get("name", ""),
            "description": clean_text(job.get("content", "")),
            "url": job.get("absolute_url", ""),
            "source": "Greenhouse"
        })
    return results

def collect_lever(company):
    site = company["board"]
    url = f"https://api.lever.co/v0/postings/{site}?mode=json"
    data = fetch_json(url)

    results = []
    for job in data:
        categories = job.get("categories", {})
        results.append({
            "company": company["name"],
            "title": job.get("text", ""),
            "location": categories.get("location", ""),
            "description": clean_text(job.get("descriptionPlain", "")),
            "url": job.get("hostedUrl", ""),
            "source": "Lever"
        })
    return results

def collect_ashby(company):
    board = company["board"]
    url = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
    data = fetch_json(url)

    results = []
    for job in data.get("jobs", []):
        results.append({
            "company": company["name"],
            "title": job.get("title", ""),
            "location": job.get("location", ""),
            "description": clean_text(job.get("descriptionPlain", "")),
            "url": job.get("jobUrl", ""),
            "source": "Ashby"
        })
    return results

def collect_smartrecruiters(company):
    board = company["board"]
    url = (
        f"https://api.smartrecruiters.com/v1/companies/"
        f"{board}/postings?limit=100"
    )
    data = fetch_json(url)

    results = []
    for job in data.get("content", []):
        location = job.get("location", {})
        results.append({
            "company": company["name"],
            "title": job.get("name", ""),
            "location": ", ".join(filter(None, [
                location.get("city"),
                location.get("region"),
                location.get("country")
            ])),
            "description": "",
            "url": job.get("ref", ""),
            "source": "SmartRecruiters"
        })
    return results

COLLECTORS = {
    "greenhouse": collect_greenhouse,
    "lever": collect_lever,
    "ashby": collect_ashby,
    "smartrecruiters": collect_smartrecruiters
}

def matches(job):
    title = job["title"].lower()
    location = job["location"].lower()
    description = job["description"].lower()

    title_match = any(word in title for word in JOB_TITLES)
    location_match = any(place in location for place in PREFERRED_LOCATIONS)

    skill_count = sum(
        1 for skill in SKILLS if skill in description or skill in title
    )

    return title_match and location_match and skill_count >= 1, skill_count

def main():
    config_file = BASE / "companies.json"

    if not config_file.exists():
        print("companies.json not found.")
        return

    companies = json.loads(config_file.read_text(encoding="utf-8"))
    all_jobs = []

    for company in companies:
        try:
            platform = company["platform"].lower()
            collector = COLLECTORS.get(platform)

            if not collector or not company.get("board"):
                continue

            jobs = collector(company)
            print(f"{company['name']}: {len(jobs)} vacancies found")
            all_jobs.extend(jobs)

        except Exception as error:
            print(f"Could not check {company.get('name')}: {error}")

    matched_jobs = []

    for job in all_jobs:
        matched, score = matches(job)
        if matched and job["url"]:
            job["skill_matches"] = score
            job["salary"] = "Not disclosed"
            matched_jobs.append(job)

    unique = {}
    for job in matched_jobs:
        unique[job["url"]] = job

    output = {
        "updated_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat(),
        "total_checked": len(all_jobs),
        "total_matches": len(unique),
        "jobs": list(unique.values())
    }

    (BASE / "jobs.json").write_text(
        json.dumps(output, indent=2),
        encoding="utf-8"
    )

    print(f"Total vacancies checked: {len(all_jobs)}")
    print(f"Matching jobs saved: {len(unique)}")

if __name__ == "__main__":
    main()
