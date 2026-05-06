"""
gpt-image-2 image generator via APIYI proxy.

Usage:
    python generate.py --prompt "..." [--size 1024x1024] [--quality medium] [--out path.png] [--n 1]

Reads APIYI_API_KEY from env. If absent, falls back to Windows User-level env via registry.
"""
import argparse
import base64
import json
import os
import sys
from pathlib import Path

import requests


def load_key() -> str:
    key = os.environ.get("APIYI_API_KEY")
    if key:
        return key
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                val, _ = winreg.QueryValueEx(k, "APIYI_API_KEY")
                if val:
                    return val
        except OSError:
            pass
    print("ERROR: APIYI_API_KEY not set in env or User-level registry", file=sys.stderr)
    sys.exit(1)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--prompt", "-p", required=True)
    p.add_argument("--size", "-s", default="1024x1024", help="WxH, e.g. 1024x1024, 1536x1024, 1024x1536")
    p.add_argument("--quality", "-q", default="medium", choices=["low", "medium", "high", "auto"])
    p.add_argument("--out", "-o", default="output.png")
    p.add_argument("--n", type=int, default=1, help="number of images")
    p.add_argument("--base-url", default=os.environ.get("APIYI_BASE_URL", "https://api.apiyi.com/v1"))
    args = p.parse_args()

    key = load_key()
    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"-> {args.base_url}/images/generations  size={args.size} quality={args.quality} n={args.n}")
    resp = requests.post(
        f"{args.base_url}/images/generations",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": "gpt-image-2", "prompt": args.prompt,
              "size": args.size, "quality": args.quality, "n": args.n},
        timeout=300,
    )
    if resp.status_code != 200:
        print(f"HTTP {resp.status_code}: {resp.text[:1500]}", file=sys.stderr)
        return 2

    data = resp.json()
    saved = []
    for i, item in enumerate(data.get("data", [])):
        if args.n == 1:
            target = out_path
        else:
            target = out_path.with_stem(f"{out_path.stem}_{i+1}")
        if item.get("b64_json"):
            target.write_bytes(base64.b64decode(item["b64_json"]))
        elif item.get("url"):
            target.write_bytes(requests.get(item["url"], timeout=60).content)
        else:
            print(f"Unexpected item: {json.dumps(item)[:500]}", file=sys.stderr)
            return 3
        saved.append(str(target))

    for s in saved:
        print(f"saved -> {s}")
    if data.get("usage"):
        print(f"usage: {data['usage']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
