#!/usr/bin/env python3
"""
Manage external long-form guide metadata and local cache.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def registry_path() -> Path:
    return project_root() / "docs" / "external-guides.json"


def load_registry() -> dict:
    with open(registry_path(), encoding="utf-8") as handle:
        return json.load(handle)


def cache_abspath(guide: dict) -> Path:
    return project_root() / guide["cache_path"]


def list_guides(registry: dict) -> int:
    print("External Guide Registry")
    print("=======================")
    for guide in registry["guides"]:
        status = "cached" if cache_abspath(guide).exists() else "missing"
        print(f"- {guide['id']}")
        print(f"  title: {guide['title']}")
        print(f"  status: {status}")
        print(f"  license: {guide['license']}")
        print(f"  source: {guide['source_url']}")
        print(f"  cache: {guide['cache_path']}")
        print(f"  triggers: {', '.join(guide['trigger_keywords'])}")
    return 0


def fetch_guides(registry: dict, ids: list[str]) -> int:
    guides = {guide["id"]: guide for guide in registry["guides"]}
    selected: list[dict]
    if ids:
        unknown = [guide_id for guide_id in ids if guide_id not in guides]
        if unknown:
            print(f"[ERROR] Unknown guide ids: {', '.join(unknown)}", file=sys.stderr)
            return 1
        selected = [guides[guide_id] for guide_id in ids]
    else:
        selected = registry["guides"]

    failed = 0
    for guide in selected:
        try:
            with urllib.request.urlopen(guide["raw_url"], timeout=30) as response:
                body = response.read()
            target = cache_abspath(guide)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            print(f"[OK] Cached {guide['id']} -> {guide['cache_path']}")
        except (urllib.error.URLError, OSError) as err:
            print(f"[ERROR] Failed to fetch {guide['id']}: {err}", file=sys.stderr)
            failed = 1
    return failed


def show_usage(registry: dict) -> int:
    policy = registry["usage_policy"]
    print("Usage Policy")
    print("============")
    print(policy["goal"])
    print()
    print("Read order:")
    for item in policy["read_order"]:
        print(f"- {item}")
    print()
    print("Copyright notes:")
    for item in policy["copyright_notes"]:
        print(f"- {item}")
    return 0


def show_setup(registry: dict) -> int:
    print("External Guide Setup")
    print("====================")
    print("1. List available guides")
    print("   cargo make guides-list")
    print()
    print("2. Review the minimal-context usage policy")
    print("   cargo make guides-usage")
    print()
    print("3. Fetch only the guide you need into local cache")
    print("   cargo make guides-fetch <guide-id>")
    print()
    print("4. Re-run the list command to confirm cache status")
    print("   cargo make guides-list")
    print()
    print("Current guide ids:")
    for guide in registry["guides"]:
        print(f"- {guide['id']}")
    return 0


def show_help() -> int:
    print("Usage:")
    print("  cargo make guides-list")
    print("  cargo make guides-fetch <guide-id ...>")
    print("  cargo make guides-usage")
    print("  cargo make guides-setup")
    return 0


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "help"
    registry = load_registry()

    if command == "list":
        return list_guides(registry)
    if command == "fetch":
        return fetch_guides(registry, argv[2:])
    if command == "usage":
        return show_usage(registry)
    if command == "setup":
        return show_setup(registry)
    if command in {"help", "--help", "-h"}:
        return show_help()

    print(f"[ERROR] Unknown command: {command}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
