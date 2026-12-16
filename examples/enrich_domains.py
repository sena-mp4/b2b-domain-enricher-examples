#!/usr/bin/env python3
"""Call the B2B Domain Enricher Apify Actor and print/export enriched leads."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any

import requests

ACTOR_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "sena.mp4~domain-enricher/run-sync-get-dataset-items"
)

DEFAULT_DOMAINS = [
    "rdstation.com",
    "nuvemshop.com.br",
    "olist.com",
]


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
    return parser.parse_args()


def enrich_domains(
    token: str,
    domains: list[str],
    max_pages_per_domain: int = 4,
    include_personal_emails: bool = False,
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

    response = requests.post(
        ACTOR_ENDPOINT,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=300,
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        raise RuntimeError(f"Unexpected API response format: {type(data).__name__}")
    return data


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
        )
    except requests.HTTPError as exc:
        print(f"Apify API error ({exc.response.status_code}): {exc.response.text}", file=sys.stderr)
        return 1
    except requests.RequestException as exc:
        print(f"Request failed: {exc}", file=sys.stderr)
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
