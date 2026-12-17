#!/usr/bin/env python3
"""Call the B2B Domain Enricher Apify Actor and print/export enriched leads."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import requests

API_BASE_URL = "https://api.apify.com/v2"
ACTOR_ID = "sena.mp4~domain-enricher"
TERMINAL_STATUSES = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}
ACTIVE_STATUSES = {"READY", "RUNNING", "ABORTING", "TIMING-OUT"}
DEFAULT_POLL_WAIT_SECS = 60
DEFAULT_MAX_POLL_ATTEMPTS = 60
DATASET_PAGE_LIMIT = 1000
DEFAULT_MAX_CHARGE_USD = 0.25
TRANSIENT_HTTP_STATUSES = {429, 500, 502, 503, 504}
TRANSIENT_RETRY_DELAYS = (2, 4, 8)

DEFAULT_DOMAINS = [
    "rdstation.com",
    "nuvemshop.com.br",
    "olist.com",
]


def _default_max_charge() -> float:
    raw = os.environ.get("APIFY_MAX_CHARGE_USD", "").strip()
    if not raw:
        return DEFAULT_MAX_CHARGE_USD
    try:
        value = float(raw)
    except ValueError as exc:
        raise SystemExit(f"Invalid APIFY_MAX_CHARGE_USD={raw!r}: must be a positive number.") from exc
    if value <= 0:
        raise SystemExit(f"Invalid APIFY_MAX_CHARGE_USD={raw!r}: must be > 0.")
    return value


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Enrich B2B domains via the Apify B2B Domain Enricher Actor."
    )
    parser.add_argument(
        "domains",
        nargs="*",
        default=DEFAULT_DOMAINS,
        help="Domains or URLs to enrich (defaults to 3 sample domains).",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=4,
        help="maxPagesPerDomain (1-8, default: 4).",
    )
    parser.add_argument(
        "--include-personal-emails",
        action="store_true",
        help="Set includePersonalEmails=true (disabled by default for GDPR/LGPD).",
    )
    parser.add_argument(
        "--max-charge",
        type=float,
        default=_default_max_charge(),
        help=(
            f"maxTotalChargeUsd spend cap for the run "
            f"(default: {DEFAULT_MAX_CHARGE_USD} or APIFY_MAX_CHARGE_USD)."
        ),
    )
    parser.add_argument(
        "--max-poll-attempts",
        type=int,
        default=DEFAULT_MAX_POLL_ATTEMPTS,
        help=f"Maximum poll iterations before aborting wait (default: {DEFAULT_MAX_POLL_ATTEMPTS}).",
    )
    parser.add_argument(
        "--json",
        dest="json_path",
        type=Path,
        help="Optional path to write full dataset results as JSON.",
    )
    parser.add_argument(
        "--csv",
        dest="csv_path",
        type=Path,
        help="Optional path to export ok results as CSV.",
    )
    args = parser.parse_args()
    if args.max_charge is not None and args.max_charge <= 0:
        parser.error("--max-charge must be greater than 0.")
    return args


def _get_with_retries(
    url: str,
    *,
    headers: dict[str, str],
    params: dict[str, Any],
    timeout: int | float,
) -> requests.Response:
    last_exc: Exception | None = None
    for attempt in range(len(TRANSIENT_RETRY_DELAYS) + 1):
        try:
            response = requests.get(url, headers=headers, params=params, timeout=timeout)
        except (requests.Timeout, requests.ConnectionError) as exc:
            last_exc = exc
            if attempt >= len(TRANSIENT_RETRY_DELAYS):
                raise
            time.sleep(TRANSIENT_RETRY_DELAYS[attempt])
            continue

        if response.status_code in TRANSIENT_HTTP_STATUSES and attempt < len(TRANSIENT_RETRY_DELAYS):
            time.sleep(TRANSIENT_RETRY_DELAYS[attempt])
            continue

        response.raise_for_status()
        return response

    assert last_exc is not None
    raise last_exc


def start_run(
    token: str,
    payload: dict[str, Any],
    max_total_charge_usd: float | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {}
    if max_total_charge_usd is not None:
        params["maxTotalChargeUsd"] = max_total_charge_usd

    response = requests.post(
        f"{API_BASE_URL}/acts/{ACTOR_ID}/runs",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        params=params or None,
        json=payload,
        timeout=60,
    )
    response.raise_for_status()
    body = response.json()
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict) or not data.get("id"):
        raise RuntimeError(f"Unexpected start-run response format: {body!r}")
    return data


def wait_for_run(
    token: str,
    run_id: str,
    initial_data: dict[str, Any] | None = None,
    poll_wait_secs: int = DEFAULT_POLL_WAIT_SECS,
    max_poll_attempts: int = DEFAULT_MAX_POLL_ATTEMPTS,
) -> dict[str, Any]:
    data = dict(initial_data) if isinstance(initial_data, dict) else {"id": run_id, "status": "READY"}
    status = data.get("status")
    attempts = 0

    while status not in TERMINAL_STATUSES:
        if status not in ACTIVE_STATUSES:
            raise RuntimeError(
                f"Apify run {run_id} returned unexpected status '{status}'."
            )
        if attempts >= max_poll_attempts:
            raise RuntimeError(
                f"Apify run {run_id} did not finish within {max_poll_attempts} poll attempts "
                f"(last status: '{status}')."
            )
        attempts += 1
        response = _get_with_retries(
            f"{API_BASE_URL}/actor-runs/{run_id}",
            headers={"Authorization": f"Bearer {token}"},
            params={"waitForFinish": poll_wait_secs},
            timeout=poll_wait_secs + 15,
        )
        body = response.json()
        next_data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(next_data, dict):
            raise RuntimeError(f"Unexpected poll response format for run {run_id}: {body!r}")
        data = next_data
        status = data.get("status")

    if status != "SUCCEEDED":
        raise RuntimeError(
            f"Apify run {run_id} ended with status '{status}'. "
            f"Inspect run details in Apify Console: https://console.apify.com/actors/runs/{run_id}"
        )
    return data


def fetch_dataset_items(
    token: str,
    dataset_id: str,
    limit: int = DATASET_PAGE_LIMIT,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    offset = 0

    while True:
        response = _get_with_retries(
            f"{API_BASE_URL}/datasets/{dataset_id}/items",
            headers={"Authorization": f"Bearer {token}"},
            params={
                "clean": "true",
                "format": "json",
                "offset": offset,
                "limit": limit,
            },
            timeout=60,
        )
        batch = response.json()
        if not isinstance(batch, list):
            raise RuntimeError(f"Unexpected dataset response format: {type(batch).__name__}")
        if not batch:
            break
        items.extend(batch)
        offset += len(batch)
        total_hdr = response.headers.get("X-Apify-Pagination-Total")
        total = int(total_hdr) if total_hdr and total_hdr.isdigit() else None
        if (total is not None and offset >= total) or (total is None and len(batch) < limit):
            break

    return items


def enrich_domains(
    token: str,
    domains: list[str],
    max_pages_per_domain: int = 4,
    include_personal_emails: bool = False,
    max_total_charge_usd: float | None = None,
    max_poll_attempts: int = DEFAULT_MAX_POLL_ATTEMPTS,
) -> list[dict[str, Any]]:
    payload = {
        "domains": domains,
        "maxPagesPerDomain": max_pages_per_domain,
        "respectRobotsTxt": True,
        "includePersonalEmails": include_personal_emails,
        "checkMxRecords": True,
        "maxConcurrency": 25,
        "scanTagManager": True,
        "proxyConfiguration": {
            "useApifyProxy": True,
        },
    }

    run_data = start_run(
        token=token,
        payload=payload,
        max_total_charge_usd=max_total_charge_usd,
    )
    final_run = wait_for_run(
        token=token,
        run_id=run_data["id"],
        initial_data=run_data,
        max_poll_attempts=max_poll_attempts,
    )
    dataset_id = final_run.get("defaultDatasetId")
    if not dataset_id:
        raise RuntimeError(f"Apify run {run_data['id']} succeeded without a defaultDatasetId.")
    return fetch_dataset_items(token=token, dataset_id=dataset_id)


def write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    fieldnames = [
        "domain",
        "status",
        "emailProvider",
        "hasValidMx",
        "emails",
        "whatsappLinks",
        "adPixels",
        "techStack",
        "hasContactForm",
        "finalUrl",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in rows:
            writer.writerow(
                {
                    "domain": item.get("domain") or item.get("input") or "",
                    "status": item.get("status") or "",
                    "emailProvider": item.get("emailProvider") or "",
                    "hasValidMx": item.get("hasValidMx"),
                    "emails": "; ".join(item.get("emails") or []),
                    "whatsappLinks": "; ".join(item.get("whatsappLinks") or []),
                    "adPixels": "; ".join(item.get("adPixels") or []),
                    "techStack": "; ".join(item.get("techStack") or []),
                    "hasContactForm": item.get("hasContactForm"),
                    "finalUrl": item.get("finalUrl") or "",
                }
            )


def print_summary(items: list[dict[str, Any]]) -> None:
    ok_items = [item for item in items if item.get("status") == "ok"]
    non_ok_items = [item for item in items if item.get("status") != "ok"]

    print(
        f"Received {len(items)} total results: "
        f"{len(ok_items)} ok (billed), {len(non_ok_items)} non-ok ($0).\n"
    )

    for item in ok_items:
        domain = item.get("domain") or item.get("input")
        mx = item.get("emailProvider") or "Unknown"
        emails = ", ".join(item.get("emails") or []) or "none"
        pixels = ", ".join(item.get("adPixels") or []) or "none"
        tech = ", ".join(item.get("techStack") or []) or "none"

        print(f"- {domain}")
        print(f"  MX:     {mx}")
        print(f"  Emails: {emails}")
        print(f"  Pixels: {pixels}")
        print(f"  Tech:   {tech}")

    if non_ok_items:
        print("\nNon-ok domains ($0 charge, DNS MX still included when available):")
        for item in non_ok_items:
            domain = item.get("domain") or item.get("input")
            status = item.get("status")
            mx = item.get("emailProvider") or "Unknown"
            print(f"- {domain}: status={status}, MX={mx}")


def main() -> int:
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        print(
            "Error: APIFY_TOKEN environment variable is not set.\n"
            "Set it before running:\n"
            "  export APIFY_TOKEN='your_apify_token'   # macOS/Linux\n"
            "  $env:APIFY_TOKEN='your_apify_token'     # PowerShell",
            file=sys.stderr,
        )
        return 1

    args = parse_args()

    try:
        items = enrich_domains(
            token=token,
            domains=args.domains,
            max_pages_per_domain=args.max_pages,
            include_personal_emails=args.include_personal_emails,
            max_total_charge_usd=args.max_charge,
            max_poll_attempts=args.max_poll_attempts,
        )
    except requests.HTTPError as exc:
        print(f"Apify API error ({exc.response.status_code}): {exc.response.text}", file=sys.stderr)
        return 1
    except (requests.RequestException, RuntimeError) as exc:
        print(f"Enrichment failed: {exc}", file=sys.stderr)
        return 1

    print_summary(items)

    if args.json_path:
        args.json_path.write_text(
            json.dumps(items, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"\nSaved full JSON output to {args.json_path}")

    if args.csv_path:
        ok_items = [item for item in items if item.get("status") == "ok"]
        write_csv(ok_items, args.csv_path)
        print(f"Saved {len(ok_items)} ok rows to {args.csv_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
