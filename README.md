# Startup & Tech Jobs Feed API

Search **2,000+ pre-indexed startup and tech career boards** across Greenhouse, Lever, Ashby and Workable. Find roles by annual USD salary, verified remote region, visa sponsorship and tech stack. DeepSeek-enriched records include a one-line description and the employer’s job link.

The prefilled search targets **25 remote AI engineering jobs in about 3 seconds**. It searches the index directly, with zero company slugs to enter. The list price is **$1.50 / 1,000 delivered jobs**. At that rate, 25 jobs cost $0.0375 in Actor event charges. Apify Store Discounts apply at your plan’s effective price.

## Quickstart

Click **Start** with the Console prefill, or send this JSON as the Actor input. Open **Output → Job records** for results. Use the dataset export menu for JSON or CSV.

```json
{
  "mode": "feed",
  "query": "AI Engineer",
  "remoteType": "any_remote",
  "postedWithinDays": 30,
  "enrichedOnly": true,
  "maxTotalJobs": 25
}
```

The Default Dataset holds one item per delivered job. The key-value store’s `OUTPUT` record holds `datasetItems`, the budget-adjusted `itemLimit`, delivery status and the service’s `indexMeta`. The number of results depends on current matches and your run budget. Apify startup time also affects end-to-end latency.

### Free $0.000 preview

Send `{}` or `{"demoMode": true}` to see five fictional postings from the four ATS platforms. Open **Output → Run summary and free preview** to read `OUTPUT.rows`. The examples include an hourly USD band, a contradictory office requirement and a role offering visa sponsorship. Demo makes zero network requests and writes zero dataset items. Both `{"mode":"demo"}` and the legacy `demo_synthetic` preset also select this preview.

### Feed filters

| Input | What it selects |
| --- | --- |
| `query` | Title or search terms, such as `AI Engineer`. |
| `remoteType` | `all`, `any_remote`, `global_remote`, `us_remote`, `eu_remote`, `apac_remote`, `regional_remote`, `hybrid`, `onsite` or `unknown`. |
| `minSalaryUsd`, `maxSalaryUsd` | Nonnegative annual USD salary thresholds. |
| `seniority` | List of levels from `intern`, `junior`, `mid`, `senior`, `staff`, `lead`, `exec` and `unknown`. |
| `roleCategory` | List of role families from `ai_ml`, `backend`, `frontend`, `fullstack`, `infra_devops`, `data`, `security`, `mobile`, `product_design`, `gtm_ops`, `research` and `other`. |
| `techStack`, `techMatchMode` | Technology names, for example `["Python","PyTorch"]`. Match `any` (default) or `all`. |
| `atsPlatforms`, `companySlugs` | Optional lists of providers and indexed companies. |
| `visaSponsorship` | `any` (default), `yes` or `no`. |
| `postedWithinDays` | Posting age from 1 to 365 days. |
| `excludeAgencies`, `enrichedOnly` | Agency exclusion defaults to true. AI-only defaults to false for API input and is selected in the Console prefill. |
| `sortBy` | `relevance` (default), `newest` or `salary_desc`. |
| `maxTotalJobs` | From 1 to 5,000. API default 500, Console prefill 25. |

## Direct board mode

Choose `direct` to fetch current listings from boards you are authorized to process. Use the employer’s board identifier as the slug. The original boards-only input and the `ai_tech_starter` preset continue to select direct mode when `mode` is omitted. The preset selects Figma (Greenhouse), Zoox (Lever) and Linear (Ashby).

```json
{
  "mode": "direct",
  "boards": [
    {"provider": "greenhouse", "slug": "figma"},
    {"provider": "lever", "slug": "zoox"},
    {"provider": "ashby", "slug": "linear"}
  ],
  "authorized": true,
  "workplaceFilter": "remote",
  "keywords": ["engineer", "Python"],
  "maxJobsPerBoard": 50,
  "maxTotalJobs": 100
}
```

For Workable, use `{"provider":"workable","slug":"your-account-slug"}`. The Actor reads the public account widget with job details enabled. Direct mode requires `authorized: true` and at least one board or the starter preset. Follow the board owner’s permissions and provider terms.

Direct filters use the posting title, technology mentions, workplace evidence and disclosed salary. `keywords` matches any supplied substring in the title or technology tags. `minSalaryUsd` applies to the annualized USD lower bound. `maxJobsPerBoard` defaults to 200 and accepts up to 1,000. Check `OUTPUT.boards` for the status of each board, including partial-source failures.

Explicit `mode: "feed"` selects indexed search even if boards are present. In feed mode, legacy keywords form the query when `query` is omitted. A legacy `workplaceFilter` supplies `remoteType` when omitted, with `remote` mapped to `any_remote`.

## Field dictionary

All three modes use the same 41 fields. Missing entries may be null, an empty list or an `unknown` classification. Use `key` to upsert records and `recordHash` to compare revisions. New runs can deliver the same key again.

