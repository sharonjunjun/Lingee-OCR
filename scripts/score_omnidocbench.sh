#!/usr/bin/env bash
# Score Markdown predictions with the official OmniDocBench evaluator Docker image
# (same command and config as the OmniDocBench README, Option A: Docker).
#
#   bash scripts/score_omnidocbench.sh /path/to/OmniDocBench.json ./predictions ./result
set -euo pipefail

GT=$(realpath "${1:?usage: score_omnidocbench.sh <OmniDocBench.json> <predictions dir> <result dir>}")
PRED=$(realpath "${2:?predictions dir}")
mkdir -p "${3:?result dir}"
RESULT=$(realpath "$3")
EVAL_IMAGE=${EVAL_IMAGE:-ghcr.io/zeng-weijun/omnidocbench-eval:repro-ubuntu2204}
MATCH_WORKERS=${MATCH_WORKERS:-4}

docker run --rm --entrypoint bash \
    ${OMNIDOCBENCH_CDM_WORKERS:+-e OMNIDOCBENCH_CDM_WORKERS=${OMNIDOCBENCH_CDM_WORKERS}} \
    -v "${GT}:/workspace/gt/your_gt.json:ro" \
    -v "${PRED}:/workspace/data_md/predictions:ro" \
    -v "${RESULT}:/workspace/result" \
    "${EVAL_IMAGE}" \
    -c "cat > configs/custom.yaml << \"EOF\"
end2end_eval:
  metrics:
    text_block:
      metric: [Edit_dist]
    display_formula:
      metric: [Edit_dist, CDM]
    table:
      metric: [TEDS, Edit_dist]
    reading_order:
      metric: [Edit_dist]
  dataset:
    dataset_name: end2end_dataset
    ground_truth:
      data_path: ./gt/your_gt.json
    prediction:
      data_path: ./data_md/predictions
    match_method: quick_match
    match_workers: ${MATCH_WORKERS}
    quick_match_truncated_timeout_sec: 300
    timeout_fallback_max_chunk_span: 10
    timeout_fallback_order_penalty: 0.10
EOF
python pdf_validation.py --config configs/custom.yaml"
