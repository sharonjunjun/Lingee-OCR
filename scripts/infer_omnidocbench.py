"""Run Lingee-OCR on OmniDocBench page images through the OXR parsing API.

Each page image is sent to POST /v1/parse/sync with output_formats=markdown (all other
parameters use the API defaults). The returned Markdown is written to <out>/<image stem>.md.
Pages that already have a Markdown file are skipped, so the script can be re-run after an
interruption.

    python scripts/infer_omnidocbench.py --url http://127.0.0.1:18000 \
        --images /path/to/OmniDocBench/images --out ./predictions --workers 16
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

IMAGE_EXTS = (".png", ".jpg", ".jpeg")


def parse_one(url, path, out_dir, timeout):
    stem = os.path.splitext(os.path.basename(path))[0]
    dst = os.path.join(out_dir, stem + ".md")
    if os.path.exists(dst):
        return "skip", stem
    last_error = None
    for _ in range(3):
        try:
            with open(path, "rb") as f:
                resp = requests.post(
                    f"{url}/v1/parse/sync",
                    files={"file": (os.path.basename(path), f)},
                    data={"api_key": "dummy", "output_formats": "markdown"},
                    timeout=timeout,
                )
            body = resp.json()
            outputs = ((body.get("data") or {}).get("result") or {}).get("outputs") or {}
            markdown = outputs.get("markdown")
            if markdown is None:
                last_error = json.dumps(body, ensure_ascii=False)[:300]
                time.sleep(3)
                continue
            with open(dst, "w", encoding="utf-8") as f:
                f.write(markdown)
            return "ok", stem
        except Exception as e:  # noqa: BLE001 - retry on any network / decode error
            last_error = repr(e)[:300]
            time.sleep(3)
    return "fail", f"{stem}: {last_error}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:18000", help="OXR parsing API base URL")
    ap.add_argument("--images", required=True, help="OmniDocBench images/ directory")
    ap.add_argument("--out", required=True, help="output directory for <image stem>.md")
    ap.add_argument("--workers", type=int, default=16, help="concurrent requests (we used 16)")
    ap.add_argument("--timeout", type=float, default=900, help="per-request timeout in seconds")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    paths = sorted(
        os.path.join(args.images, n) for n in os.listdir(args.images) if n.lower().endswith(IMAGE_EXTS)
    )
    print(f"{len(paths)} images -> {args.out}", flush=True)
    t0 = time.time()
    counts = {"ok": 0, "skip": 0, "fail": 0}
    with ThreadPoolExecutor(args.workers) as ex:
        futures = [ex.submit(parse_one, args.url, p, args.out, args.timeout) for p in paths]
        for k, fut in enumerate(as_completed(futures), 1):
            status, msg = fut.result()
            counts[status] += 1
            if status == "fail":
                print("FAILED", msg, flush=True)
            if k % 100 == 0 or k == len(paths):
                print(f"  {k}/{len(paths)} {counts} {(time.time() - t0) / k:.2f}s/page", flush=True)
    print("done", counts, flush=True)
    sys.exit(1 if counts["fail"] else 0)


if __name__ == "__main__":
    main()