| Field | Meaning |
| --- | --- |
| `key` | Stable source identity. Direct jobs use `provider:lowercase-slug:jobId`. |
| `provider` | ATS platform hosting the listing. |
| `companySlug` | Company’s board identifier. |
| `companyName` | Company display name, falling back to the slug when available. |
| `jobId` | Provider posting ID or shortcode, as a string. |
| `title` | Employer’s job title. |
| `department` | Employer’s department or team. |
| `workplace` | Legacy workplace classification such as remote, hybrid, onsite or unknown. |
| `workplaceReason` | Evidence used to assign the workplace classification. |
| `officeContradictionExcerpt` | Wording that conflicts with a remote label. Direct mode marks conflicting roles as unknown. |
| `locations` | Published location labels. |
| `remoteRegionEvidence` | Location labels or eligibility text supporting a remote region. |
| `remoteType` | Remote eligibility classification, including geographic restrictions when supported. |
| `salaryMin` | Disclosed lower base-pay amount in the source currency and period. |
| `salaryMax` | Disclosed upper base-pay amount in the source currency and period. |
| `salaryCurrency` | Source currency code, such as USD, GBP or EUR. |
| `salaryPeriod` | Pay interval, such as hour, week, month or year. |
| `salaryAnnualUsdEst` | Legacy annualized lower USD estimate. Direct mode uses 2,080 hours, 52 weeks or 12 months per year. |
| `salarySourceText` | Salary evidence from the posting or a rendering of the structured source band. |
| `salaryMinUsd` | Annual USD lower bound from the index or a disclosed USD band. |
| `salaryMaxUsd` | Annual USD upper bound. Direct mode leaves non-USD conversions empty. |
| `visaSponsorship` | Sponsorship classification, such as yes, no or unknown. |
| `seniority` | Legacy seniority classification. Direct mode uses title evidence. |
| `seniorityLevel` | Normalized career level. |
| `roleCategory` | Role family used by the feed search. |
| `techTags` | Legacy technology mentions extracted from the job. |
| `techStack` | Technologies associated with the role. |
| `isAgencySuspected` | Explicit signals of third-party recruiting where available. |
| `aiOneLineSummary` | Short AI description when the index supplies one. Demo summaries are fictional. |
| `enrichmentSource` | Provenance supplied by the index. Direct extraction uses `rules` and preview uses `synthetic`. |
| `postedAt` | Publication time or date reported by the source. |
| `jobUrl` | Link to the employer’s listing. |
| `applyUrl` | Employer application URL, or the listing containing the application form. |
| `sourceApiUrl` | Source posting API URL when available. |
| `sourceWorkplaceType` | Employer’s original workplace label. |
| `sourceIsRemote` | Employer’s original remote flag, when published. |
| `contentHash` | Source content fingerprint. Direct mode includes normalized legacy fields and posting text. |
| `capturedAt` | Capture time, using the feed observation or retrieval time when needed. |
| `firstSeenAt` | First observation in the index. Direct and demo use the current run’s observation. |
| `lastSeenAt` | Latest observation in the index. Direct and demo use the current run’s observation. |
| `recordHash` | Revision fingerprint for the normalized record. Locally generated hashes exclude observation times. |

## Integrations

### n8n

Use an **HTTP Request** node with the following settings. Store your Apify credential in an n8n Header Auth credential. A successful response contains the dataset items as a JSON array.

```text
Method                  POST
URL                     https://api.apify.com/v2/acts/cinnamony_scape~cross-ats-career-site-jobs-api/run-sync-get-dataset-items
Authentication          Header Auth (Authorization header, Bearer authentication)
Send Body               On
Body Content Type       JSON
JSON                    {"mode":"feed","query":"AI Engineer","remoteType":"any_remote","enrichedOnly":true,"maxTotalJobs":25}
```

### Python

```python
import os
import httpx

url = "https://api.apify.com/v2/acts/cinnamony_scape~cross-ats-career-site-jobs-api/run-sync-get-dataset-items"
response = httpx.post(
    url,
    headers={"Authorization": "Bearer " + os.environ["APIFY_TOKEN"]},
    json={"mode": "feed", "query": "AI Engineer", "maxTotalJobs": 25},
    timeout=120,
)
response.raise_for_status()
for job in response.json():
    print(job["title"], job["companyName"], job["jobUrl"])
```

### JavaScript (Node.js 18+)

```js
const url = "https://api.apify.com/v2/acts/cinnamony_scape~cross-ats-career-site-jobs-api/run-sync-get-dataset-items";
const response = await fetch(url, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${process.env.APIFY_TOKEN}`,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({mode: "feed", query: "AI Engineer", maxTotalJobs: 25})
});
if (!response.ok) throw new Error(`Apify returned HTTP ${response.status}`);
const jobs = await response.json();
console.table(jobs.map(({title, companyName, salaryMinUsd}) => ({title, companyName, salaryMinUsd})));
```

### MCP server

Add the Actor to a Streamable HTTP MCP client, sign in through Apify OAuth, and invoke the Actor tool with the quickstart input. For a free test, send `{}` and read the run’s `OUTPUT` record.

```json
{
  "mcpServers": {
    "startup-jobs": {
      "url": "https://mcp.apify.com/?actors=cinnamony_scape/cross-ats-career-site-jobs-api"
    }
  }
}
```

## Local export and service configuration

Use Python 3.10+ with the pinned requirements. For a local feed search or a self-hosted Actor, supply `INTEL_FEED_API_TOKEN` through the environment. `INTEL_FEED_BASE_URL` defaults to `https://api-hub.sicbot.cn/feed/v1`. The hosted Actor reads its own service credentials.

```sh
python -m src.cli --demo --out-dir work/demo
python -m src.cli --query "AI Engineer" --max-total-jobs 25 --out-dir work/feed
python -m src.cli --boards greenhouse:figma,lever:zoox --max-total-jobs 10 --out-dir work/direct
```

Each command writes `jobs.json`, `jobs.csv` and `summary.json`. Supplying `--boards` confirms authorization for the listed boards. The CSV exporter escapes spreadsheet formula prefixes.
