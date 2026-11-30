# Indeed Jobs MCP

[![tidyware-app/indeed-jobs-mcp MCP server](https://glama.ai/mcp/servers/tidyware-app/indeed-jobs-mcp/badges/score.svg)](https://glama.ai/mcp/servers/tidyware-app/indeed-jobs-mcp)

An MCP server with one tool, `search_indeed_jobs`, that lets Claude, Cursor or any MCP client search **live Indeed job postings** in 9 countries and get clean JSON back:

- salary parsed into numbers: `salaryMin`, `salaryMax`, `salaryPeriod`, `salaryCurrency`, plus a yearly estimate
- exact `postedDate` (ISO) and `postedDaysAgo`
- company rating, job types, remote flag, sponsored flag, snippet and job URL

Countries: US, UK, CA, AU, DE, FR, NL, SG, IN. Filters: location, date posted, job type, remote only, minimum salary, sort by relevance or date.

## How it works and what it costs

The server runs the public Apify actor [Indeed Jobs Scraper](https://apify.com/henrycrawl/indeed-jobs-scraper) with **your own Apify token**. Apify bills your account **$0.001 per job returned** (plus a small start fee of $0.00005 per GB of memory). Every call sends a hard spend cap to Apify, so 20 jobs can never cost more than about $0.04. A new Apify account comes with free monthly credit.

A call usually takes 15–60 seconds, because the actor reads Indeed live through residential proxies. If a run fails part-way, the tool still returns the jobs it already got (you paid for them) with a warning.

## Install

You need [uv](https://docs.astral.sh/uv/) and an Apify API token from <https://console.apify.com/settings/integrations>.

**Claude Code**

```bash
claude mcp add indeed-jobs --env APIFY_TOKEN=your_token -- uvx --from git+https://github.com/tidyware-app/indeed-jobs-mcp indeed-jobs-mcp
```

**Claude Desktop / Cursor** (`claude_desktop_config.json` or `~/.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "indeed-jobs": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/tidyware-app/indeed-jobs-mcp", "indeed-jobs-mcp"],
      "env": { "APIFY_TOKEN": "your_token" }
    }
  }
}
```

**Docker**

```bash
docker build -t indeed-jobs-mcp .
docker run -i --rm -e APIFY_TOKEN=your_token indeed-jobs-mcp
```

## Example prompts

- "Find 20 data engineer jobs in Austin, TX posted in the last 3 days and show the salary ranges."
- "Search remote Python developer jobs in Germany from the last week, newest first."
- "Compare warehouse associate hourly pay in Chicago and Dallas."

## Tool

`search_indeed_jobs(query, location="", country="US", max_results=20, date_posted="any", job_type="any", remote_only=false, sort_by="relevance", min_salary=null)`

`max_results` is 1–100 per call.

## Limits

- Only public search-result data. It does not open each job page, apply to jobs or log in.
- Indeed shows different results depending on the country you search from; the server matches the proxy country to the Indeed site automatically.
- If you use `date_posted` together with `sort_by="date"` on the German site and get 0 results, drop one of the two filters.

## License

MIT. Not affiliated with Indeed. Indeed is a trademark of Indeed, Inc.
