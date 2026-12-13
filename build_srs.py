#!/usr/bin/env python3
"""Build a sing-box geoip-cn rule set (.srs) straight from gaoyifan/china-operator-ip.

Data source (updated daily):
  https://github.com/gaoyifan/china-operator-ip  branch: ip-lists
    china.txt  -> China mainland IPv4 CIDRs
    china6.txt -> China mainland IPv6 CIDRs

Output:
  geoip_cn.srs  -> sing-box binary rule set, IPv4 + IPv6,
                   drop-in replacement for HomeProxy's geoip_cn.srs

This is the same pipeline one-geoip uses daily, but pointed directly at the
upstream data source so there is no dependency on a third-party middleman.

Usage:
  python build_srs.py            # full build (download + compile)
  python build_srs.py --no-compile   # only fetch + merge, for a local quick check
"""

import json
import os
import shutil
import subprocess
import sys
import tarfile

import requests

IPV4_URL = "https://raw.githubusercontent.com/gaoyifan/china-operator-ip/ip-lists/china.txt"
IPV6_URL = "https://raw.githubusercontent.com/gaoyifan/china-operator-ip/ip-lists/china6.txt"
SING_BOX_VERSION = "1.11.5"  # proven compatible with HomeProxy's sing-box 1.15
SING_BOX_URL = (
    f"https://github.com/SagerNet/sing-box/releases/download/v{SING_BOX_VERSION}/"
    f"sing-box-{SING_BOX_VERSION}-linux-amd64.tar.gz"
)
JSON_FILE = "geoip_cn.json"
SRS_FILE = "geoip_cn.srs"
MIN_CIDRS = 1000  # sanity guard: a bad download must not produce a tiny rule set


def download(url: str, dst: str) -> None:
    print(f"[download] {url}")
    resp = requests.get(url, stream=True, timeout=90)
    resp.raise_for_status()
    with open(dst, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
    if os.path.getsize(dst) == 0:
        raise RuntimeError(f"empty download: {url}")


def collect_cidrs() -> list[str]:
    download(IPV4_URL, "china4.txt")
    download(IPV6_URL, "china6.txt")

    cidrs: list[str] = []
    seen: set[str] = set()
    for name in ("china4.txt", "china6.txt"):
        with open(name, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or line in seen:
                    continue
                seen.add(line)
                cidrs.append(line)

    v4 = sum(":" not in c for c in cidrs)
    v6 = sum(":" in c for c in cidrs)
    print(f"[cidrs] total {len(cidrs)}  (IPv4 {v4}, IPv6 {v6})")
    if len(cidrs) < MIN_CIDRS:
        raise RuntimeError(f"CIDR count {len(cidrs)} < {MIN_CIDRS}; refusing to build")
    return cidrs


def write_ruleset_json(cidrs: list[str]) -> None:
    ruleset = {"version": 3, "rules": [{"ip_cidr": cidrs}]}
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(ruleset, f, ensure_ascii=False, indent=2)
    print(f"[json] {JSON_FILE} written")


def compile_ruleset() -> None:
    download(SING_BOX_URL, "sing-box.tar.gz")
    with tarfile.open("sing-box.tar.gz", "r:gz") as tar:
        tar.extractall("sb")
    binary = f"sb/sing-box-{SING_BOX_VERSION}-linux-amd64/sing-box"
    os.chmod(binary, 0o755)

    # `rule-set compile <in.json>` writes <in>.srs next to the input.
    cmd = [binary, "rule-set", "compile", JSON_FILE]
    print(f"[compile] {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"sing-box compile failed:\n{result.stderr}")

    produced = JSON_FILE[:-5] + ".srs"
    if not os.path.exists(produced):
        raise RuntimeError(f"expected output {produced} not found")
    shutil.move(produced, SRS_FILE)
    with open(SRS_FILE, "rb") as f:
        magic = f.read(3)
    if magic != b"SRS":
        raise RuntimeError(f"bad SRS header: {magic!r}")
    print(f"[srs] {SRS_FILE}: {os.path.getsize(SRS_FILE)} bytes, header=SRS")


def main() -> None:
    cidrs = collect_cidrs()
    write_ruleset_json(cidrs)
    if "--no-compile" in sys.argv:
        print("[check] --no-compile: skipping sing-box compile")
        return
    compile_ruleset()


if __name__ == "__main__":
    main()
