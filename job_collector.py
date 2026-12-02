
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from jobspy import scrape_jobs

# ==========================================
# CHOWDARY JOBS - AUTOMATIC JOB COLLECTOR
# ==========================================

COMPANIES = [
    "Accenture", "TCS", "Infosys", "Wipro", "HCLTech",
    "Cognizant", "Capgemini", "LTIMindtree",
    "Tech Mahindra", "Mphasis", "Deloitte", "EY",
    "PwC", "KPMG", "IBM", "DXC Technology", "CGI",
    "NTT DATA", "Fujitsu", "Persistent Systems",
    "Wells Fargo", "JPMorgan Chase", "Goldman Sachs",
    "Morgan Stanley", "HSBC", "Barclays",
    "Deutsche Bank", "Citi", "State Street", "FIS",
    "Oracle", "SAP", "Microsoft", "Amazon", "Google",
    "Hewlett Packard Enterprise", "Dell Technologies",
    "Cisco", "Red Hat", "ServiceNow", "Synechron",
    "PureSoftware", "Hexaware", "Coforge", "Birlasoft",
    "Zensar Technologies", "UST", "EPAM Systems",
    "Virtusa", "Mastek"
]

LOCATIONS = ["Bangalore", "Hyderabad"]

SEARCH_TERMS = [
    "Senior Oracle PL SQL Developer",
    "Lead Oracle PL SQL Developer",
    "Oracle PL SQL Developer",
    "Oracle SQL Developer"
]

OUTPUT_FILE = Path("jobs.json")

ROLE_PATTERN = re.compile(
    r"oracle|pl[\s./-]?sql|sql developer|database developer",
    re.IGNORECASE
)

CITY_PATTERN = re.compile(
    r"bangalore|bengaluru|hyderabad",
    re.IGNORECASE
)

GENERIC_INDIA_PATTERN = re.compile(
    r"india|karnataka|telangana|remote",
    re.IGNORECASE
)

ALIASES = {
    "TCS": ["Tata Consultancy Services"],
    "HCLTech": ["HCL Technologies"],
    "NTT DATA": ["NTTData"],
    "LTIMindtree": ["LTI Mindtree"],
    "Citi": ["Citibank"],
    "EY": ["Ernst & Young", "Ernst and Young"],
    "PwC": ["PricewaterhouseCoopers"],
    "FIS": ["Fidelity National Information Services"],
    "UST": ["UST Global"]
}


def clean(value, default=""):
    if value is None:
        return default

    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass

    return str(value).strip()


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", clean(value).lower())


def get_value(row, key, default=""):
    return clean(row.get(key, default), default)


def identify_company(company_name):
    actual = normalize(company_name)

    if not actual:
        return ""

    for company in COMPANIES:
        names = [company] + ALIASES.get(company, [])

        for name in names:
            expected = normalize(name)

            if actual == expected:
                return company

            if len(expected) >= 5 and expected in actual:
                return company

    return ""


def relevant_role(title, description):
    title = clean(title)
    description = clean(description)

    if ROLE_PATTERN.search(title):
        return True

    has_oracle = re.search(
        r"oracle", description, re.IGNORECASE
    )

    has_plsql = re.search(
        r"pl[\s./-]?sql", description, re.IGNORECASE
    )

    has_developer = re.search(
        r"developer|development|programmer",
        title + " " + description,
        re.IGNORECASE
    )

    return bool(has_oracle and has_plsql and has_developer)


def relevant_location(job_location, searched_location):
    location = clean(job_location)

    # The search itself was made for this city.
    if not location:
        return searched_location

    if CITY_PATTERN.search(location):
        return location

    # Some job platforms only return a broad India/remote location.
    # Retain it with the city used for the search recorded separately.
    if GENERIC_INDIA_PATTERN.search(location):
        return searched_location

    # Reject clearly unrelated cities.
    return ""


def salary_text(row):
    minimum = row.get("min_amount")
    maximum = row.get("max_amount")
    currency = get_value(row, "currency")

    def valid(value):
        if value is None:
            return False
        try:
            return not pd.isna(value)
        except (TypeError, ValueError):
            return False

    if valid(minimum) or valid(maximum):
        low = str(minimum) if valid(minimum) else "?"
        high = str(maximum) if valid(maximum) else "?"
        return f"{currency} {low} - {high}".strip()

    return "Not disclosed"


def collect_jobs():
    all_jobs = []
    total_checked = 0
    successful_searches = 0
    failed_searches = 0

    for location in LOCATIONS:
        for term in SEARCH_TERMS:

            print(f"\nSearching {term} in {location}")

            try:
                results = scrape_jobs(
                    site_name=["indeed", "google"],
                    search_term=term,
                    location=location,
                    results_wanted=25,
                    hours_old=168,
                    country_indeed="India"
                )

                successful_searches += 1

                if results is None or results.empty:
                    print("No results returned.")
                    continue

                total_checked += len(results)

                for _, row in results.iterrows():

                    title = get_value(row, "title")
                    company_name = get_value(row, "company")
                    description = get_value(row, "description")
                    original_location = get_value(row, "location")
                    url = get_value(row, "job_url")

                    if not title or not url.startswith(
                        ("https://", "http://")
                    ):
                        continue

                    if not relevant_role(title, description):
                        continue

                    accepted_location = relevant_location(
                        original_location, location
                    )

                    if not accepted_location:
                        continue

                    matched_company = identify_company(company_name)

                    job = {
                        "title": title,
                        "company": company_name or "Not disclosed",
                        "target_company": bool(matched_company),
                        "matched_company": matched_company,
                        "location": accepted_location,
                        "search_location": location,
                        "description": description[:5000],
                        "salary": salary_text(row),
                        "url": url,
                        "source": get_value(row, "site", "Job platform"),
                        "date_posted": get_value(row, "date_posted")
                    }

                    all_jobs.append(job)

                print("Records received:", len(results))

                time.sleep(2)

            except Exception as error:
                failed_searches += 1
                print(f"Search failed: {error}")

    # Remove duplicate URLs.
    unique_jobs = {}

    for job in all_jobs:
        unique_jobs[job["url"]] = job

    final_jobs = list(unique_jobs.values())

    # Show target-company jobs first, then newest dates.
    final_jobs.sort(
        key=lambda job: (
            not job["target_company"],
            job["date_posted"]
        ),
        reverse=False
    )

    return (
        final_jobs,
        total_checked,
        successful_searches,
        failed_searches
    )


def save_jobs(jobs, total_checked, successful, failed):

    # Avoid replacing existing results if every search failed.
    if successful == 0 and failed > 0:
        print("All searches failed. Keeping previous jobs.json.")
        return

    data = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total_checked": total_checked,
        "matching_jobs": len(jobs),
        "target_company_matches": sum(
            1 for job in jobs if job["target_company"]
        ),
        "companies_searched": len(COMPANIES),
        "companies_configured": len(COMPANIES),
        "locations_searched": LOCATIONS,
        "search_terms": SEARCH_TERMS,
        "successful_searches": successful,
        "failed_searches": failed,
        "jobs": jobs
    }

    OUTPUT_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\n================================")
    print("CHOWDARY JOBS COLLECTION COMPLETE")
    print("================================")
    print("Companies configured:", len(COMPANIES))
    print("Searches successful:", successful)
    print("Searches failed:", failed)
    print("Vacancies checked:", total_checked)
    print("Matching jobs:", len(jobs))
    print("Target company matches:", data["target_company_matches"])
    print("================================")


def main():
    jobs, total, successful, failed = collect_jobs()
    save_jobs(jobs, total, successful, failed)


if __name__ == "__main__":
    main()
