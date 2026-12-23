#!/usr/bin/env bash
# Build the official OXR all-in-one image (pinned commit) and start Lingee-OCR v1.1 in it.
#
# Lingee-OCR v1.1 = the OXR-1.0 pipeline with three LoRA variants of the OXR-1.0 recognition model (text / formula /
# table weights). The image, the layout model, the parsing API and the prompts are the official ones;
# multi_lora/entrypoint.py replaces the image entrypoint, starts one vLLM server per weight file and a small router
# (multi_lora/route_proxy.py) on the official vLLM port that sends each recognition request to the matching weights.
# The health check of the image is used unchanged.
#
#   MODEL_DIR=./models/Lingee-OCR-v1.1 GPU=0 PORT=18000 bash scripts/serve_v1.1.sh
set -euo pipefail

HERE=$(cd "$(dirname "$0")/.." && pwd)
MODEL_DIR=$(realpath "${MODEL_DIR:-./models/Lingee-OCR-v1.1}")
GPU=${GPU:-0}
PORT=${PORT:-18000}
IMAGE=${IMAGE:-lingee-ocr:1.0}          # same image as Lingee-OCR v1.0 (official OXR all-in-one at b2ee4ac)
NAME=${NAME:-lingee-ocr-v1.1}
GPU_UTIL=${GPU_UTIL:-0.25}              # GPU memory share of each of the three vLLM servers
OXR_REPO=${OXR_REPO:-https://github.com/SoMarkAI/OXR.git}
OXR_COMMIT=${OXR_COMMIT:-b2ee4ac12ed220bf7fefa74951babf0d3b05e766}
OXR_SRC=${OXR_SRC:-./third_party/OXR}

for d in text formula table; do
    [ -f "${MODEL_DIR}/${d}/model.safetensors" ] || { echo "model.safetensors not found in ${MODEL_DIR}/${d}"; exit 1; }
done

if ! docker image inspect "${IMAGE}" >/dev/null 2>&1; then
    if [ ! -d "${OXR_SRC}/.git" ]; then
        git clone "${OXR_REPO}" "${OXR_SRC}"
    fi
    git -C "${OXR_SRC}" fetch --quiet origin
    git -C "${OXR_SRC}" checkout --quiet "${OXR_COMMIT}"
    docker build -f "${OXR_SRC}/docker/Dockerfile.allinone" -t "${IMAGE}" "${OXR_SRC}"
fi

docker rm -f "${NAME}" >/dev/null 2>&1 || true
docker run -d --name "${NAME}" --gpus "\"device=${GPU}\"" --ipc=host \
    -p "127.0.0.1:${PORT}:8000" \
    -v "${MODEL_DIR}/text:/models/oxr-model:ro" \
    -v "${MODEL_DIR}/formula:/models/formula:ro" \
    -v "${MODEL_DIR}/table:/models/table:ro" \
    -v "${HERE}/multi_lora:/multi_lora:ro" \
    -e LG2_FORMULA_MODEL=/models/formula -e LG2_TABLE_MODEL=/models/table -e LG2_GPU_UTIL="${GPU_UTIL}" \
    -e ALLINONE_STARTUP_TIMEOUT=3600 \
    --health-start-period 60m \
    --entrypoint /opt/oxr-venv/bin/python \
    "${IMAGE}" /multi_lora/entrypoint.py >/dev/null

echo "waiting for ${NAME} to become healthy (three vLLM servers start one after another; first start compiles CUDA graphs, up to ~45 min)..."
for _ in $(seq 1 240); do
    status=$(docker inspect --format '{{.State.Health.Status}}' "${NAME}" 2>/dev/null || echo missing)
    case "${status}" in
        healthy) echo "ready: http://127.0.0.1:${PORT}"; exit 0 ;;
        unhealthy|missing) echo "container is ${status}"; docker logs --tail 50 "${NAME}"; exit 1 ;;
    esac
    if [ "$(docker inspect --format '{{.State.Running}}' "${NAME}" 2>/dev/null)" != "true" ]; then
        echo "container exited"; docker logs --tail 50 "${NAME}"; exit 1
    fi
    sleep 15
done
echo "timed out waiting for ${NAME}"; docker logs --tail 50 "${NAME}"; exit 1
