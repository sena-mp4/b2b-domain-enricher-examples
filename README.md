# B2B Domain Enricher — Examples & n8n Template

Code examples, sample JSON payloads, and an importable n8n lead qualification workflow for the [B2B Domain Enricher](https://apify.com/sena.mp4/domain-enricher) Apify Actor (`sena.mp4/domain-enricher`).

- **Inspect real output from 50 live stores:** [CSV](examples/benchmark_50_stores.csv) / [JSON](examples/benchmark_50_stores.json)
- **Run this exact 50-store Task on Apify:** [50-store live demo Task](https://apify.com/sena.mp4/domain-enricher/examples/domain-enricher-task)

## What it extracts, architecture, and pricing

For each input domain, the Actor returns a structured record containing:

- Request and resolution metadata: `input`, `domain`, `finalDomain`, `finalUrl`, `httpStatus`, `status`, `error`, `pagesVisitedCount`, `pagesVisited`, `robotsTxtChecked`
- Page metadata: `title`, `metaDescription`, `language`
- Contacts and forms: `emails`, `genericEmails`, `personalEmails`, `personalEmailsFilteredOut`, `personalEmailsIncluded`, `phones`, `whatsappLinks` (`wa.me`), `hasContactForm`, `socialLinks`
- DNS MX, SPF, DMARC & tech signals: `hasValidMx`, `emailProvider` (Google Workspace, Microsoft 365, Proofpoint, Mimecast, Zoho Mail, and others), `mxRecords`, `spfRecord`, `spfIncludes`, `dmarcPolicy` (`none`, `quarantine`, `reject`), and `dnsTechSignals` (15+ SaaS/deliverability tools detected via TXT/SPF)
- Ad pixels and tech stack (45+ detections, including Shopify `web-pixels-manager` and `gtm.js` inspection): `adPixels`, `runsMetaAds`, `runsGoogleAds`, `runsTikTokAds`, `techStack`, `techByCategory`

By default, `includePersonalEmails` is `false` so only generic corporate/role-based addresses (`contact@`, `sales@`, `support@`) are returned for GDPR/LGPD minimization.

Instead of spinning up Chromium or Playwright, the Actor runs as a lightweight Python process using `curl_cffi` and async DNS lookups on 512 MB RAM. Skipping headless browsers avoids heavy memory overhead, keeps cold starts short, and lets batches of 1,000 domains finish in a single 512 MB container without OOMs.

Pricing is flat at `$2.00 per 1,000 valid domains` (`status: "ok"`). Dead sites, timeouts, invalid domains, and Cloudflare blocks cost `$0`, and DNS MX/SPF/DMARC & `dnsTechSignals` (`hasValidMx`, `emailProvider`, `mxRecords`, `spfRecord`, `spfIncludes`, `dmarcPolicy`, `dnsTechSignals`) are still returned in the dataset for those rows at no charge.

## Apify Cloud benchmarks (512 MB RAM)

| Dataset | Result | Runtime | Memory |
| --- | --- | --- | --- |
| 50 real D2C & SaaS domains (Build 0.3.2, `maxConcurrency: 5`) | 47/50 `ok` (94%), 35 with ad pixels, 47 SPF, 48 DMARC, 46 `dnsTechSignals` | ~67s | < 154 MiB, 0 OOM |
| 1,000 commercial Tranco domains (batch 1, Build 0.2.4, zero HTTP pre-filtering) | 849/1,000 `ok` | 13.5 min | < 290 MiB, 0 OOM |
| 1,000 commercial Tranco domains (batch 2, Build 0.2.4, zero HTTP pre-filtering) | 837/1,000 `ok` | 16.4 min | < 290 MiB, 0 OOM |

## Input and output schema

### Input JSON

```json
{
  "domains": [
    "rdstation.com",
    "nuvemshop.com.br",
    "olist.com"
  ],
  "maxPagesPerDomain": 4,
  "respectRobotsTxt": true,
  "includePersonalEmails": false,
  "checkMxRecords": true,
  "maxConcurrency": 25,
  "scanTagManager": true,
  "proxyConfiguration": {
    "useApifyProxy": true
  }
}
```

### Output JSON (single item)

See [examples/sample_output.json](examples/sample_output.json) for a 3-domain sample (`chubbiesshorts.com`, `sallve.com.br`, and `luisaviaroma.com`) including a Shopify store, a Brazilian company with WhatsApp and Klaviyo, and a `$0` `blocked_cloudflare` record with its MX provider preserved.

Unedited output from v0.3 (Build 0.3.2, `includePersonalEmails: false`).

```json
{
  "input": "chubbiesshorts.com",
  "domain": "chubbiesshorts.com",
  "finalDomain": "chubbiesshorts.com",
  "finalUrl": "https://www.chubbiesshorts.com/",
  "httpStatus": 200,
  "status": "ok",
  "title": "Chubbies Shorts - Proper Length Men's Shorts & So Much More",
  "metaDescription": "The weekend has arrived. Get the good times fired up. Shop our raddest weekend-built gear, and get free shipping & free returns.",
  "language": "en",
  "emails": [
    "support@chubbies.com"
  ],
  "genericEmails": [
    "support@chubbies.com"
  ],
  "personalEmails": [],
  "personalEmailsFilteredOut": 0,
  "hasValidMx": true,
  "emailProvider": "Microsoft 365",
  "mxRecords": [
    "chubbiesshorts-com.mail.protection.outlook.com"
  ],
  "spfRecord": "v=spf1 include:spf.protection.outlook.com include:mailgun.org include:klaviyomail.com include:mail.epcservices.com include:mail.zendesk.com include:customeriomail.com ~all",
  "spfIncludes": [
    "spf.protection.outlook.com",
    "mailgun.org",
    "klaviyomail.com",
    "mail.epcservices.com",
    "mail.zendesk.com",
    "customeriomail.com"
  ],
  "dmarcPolicy": "none",
  "dnsTechSignals": [
    "Atlassian",
    "Klaviyo",
    "Mailgun",
    "Zendesk"
  ],
  "phones": [],
  "whatsappLinks": [],
  "hasContactForm": true,
  "socialLinks": {
    "instagram": [
      "https://www.instagram.com/chubbies"
    ],
    "facebook": [
      "https://www.facebook.com/chubbies"
    ],
    "tiktok": [
      "https://www.tiktok.com/@chubbiesshorts"
    ]
  },
  "adPixels": [
    "Google Ads",
    "Meta Pixel",
    "Microsoft Ads (UET)",
    "Pinterest Tag",
    "Reddit Pixel",
    "Snap Pixel",
    "TikTok Pixel"
  ],
  "runsMetaAds": true,
  "runsGoogleAds": true,
  "runsTikTokAds": true,
  "techStack": [
    "Cloudflare",
    "Google Ads",
    "Google Tag Manager",
    "Klaviyo",
    "Mailgun",
    "Meta Pixel",
    "Microsoft Ads (UET)",
    "Microsoft Clarity",
    "Pinterest Tag",
    "Reddit Pixel",
    "Shopify",
    "Snap Pixel",
    "TikTok Pixel",
    "Zendesk"
  ],
  "techByCategory": {
    "ads": [
      "Google Ads",
      "Meta Pixel",
      "Microsoft Ads (UET)",
      "Pinterest Tag",
      "Reddit Pixel",
      "Snap Pixel",
      "TikTok Pixel"
    ],
    "analytics": [
      "Google Tag Manager",
      "Microsoft Clarity"
    ],
    "ecommerce": [
      "Shopify"
    ],
    "infrastructure": [
      "Cloudflare"
    ],
    "crm_marketing": [
      "Klaviyo",
      "Zendesk"
    ],
    "email_delivery": [
      "Mailgun"
    ]
  },
  "robotsTxtChecked": true,
  "personalEmailsIncluded": false,
  "pagesVisitedCount": 3,
  "pagesVisited": [
    "https://www.chubbiesshorts.com/",
    "https://www.chubbiesshorts.com/pages/help",
    "https://www.chubbiesshorts.com/pages/about-us"
  ]
}
```

## Quickstart

All integrations use the official Apify v2 **async flow** (`Start -> Poll (?waitForFinish=60) -> Fetch Dataset Items`) with an explicit `maxTotalChargeUsd` spend cap so large batches never hit the 300s `run-sync-get-dataset-items` HTTP timeout.

### Python

```bash
pip install -r examples/requirements.txt
export APIFY_TOKEN="your_apify_token"
python examples/enrich_domains.py --max-charge 0.25
```

Pass custom domains or export results to CSV/JSON:

```bash
python examples/enrich_domains.py shopify.com klaviyo.com --max-charge 0.25 --csv leads.csv --json full_output.json
```

### cURL

```bash
export APIFY_TOKEN="your_apify_token"
bash examples/run_curl.sh
```

`examples/run_curl.sh` defaults to the 3-step async flow (`POST /runs` -> `GET /actor-runs/{runId}?waitForFinish=60` -> `GET /datasets/{datasetId}/items?clean=true`). For small quick batches (`< 150` domains / `< 5 min`), `USE_SYNC=1 bash examples/run_curl.sh` is also documented with `timeout=280`.

### n8n workflow

1. Open your n8n workspace and choose **Import from File** (or paste the contents of [templates/n8n-lead-qualification.json](templates/n8n-lead-qualification.json)).
2. Expose `APIFY_TOKEN` in your n8n environment variables, or switch the `Start Enricher Run (Apify)`, `Poll Run Status`, and `Fetch Dataset Items` nodes to use an n8n HTTP Header Auth credential.
3. Run the workflow. It starts an async run with `maxTotalChargeUsd`, polls until `SUCCEEDED` (exiting cleanly on `FAILED`/`ABORTED`/`TIMED-OUT`), keeps leads where `status == "ok"`, `adPixels` is non-empty, and `emailProvider == "Google Workspace"`, and outputs flat fields ready for Google Sheets, Smartlead, or your CRM.

## Missing a tech signature or ad pixel?

If you run into a SaaS tool, e-commerce platform, or ad pixel that the Actor does not detect yet, open an Issue in this repository with a public example domain and the script or marker to match.
