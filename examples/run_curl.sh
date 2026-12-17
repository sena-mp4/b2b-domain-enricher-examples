#!/usr/bin/env bash
set -euo pipefail

: "${APIFY_TOKEN:?Set APIFY_TOKEN before running this script (export APIFY_TOKEN=...)}"

MAX_CHARGE_USD="${APIFY_MAX_CHARGE_USD:-0.25}"
ACTOR_ID="sena.mp4~domain-enricher"

PAYLOAD='{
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

# ==============================================================================
# OPTIONAL SYNC ENDPOINT (USE_SYNC=1)
# WARNING: Quick batches only (< 150 domains / < 5 min)!
# `run-sync-get-dataset-items` has a hard 300s HTTP 408 timeout that does NOT
# abort the Actor run on Apify (the run continues billing in the background).
# ==============================================================================
if [[ "${USE_SYNC:-0}" == "1" ]]; then
  curl -sS --fail-with-body --max-time 305 -X POST \
    "https://api.apify.com/v2/acts/${ACTOR_ID}/run-sync-get-dataset-items?timeout=280&maxTotalChargeUsd=${MAX_CHARGE_USD}" \
    -H "Authorization: Bearer ${APIFY_TOKEN}" \
    -H "Content-Type: application/json" \
    -d "${PAYLOAD}"
  exit 0
fi

# ==============================================================================
# RECOMMENDED ASYNC FLOW (Start -> Smart Poll -> Fetch Dataset Items)
# ==============================================================================

# 1. Start Actor run asynchronously with explicit spend cap
START_JSON=$(curl -sS --fail-with-body --max-time 60 -X POST \
  "https://api.apify.com/v2/acts/${ACTOR_ID}/runs?maxTotalChargeUsd=${MAX_CHARGE_USD}" \
  -H "Authorization: Bearer ${APIFY_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "${PAYLOAD}")

RUN_ID=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["id"])' <<< "${START_JSON}")
STATUS=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["status"])' <<< "${START_JSON}")
DATASET_ID=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["defaultDatasetId"])' <<< "${START_JSON}")

# 2. Smart Poll (?waitForFinish=60) until terminal status
ATTEMPTS=0
MAX_ATTEMPTS=60
while [[ "${STATUS}" == "READY" || "${STATUS}" == "RUNNING" || "${STATUS}" == "ABORTING" || "${STATUS}" == "TIMING-OUT" ]]; do
  ATTEMPTS=$((ATTEMPTS + 1))
  if (( ATTEMPTS > MAX_ATTEMPTS )); then
    echo "Timed out waiting for run ${RUN_ID} (last status: ${STATUS})" >&2
    exit 1
  fi
  POLL_JSON=$(curl -sS --fail-with-body --max-time 75 --retry 3 --retry-delay 2 --retry-connrefused \
    "https://api.apify.com/v2/actor-runs/${RUN_ID}?waitForFinish=60" \
    -H "Authorization: Bearer ${APIFY_TOKEN}")
  STATUS=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["status"])' <<< "${POLL_JSON}")
done

if [[ "${STATUS}" != "SUCCEEDED" ]]; then
  echo "Run ${RUN_ID} ended with status: ${STATUS}" >&2
  exit 1
fi

# 3. Fetch clean dataset items
curl -sS --fail-with-body --max-time 60 --retry 3 --retry-delay 2 --retry-connrefused \
  "https://api.apify.com/v2/datasets/${DATASET_ID}/items?clean=true&format=json&offset=0&limit=1000" \
  -H "Authorization: Bearer ${APIFY_TOKEN}"
