#!/usr/bin/env bash
# One-click OmniDocBench v1.6_full reproduction for Lingee-OCR:
#   1) parse all 1,651 page images through the running Lingee-OCR service (scripts/serve.sh),
#   2) score the Markdown with the official OmniDocBench evaluator Docker image,
#   3) print the leaderboard metrics.
#
#   DATA=/path/to/OmniDocBench bash eval_omnidocbench.sh
#
# DATA must contain OmniDocBench.json and images/. Optional: URL (default http://127.0.0.1:18000),
# WORKERS (default 16), OUT (default ./omnidocbench_eval_<timestamp>).
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
DATA=${DATA:?set DATA=/path/to/OmniDocBench (containing OmniDocBench.json and images/)}
URL=${URL:-http://127.0.0.1:18000}
WORKERS=${WORKERS:-16}
OUT=${OUT:-./omnidocbench_eval_$(date +%Y%m%d_%H%M%S)}

mkdir -p "${OUT}/predictions" "${OUT}/result"
python3 "${HERE}/scripts/infer_omnidocbench.py" --url "${URL}" --images "${DATA}/images" \
    --out "${OUT}/predictions" --workers "${WORKERS}"

n=$(find "${OUT}/predictions" -maxdepth 1 -name '*.md' | wc -l)
[ "${n}" -eq 1651 ] || { echo "expected 1651 Markdown files, got ${n}"; exit 1; }

bash "${HERE}/scripts/score_omnidocbench.sh" "${DATA}/OmniDocBench.json" "${OUT}/predictions" "${OUT}/result" \
    > "${OUT}/eval.log" 2>&1 || { echo "evaluation failed, see ${OUT}/eval.log"; exit 1; }

python3 "${HERE}/scripts/summarize_omnidocbench.py" "${OUT}/result/predictions_quick_match_metric_result.json" \
    | tee "${OUT}/summary.txt"
echo "predictions: ${OUT}/predictions   evaluator output: ${OUT}/result"
