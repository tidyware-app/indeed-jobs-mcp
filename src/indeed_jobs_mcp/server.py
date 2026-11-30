"""Indeed Jobs MCP server (stdio).

One tool, `search_indeed_jobs`, that runs the public Apify actor `henrycrawl/indeed-jobs-scraper`
with YOUR Apify token (env APIFY_TOKEN) and returns compact JSON rows.
Cost is billed by Apify to your account: $0.001 per job returned plus a small start fee ($0.00005 per GB of memory).
Every call sets a hard spend cap (maxTotalChargeUsd) so a call can never cost more than its own limit.
"""
from __future__ import annotations

import asyncio
import json
import os
from typing import Annotated, Literal

import httpx
from mcp.server.fastmcp import FastMCP
from pydantic import Field

ACTOR = "henrycrawl~indeed-jobs-scraper"
PRICE_PER_JOB_USD = 0.001
MAX_RESULTS = 100

# country code -> (Indeed domain, proxy country)
COUNTRIES = {
    "US": ("www.indeed.com", "US"),
    "UK": ("uk.indeed.com", "GB"),
    "GB": ("uk.indeed.com", "GB"),
    "CA": ("ca.indeed.com", "CA"),
    "AU": ("au.indeed.com", "AU"),
    "DE": ("de.indeed.com", "DE"),
    "FR": ("fr.indeed.com", "FR"),
    "NL": ("nl.indeed.com", "NL"),
    "SG": ("sg.indeed.com", "SG"),
    "IN": ("in.indeed.com", "IN"),
}

KEEP = [
    "title", "company", "companyRating", "location", "isRemote",
    "salaryText", "salaryMin", "salaryMax", "salaryPeriod", "salaryCurrency", "salaryYearlyEstimate",
    "jobTypes", "postedDate", "postedDaysAgo", "isSponsored", "isEasyApply", "snippet", "jobUrl", "jobKey",
]

mcp = FastMCP("indeed-jobs")


def _token() -> str:
    tok = os.environ.get("APIFY_TOKEN", "").strip()
    if not tok:
        raise ValueError(
            "APIFY_TOKEN is not set. Create a token at https://console.apify.com/settings/integrations "
            "and pass it as the APIFY_TOKEN environment variable of this MCP server."
        )
    return tok


@mcp.tool()
async def search_indeed_jobs(
    query: str,
    location: str = "",
    country: str = "US",
    max_results: Annotated[int, Field(ge=1, le=MAX_RESULTS)] = 20,
    date_posted: Literal["any", "last_day", "last_3_days", "last_week", "last_2_weeks"] = "any",
    job_type: Literal["any", "full_time", "part_time", "contract", "temporary", "internship"] = "any",
    remote_only: bool = False,
    sort_by: Literal["relevance", "date"] = "relevance",
    min_salary: Annotated[int, Field(gt=0)] | None = None,
) -> str:
    """Search live Indeed job postings and return them as JSON.

    Each job has: title, company, companyRating, location, isRemote, salaryText plus parsed
    salaryMin / salaryMax / salaryPeriod / salaryCurrency / salaryYearlyEstimate, jobTypes,
    postedDate (ISO) and postedDaysAgo, isSponsored, isEasyApply, snippet, jobUrl, jobKey.

    Args:
        query: Job search keywords, e.g. "data engineer".
        location: City, state or postal code as typed on Indeed. Empty = whole country.
        country: US, UK, CA, AU, DE, FR, NL, SG or IN.
        max_results: 1-100 jobs. Billed $0.001 per job returned (to your Apify account).
        date_posted: Only postings from this window.
        job_type: Employment type filter.
        remote_only: Only postings Indeed marks as remote.
        sort_by: "relevance" (Indeed default) or "date" (newest first).
        min_salary: Yearly salary floor, using Indeed's own salary filter.

    A call usually takes 15-60 seconds because it reads Indeed live. If the run fails, the jobs it
    already returned (and was billed for) are still given back, with a warning.
    """
    cc = country.strip().upper()
    if cc not in COUNTRIES:
        raise ValueError(f"country must be one of {', '.join(sorted(set(COUNTRIES)))}")
    if not query.strip():
        raise ValueError("query is required")
    n = max(1, min(int(max_results), MAX_RESULTS))
    domain, proxy = COUNTRIES[cc]
    run_input = {
        "queries": [query.strip()],
        "location": location.strip(),
        "indeedDomain": domain,
        "proxyCountry": proxy,
        "maxJobs": n,
        "datePosted": date_posted,
        "jobType": job_type,
        "remoteOnly": remote_only,
        "sortBy": sort_by,
    }
    if min_salary:
        run_input["minSalary"] = int(min_salary)
    cap = round(n * PRICE_PER_JOB_USD * 1.5 + 0.01, 3)
    q = query.strip()
    api = "https://api.apify.com/v2"
    headers = {"Authorization": f"Bearer {_token()}"}
    params = {"maxTotalChargeUsd": str(cap), "maxItems": str(n), "timeout": "280", "waitForFinish": "60"}
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(f"{api}/acts/{ACTOR}/runs", params=params, json=run_input, headers=headers)
        if r.status_code in (401, 403):
            raise ValueError("Apify rejected the token (HTTP %d). Check APIFY_TOKEN." % r.status_code)
        if r.status_code >= 400:
            raise ValueError(f"Apify error HTTP {r.status_code}: {r.text[:300]}")
        run = r.json()["data"]
        for _ in range(6):  # up to ~6 more minutes; the run itself stops at 280 s
            if run["status"] not in ("READY", "RUNNING"):
                break
            await asyncio.sleep(1)
            r = await client.get(f"{api}/actor-runs/{run['id']}", params={"waitForFinish": "60"}, headers=headers)
            r.raise_for_status()
            run = r.json()["data"]
        r = await client.get(
            f"{api}/datasets/{run['defaultDatasetId']}/items",
            params={"clean": "1", "format": "json", "limit": str(n)},
            headers=headers,
        )
        r.raise_for_status()
        data = r.json()
    if not isinstance(data, list):
        raise ValueError("Unexpected response from Apify (dataset items were not a list).")
    rows = [row for row in data if isinstance(row, dict) and row.get("status", "OK") == "OK"]
    jobs = [{k: row.get(k) for k in KEEP if row.get(k) is not None} for row in rows[:n]]
    out = {"count": len(jobs), "country": cc, "query": q, "jobs": jobs}
    if run["status"] != "SUCCEEDED":
        out["warning"] = f"Apify run {run['id']} ended {run['status']}: {run.get('statusMessage') or ''}".strip()
    return json.dumps(out, ensure_ascii=False)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
