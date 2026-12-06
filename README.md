# Career Site Jobs API — Greenhouse, Lever & Ashby ATS Scraper

Turn Career Site Job Listings from boards you choose into one JSON or CSV feed. Use the Greenhouse jobs API, a Lever jobs scraper and the Ashby ATS API in a single run. Every live record links to its employer posting and official source API.

Build a Remote Jobs Dataset with office-policy evidence, or feed an AI Agent MCP workflow with salary bounds, stack tags and change hashes. A role labeled “Remote” that requires three office days a week is classified as `unknown` and includes the conflicting sentence. Live delivery costs **$2.50 / 1,000 jobs**, with zero startup fee and zero proxy overhead. At a comparison price of $12 / 1,000, a 4,000-row run costs $10 here versus $48. Apify's run pricing panel shows the effective price.

## Quickstart

Click **Start** with the prefilled input to collect up to 25 real, normalized jobs from Figma (Greenhouse), Zoox (Lever), and Linear (Ashby). Open **Output → Validated jobs** to view the records in the **Default Dataset**.

Set `demoMode: true` for the synthetic preview at **$0.000 in Actor event charges**. An empty API input `{}` also runs the preview. Open **Output → Synthetic demo result** (Storage → Key-value store → OUTPUT). Four fictional postings exercise all three adapters, including a conflicting remote label and an hourly USD range. The preview makes zero network requests to job boards and inserts zero dataset items. You can apply the filters to this preview.

## Run on your own boards

For each board you are authorized to process, use the slug from the employer's public board URL. A Greenhouse board ending in `/figma` has slug `figma`. Choose the **AI tech starter** preset for Figma (Greenhouse), Zoox (Lever) and Linear (Ashby), or supply boards explicitly. Confirm authorization for every selected board before a live run.

```json
{
  "boards": [{"provider":"greenhouse","slug":"figma"},{"provider":"ashby","slug":"linear"}],
  "authorized": true,
  "workplaceFilter": "remote",
  "keywords": ["engineer", "Python"],
  "maxJobsPerBoard": 100,
  "maxTotalJobs": 150
}
```

With the preset, use `{"preset":"ai_tech_starter","authorized":true,"maxTotalJobs":10}`. Each delivered live dataset row is one `apify-default-dataset-item` event. The maximum charge and item limits apply before insertion. A budget below the price of one record yields zero paid rows. Filters and deduplication run before delivery.

## Read the feed

| Field | Interpretation |
| --- | --- |
| `key`, `contentHash` | Upsert on provider, board and posting ID. Compare hashes to detect a change to normalized fields or description. Capture time is excluded. The same role on two ATSs retains two source identities. |
| `workplace`, `workplaceReason`, `officeContradictionExcerpt` | Remote, hybrid, onsite or unknown. A conflicting mandatory-office sentence is retained for review. `sourceWorkplaceType` and `sourceIsRemote` preserve employer signals. |
| `locations`, `remoteRegionEvidence` | Publisher location labels and explicit eligibility wording. Missing evidence stays empty. |
| `salaryMin`, `salaryMax`, `salaryCurrency`, `salaryPeriod`, `salarySourceText` | First disclosed base-pay band, favoring structured fields. Original currency and source wording are preserved where supplied. Plain dollar signs default to USD. A five-figure base range with unspecified period is treated as annual. |
| `salaryAnnualUsdEst` | Lower bound in USD per year. Hourly × 2,080, weekly × 52, monthly × 12. Other currencies and unknown periods produce null. `minSalaryUsd` filters on this estimate. |
| `seniority`, `techTags`, `isAgencySuspected` | Title-based seniority, technology mentions and explicit third-party recruiting language. Agency filtering defaults on. |
| `postedAt`, `capturedAt`, `jobUrl`, `applyUrl`, `sourceApiUrl` | Employer publication time when supplied, UTC capture time and original links. Greenhouse links to the job page containing its application form. |

`keywords` matches any substring in the title or technology tags. API limits default to 200 matches per board and 500 per run (maximum 1,000 and 5,000). Input order determines which boards fill the total cap. A failed board has its own error in OUTPUT. Check that summary before treating an empty dataset as an empty board. Deduplication is scoped to one run. A new run can deliver and charge for previously observed jobs.

Open **Output → Validated jobs** or choose JSON or CSV in the dataset export menu. Local CLI CSV exports escape spreadsheet formula prefixes. For data you intend to open in a spreadsheet, use the local exporter.

## Use with an MCP client

Configure this server in a client that supports Streamable HTTP and Apify OAuth. After publication, discover the Actor tool and submit the same input object as in Console. Empty input is a free way to verify the connection.

```json
{
  "mcpServers": {
    "career-jobs": {
      "url": "https://mcp.apify.com/?actors=cinnamony_scape/cross-ats-career-site-jobs-api"
    }
  }
}
```

## Local export

```sh
python -m src.cli --demo --out-dir work/demo
python -m src.cli --boards greenhouse:figma,lever:zoox,ashby:linear --max-total-jobs 10 --out-dir work/live
```

Supplying `--boards` declares authorization for those boards. Each command produces `jobs.json`, `jobs.csv` and `summary.json`.

## Source permissions

Use only public boards you own or have permission to process. Follow employer terms and applicable provider API terms, rate limits and reuse restrictions. Requests go directly to official read-only posting endpoints. This Actor handles published job listings and makes no applications. [Greenhouse Job Board API](https://developers.greenhouse.io/job-board.html) · [Greenhouse legal terms](https://www.greenhouse.com/legal) · [Lever Postings API](https://github.com/lever/postings-api) · [Lever terms](https://www.lever.co/terms-of-service/) · [Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api) · [Ashby terms](https://www.ashbyhq.com/terms)
