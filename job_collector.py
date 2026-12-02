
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
    "Oracle SQL PL SQL Developer"
]

OUTPUT_FILE = Path("jobs.json")

ROLE_PATTERN = re.compile(
    r"oracle|pl.?sql|database developer|"
    r"sql developer|data migration|"
    r"banking developer",
    re.IGNORECASE
)


def normalize(value):
    value = str(value or "").lower()
    value = re.sub(
        r"\b(inc|india|private|pvt|limited|ltd|"
        r"corporation|corp|technologies|technology)\b",
        "",
        value
    )
    return re.sub(r"[^a-z0-9]", "", value)


def get_value(row, key, default=""):
    value = row.get(key, default)

    if value is None:
        return default

    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass

    return value


def identify_company(company_name):
    actual = normalize(company_name)

    if not actual:
        return None

    for target in COMPANIES:
        expected = normalize(target)

        if actual == expected:
            return target

        if len(expected) >= 6 and (
            expected in actual or actual in expected
        ):
            return target

    return None


def find_matching_jobs():
    all_jobs = []
    total_checked = 0

    for location in LOCATIONS:
        for search_term in SEARCH_TERMS:

            print(
                f"\nSearching: {search_term} "
                f"in {location}"
            )

            try:
                results = scrape_jobs(
                    site_name=["indeed", "google"],
                    search_term=search_term,
                    location=location,
                    results_wanted=25,
                    hours_old=168,
                    country_indeed="India"
                )

                if results is None or results.empty:
                    print("No results returned.")
                    continue

                total_checked += len(results)

                for _, row in results.iterrows():

                    title = str(
                        get_value(row, "title")
                    )

                    company_name = str(
                        get_value(row, "company")
                    )

                    description = str(
                        get_value(row, "description")
                    )

                    job_location = str(
                        get_value(row, "location", location)
                    )

                    url = str(
                        get_value(row, "job_url")
                    )

                    matched_company = identify_company(
                        company_name
                    )

                    if not matched_company:
                        continue

                    if not ROLE_PATTERN.search(
                        title + " " + description
                    ):
                        continue

                    if not url.startswith(("https://", "http://")):
                        continue

                    if not re.search(
                        r"bangalore|bengaluru|hyderabad",
                        job_location,
                        re.IGNORECASE
                    ):
                        continue

                    salary = "Not disclosed"

                    minimum = get_value(row, "min_amount")
                    maximum = get_value(row, "max_amount")
                    currency = get_value(row, "currency", "")

                    if minimum or maximum:
                        salary = (
                            f"{currency} {minimum or '?'} - "
                            f"{maximum or '?'}"
                        ).strip()

                    job = {
                        "title": title,
                        "company": matched_company,
                        "location": job_location,
                        "description": description[:5000],
                        "salary": salary,
                        "url": url,
                        "source": str(
                            get_value(row, "site", "Job platform")
                        ),
                        "date_posted": str(
                            get_value(row, "date_posted", "")
                        )
                    }

                    all_jobs.append(job)

                print(
                    f"Results collected: {len(results)}"
                )

                time.sleep(2)

            except Exception as error:
                print(
                    f"Search failed for {location}: {error}"
                )

    # Remove duplicate job URLs
    unique_jobs = {}

    for job in all_jobs:
        unique_jobs[job["url"]] = job

    final_jobs = list(unique_jobs.values())

    final_jobs.sort(
        key=lambda job: job["date_posted"],
        reverse=True
    )

    return final_jobs, total_checked


def save_jobs(jobs, total_checked):

    data = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_checked": total_checked,
        "matching_jobs": len(jobs),
        "companies_searched": len(COMPANIES),
        "locations_searched": LOCATIONS,
        "jobs": jobs
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("\n================================")
    print("CHOWDARY JOBS COLLECTION COMPLETE")
    print("================================")
    print("Companies configured:", len(COMPANIES))
    print("Vacancies checked:", total_checked)
    print("Matching jobs:", len(jobs))
    print("Output file:", OUTPUT_FILE)
    print("================================")


def main():

    jobs, total_checked = find_matching_jobs()

    save_jobs(jobs, total_checked)


if __name__ == "__main__":
    main()
