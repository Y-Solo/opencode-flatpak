#!/usr/bin/env python3
"""Resolve the latest OpenCode Desktop release and update the manifests.

Source of truth: the official OpenCode update API
(https://opencode.ai/update/api/latest/desktop/opencode), which returns the
version and, for each target, the versioned download URL + SHA-256 + size.

When the version changes (or --force is passed), rewrite the managed .deb
source block of io.github.ysolo.OpenCode.yml, VERSION and the AppStream
release entry in metainfo.xml. The publish workflow only builds when the
output 'changed' is true; the commit happens after a successful deploy.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.request

API_URL = "https://opencode.ai/update/api/latest/desktop/opencode"
BEGIN = "      # BEGIN opencode-deb"
END = "      # END opencode-deb"
ARCH_TARGETS = (("x86_64", "linux-x64-deb"), ("aarch64", "linux-arm64-deb"))


def set_output(key: str, value: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{key}={value}\n")
    print(f"{key}={value}")


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "opencode-flatpak-publisher"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def render_sources(data: dict) -> str:
    targets = data.get("metadata", {}).get("targets", {})
    lines = [
        BEGIN,
        "      # Managed by scripts/resolve-release.py from the publish workflow: both",
        "      # official OpenCode Desktop .deb assets, URL + SHA-256 pinned.",
    ]
    for arch, target in ARCH_TARGETS:
        info = targets.get(target)
        if not isinstance(info, dict):
            raise SystemExit(f"resolve-release: missing target {target!r} in API response")
        url = info.get("url", "")
        sha = info.get("sha256", "")
        if not isinstance(url, str) or not url.startswith("https://"):
            raise SystemExit(f"resolve-release: invalid URL for {target}: {url!r}")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise SystemExit(f"resolve-release: invalid sha256 for {target}: {sha!r}")
        lines += [
            "      - type: file",
            "        only-arches:",
            f"          - {arch}",
            f"        url: {url}",
            f"        sha256: {sha}",
        ]
    lines.append(END)
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default="io.github.ysolo.OpenCode.yml")
    parser.add_argument("--version-file", default="VERSION")
    parser.add_argument("--metainfo", default="metainfo.xml")
    parser.add_argument("--api-url", default=API_URL)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    data = fetch_json(args.api_url)
    version = str(data.get("version", "")).strip()
    if not re.fullmatch(r"[0-9A-Za-z._+-]+", version):
        raise SystemExit(f"resolve-release: invalid version: {version!r}")

    manifest_path = pathlib.Path(args.manifest)
    manifest = manifest_path.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(manifest):
        raise SystemExit(f"resolve-release: managed block not found in {manifest_path}")
    new_block = render_sources(data)
    updated_manifest = pattern.sub(lambda _m: new_block, manifest, count=1)

    version_path = pathlib.Path(args.version_file)
    current = version_path.read_text(encoding="utf-8").strip() if version_path.exists() else ""
    unchanged = (
        version == current
        and updated_manifest == manifest
        and not args.force
    )
    set_output("version", version)
    if unchanged:
        set_output("changed", "false")
        print(f"OpenCode {version} is already pinned; nothing to do.")
        return 0

    manifest_path.write_text(updated_manifest, encoding="utf-8")
    version_path.write_text(version + "\n", encoding="utf-8")

    metainfo_path = pathlib.Path(args.metainfo)
    if metainfo_path.exists():
        metainfo = metainfo_path.read_text(encoding="utf-8")
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()
        release = f'    <release version="{version}" date="{today}"/>'
        updated_meta = re.sub(r'\s*<release version="[^"]*" date="[^"]*"/>', "\n" + release, metainfo, count=1)
        if updated_meta != metainfo:
            metainfo_path.write_text(updated_meta, encoding="utf-8")

    set_output("changed", "true")
    print(f"Pinned OpenCode {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
