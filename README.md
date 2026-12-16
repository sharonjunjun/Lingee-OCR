# Lingee-OCR

**English** | [中文](README_zh.md)

[Hugging Face](https://huggingface.co/sharonjunjun/Lingee-OCR)

**Based on [SoMark OXR-1.0](https://github.com/SoMarkAI/OXR) · [Powered by SoMark OXR](https://github.com/SoMarkAI/OXR)**

Lingee-OCR is a document parsing model derived from [SoMark OXR-1.0](https://github.com/SoMarkAI/OXR), released by the
Multimodal Algorithm Team of Kingdee Software (China) Co., Ltd. for document-parsing research and benchmarking.
It is not part of any Kingdee product, and no hosted API is provided.

## What changed from OXR-1.0

- Only the language-model part of the OXR-1.0 recognition model was fine-tuned, with LoRA, for display-formula recognition.
  The adapter is merged into `model.safetensors`; tensor names, shapes and dtypes are identical to OXR-1.0.
- The layout model, the vLLM plugin, the configuration, the tokenizer, the inference pipeline and the prompts are unchanged.
  This repository contains only deployment and evaluation scripts; the service is the official OXR all-in-one image built
  from [SoMarkAI/OXR](https://github.com/SoMarkAI/OXR) at commit `b2ee4ac`.
- The training data contains no OmniDocBench samples; the formula training data was de-duplicated against OmniDocBench.

## Results on OmniDocBench v1.6_full (1,651 pages)

| Model | Methods | Size | Overall ↑ | Text<sup>Edit</sup> ↓ | Formula<sup>CDM</sup> ↑ | Table<sup>TEDS</sup> ↑ | Table<sup>TEDS-S</sup> ↑ | Read Order<sup>Edit</sup> ↓ |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Lingee-OCR** | Specialized VLMs | 1.3B | **97.49** | 0.0253 | 98.3086 | 96.6999 | 98.4932 | 0.1189 |
| PaddleOCR-VL-1.8 | Specialized VLMs | 0.9B | 97.43 | 0.0259 | 98.2547 | 96.6264 | 98.3333 | 0.1129 |
| Ki-OCR | Specialized VLMs | 1.3B | 97.27 | 0.0241 | 97.5894 | 96.6351 | 98.4606 | 0.1203 |
| Sangfor-OCR | Specialized VLMs | 1.2B | 97.12 | 0.0288 | 98.5932 | 95.6527 | 97.5051 | 0.1174 |
| Youtu-Parsing-Omni | Omni-modal Parser | 5B | 97.11 | 0.026 | 96.84 | 97.13 | 98.55 | 0.11 |
| OXR-1.0 | Specialized VLMs | 1.3B | 97.03 | 0.0244 | 96.93 | 96.61 | 98.44 | 0.1216 |

*Lingee-OCR: our run of the official OmniDocBench evaluator Docker image (quick_match, page-level metrics) on predictions
from the steps below, 1× NVIDIA H200. Other rows: the
[OmniDocBench leaderboard](https://github.com/opendatalab/OmniDocBench#end-to-end-evaluation) as of 2026-12-16.*

## Reproduce on OmniDocBench

Requirements: Linux, Docker, NVIDIA Container Toolkit, an NVIDIA GPU with BF16 support (tested on H200; the OXR image
reserves 70% of GPU memory by default), Python 3 with `requests`.

### 1. Download the model

```bash
git clone https://github.com/sharonjunjun/Lingee-OCR.git
cd Lingee-OCR
python -m pip install -U huggingface_hub requests
hf download sharonjunjun/Lingee-OCR --local-dir ./models/Lingee-OCR
```

### 2. Start the service

```bash
bash scripts/serve.sh
```

The script clones [SoMarkAI/OXR](https://github.com/SoMarkAI/OXR) at commit `b2ee4ac`, builds its official
`docker/Dockerfile.allinone` (base image `vllm/vllm-openai:v0.25.1`), and starts the container with `./models/Lingee-OCR`
mounted at `/models/oxr-model` (the image's default model path) on `http://127.0.0.1:18000`. It returns when the container
health check passes. Options: `MODEL_DIR`, `GPU` (default 0), `PORT` (default 18000).

If you already run the official OXR deployment, you can instead mount the Lingee-OCR directory as its model directory;
nothing else needs to change.

### 3. Run inference and the official evaluator

```bash
DATA=/path/to/OmniDocBench bash eval_omnidocbench.sh
```

`DATA` is the [OmniDocBench v1.6 dataset](https://huggingface.co/datasets/opendatalab/OmniDocBench) directory containing
`OmniDocBench.json` and `images/`. The script

1. sends each page image to `POST /v1/parse/sync` with `output_formats=markdown` (all other parameters are the API defaults,
   16 concurrent requests) and writes `<image name>.md`;
2. scores the 1,651 Markdown files with the official evaluator image `ghcr.io/zeng-weijun/omnidocbench-eval:repro-ubuntu2204`,
   using the configuration from the OmniDocBench README;
3. prints Overall, Text Edit, Formula CDM, Table TEDS / TEDS-S and Reading Order Edit (page-level "ALL" values).

Predictions, evaluator output and `summary.txt` are saved in `./omnidocbench_eval_<timestamp>/`.
The steps can also be run one by one: `scripts/infer_omnidocbench.py`, `scripts/score_omnidocbench.sh`,
`scripts/summarize_omnidocbench.py`.

## License and attribution

Lingee-OCR is a Derivative Work of OXR-1.0 and is distributed under the [OXR Open Source License](LICENSE)
(Apache License 2.0 with additional terms, full Apache text in [LICENSE-APACHE-2.0.txt](LICENSE-APACHE-2.0.txt)),
the same license as the OXR-1.0 weights. Changes are listed in [NOTICE](NOTICE). Anyone using Lingee-OCR is bound by that license.

**[Powered by SoMark OXR](https://github.com/SoMarkAI/OXR)**

## Citation

Please cite OXR-1.0:

```bibtex
@misc{somark2026oxr,
  author = {{SoMark}},
  title = {{OXR-1.0}},
  url = {https://github.com/SoMarkAI/OXR},
  note = {GitHub repository}
}
```
