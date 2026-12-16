#!/usr/bin/env bash
# Build the official OXR all-in-one image (pinned commit) and start it with the Lingee-OCR weights.
#
# Lingee-OCR only changes model.safetensors; the layout model, inference pipeline and prompts are
# the ones shipped with OXR-1.0, so the official OXR deployment is used as is. The model directory
# is mounted at /models/oxr-model, the image's default MODEL_PATH.
#
#   MODEL_DIR=./models/Lingee-OCR GPU=0 PORT=18000 bash scripts/serve.sh
set -euo pipefail

MODEL_DIR=$(realpath "${MODEL_DIR:-./models/Lingee-OCR}")
GPU=${GPU:-0}
PORT=${PORT:-18000}
IMAGE=${IMAGE:-lingee-ocr:1.0}
NAME=${NAME:-lingee-ocr}
OXR_REPO=${OXR_REPO:-https://github.com/SoMarkAI/OXR.git}
OXR_COMMIT=${OXR_COMMIT:-b2ee4ac12ed220bf7fefa74951babf0d3b05e766}
OXR_SRC=${OXR_SRC:-./third_party/OXR}

[ -f "${MODEL_DIR}/model.safetensors" ] || { echo "model.safetensors not found in ${MODEL_DIR}"; exit 1; }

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
    -v "${MODEL_DIR}:/models/oxr-model:ro" \
    "${IMAGE}" >/dev/null

echo "waiting for ${NAME} to become healthy (first start compiles CUDA graphs, up to ~15 min)..."
for _ in $(seq 1 120); do
    status=$(docker inspect --format '{{.State.Health.Status}}' "${NAME}" 2>/dev/null || echo missing)
    case "${status}" in
        healthy) echo "ready: http://127.0.0.1:${PORT}"; exit 0 ;;
        unhealthy|missing) echo "container is ${status}"; docker logs --tail 50 "${NAME}"; exit 1 ;;
    esac
    sleep 15
done
echo "timed out waiting for ${NAME}"; docker logs --tail 50 "${NAME}"; exit 1
