#!/usr/bin/env bash
set -euo pipefail

: "${APIFY_TOKEN:?Set APIFY_TOKEN before running this script (export APIFY_TOKEN=...)}"

curl -sS -X POST \
  "https://api.apify.com/v2/acts/sena.mp4~domain-enricher/run-sync-get-dataset-items?token=${APIFY_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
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
  }'
