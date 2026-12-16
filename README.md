# B2B Domain Enricher — Examples & n8n Template

Code examples, sample JSON payloads, and an importable n8n lead qualification workflow for the [B2B Domain Enricher](https://apify.com/sena.mp4/domain-enricher) Apify Actor (`sena.mp4/domain-enricher`).
You can inspect real output on 50 live stores before writing any code in the [50-store live demo Task](https://apify.com/sena.mp4/domain-enricher/examples/domain-enricher-task).

## What it extracts, architecture, and pricing

For each input domain, the Actor returns a structured record containing:

- Request and resolution metadata: `input`, `domain`, `finalDomain`, `finalUrl`, `httpStatus`, `status`, `error`, `pagesVisitedCount`, `pagesVisited`, `robotsTxtChecked`
- Page metadata: `title`, `metaDescription`, `language`
- Contacts and forms: `emails`, `genericEmails`, `personalEmails`, `personalEmailsFilteredOut`, `personalEmailsIncluded`, `phones`, `whatsappLinks` (`wa.me`), `hasContactForm`, `socialLinks`
- DNS MX validation: `hasValidMx`, `emailProvider` (Google Workspace, Microsoft 365, Proofpoint, Mimecast, Zoho Mail, and others), `mxRecords`
- Ad pixels and tech stack (45+ detections, including Shopify `web-pixels-manager` and `gtm.js` inspection): `adPixels`, `runsMetaAds`, `runsGoogleAds`, `runsTikTokAds`, `techStack`, `techByCategory`

By default, `includePersonalEmails` is `false` so only generic corporate/role-based addresses (`contact@`, `sales@`, `support@`) are returned for GDPR/LGPD minimization.

Instead of spinning up Chromium or Playwright, the Actor runs as a lightweight Python process using `curl_cffi` and async DNS lookups on 512 MB RAM. Skipping headless browsers avoids heavy memory overhead, keeps cold starts short, and lets batches of 1,000 domains finish in a single 512 MB container without OOMs.

Pricing is flat at `$2.00 per 1,000 valid domains` (`status: "ok"`). Dead sites, timeouts, invalid domains, and Cloudflare blocks cost `$0`, and DNS MX detection (`hasValidMx`, `emailProvider`, `mxRecords`) is still returned in the dataset for those rows at no charge.

## Apify Cloud benchmarks (Build 0.2.4, 512 MB RAM)

| Dataset | Result | Runtime | Memory |
| --- | --- | --- | --- |
| 50 real D2C & SaaS domains | 48/50 `ok` (96%), 39 with active ad pixels | ~35s | < 290 MiB, 0 OOM |
| 1,000 commercial Tranco domains (batch 1, zero HTTP pre-filtering) | 849/1,000 `ok` | 13.5 min | < 290 MiB, 0 OOM |
| 1,000 commercial Tranco domains (batch 2, zero HTTP pre-filtering) | 837/1,000 `ok` | 16.4 min | < 290 MiB, 0 OOM |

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

See [examples/sample_output.json](examples/sample_output.json) for a 3-domain sample including a Shopify store, a Brazilian company with WhatsApp and RD Station, and a `$0` `blocked_cloudflare` record with its MX provider preserved.

```json
{
  "input": "https://nordicbrewgoods.com",
  "domain": "nordicbrewgoods.com",
  "finalDomain": "nordicbrewgoods.com",
  "finalUrl": "https://nordicbrewgoods.com/",
  "httpStatus": 200,
  "status": "ok",
  "error": null,
  "title": "Nordic Brew Goods | Specialty Coffee Equipment",
  "metaDescription": "Precision pour-over brewers, grinders, and accessories shipped worldwide.",
  "language": "en",
  "emails": [
    "support@nordicbrewgoods.com",
    "wholesale@nordicbrewgoods.com"
  ],
  "genericEmails": [
    "support@nordicbrewgoods.com",
    "wholesale@nordicbrewgoods.com"
  ],
  "personalEmails": [],
  "personalEmailsFilteredOut": 1,
  "hasValidMx": true,
  "emailProvider": "Google Workspace",
  "mxRecords": [
    "aspmx.l.google.com",
    "alt1.aspmx.l.google.com",
    "alt2.aspmx.l.google.com"
  ],
  "phones": [
    "+14155550192"
  ],
  "whatsappLinks": [],
  "hasContactForm": true,
  "socialLinks": {
    "instagram": [
      "https://www.instagram.com/nordicbrewgoods"
    ],
    "linkedin": [
      "https://www.linkedin.com/company/nordic-brew-goods"
    ]
  },
  "adPixels": [
    "Google Ads",
    "Meta Pixel"
  ],
  "runsMetaAds": true,
  "runsGoogleAds": true,
  "runsTikTokAds": false,
  "techStack": [
    "Google Ads",
    "Google Analytics 4",
    "Google Tag Manager",
    "Klaviyo",
    "Meta Pixel",
    "Shopify"
  ],
  "techByCategory": {
    "ads": [
      "Google Ads",
      "Meta Pixel"
    ],
    "analytics": [
      "Google Analytics 4",
      "Google Tag Manager"
    ],
    "crm_marketing": [
      "Klaviyo"
    ],
    "ecommerce": [
      "Shopify"
    ]
  },
  "robotsTxtChecked": true,
  "personalEmailsIncluded": false,
  "pagesVisitedCount": 2,
  "pagesVisited": [
    "https://nordicbrewgoods.com/",
    "https://nordicbrewgoods.com/pages/contact"
  ]
}
```

## Quickstart

### Python

```bash
pip install -r examples/requirements.txt
export APIFY_TOKEN="your_apify_token"
python examples/enrich_domains.py
```

Pass custom domains or export results to CSV/JSON:

```bash
python examples/enrich_domains.py shopify.com klaviyo.com --csv leads.csv --json full_output.json
```

### cURL

```bash
export APIFY_TOKEN="your_apify_token"
bash examples/run_curl.sh
```

### n8n workflow

1. Open your n8n workspace and choose **Import from File** (or paste the contents of [templates/n8n-lead-qualification.json](templates/n8n-lead-qualification.json)).
2. Expose `APIFY_TOKEN` in your n8n environment variables, or switch the `Enrich Domains (Apify)` node to use an n8n HTTP Header Auth credential.
3. Run the workflow. It enriches the sample domains, keeps leads where `status == "ok"`, `adPixels` is non-empty, and `emailProvider == "Google Workspace"`, and outputs flat fields ready for Google Sheets, Smartlead, or your CRM.

## Missing a tech signature or ad pixel?

If you run into a SaaS tool, e-commerce platform, or ad pixel that the Actor does not detect yet, open an Issue in this repository with a public example domain and the script or marker to match.
