# Lingee-OCR

**English** | [中文](README_zh.md)

[Hugging Face: Lingee-OCR v1.1](https://huggingface.co/sharonjunjun/Lingee-OCR-v1.1) · [Hugging Face: Lingee-OCR v1.0](https://huggingface.co/sharonjunjun/Lingee-OCR)

**Based on [SoMark OXR-1.0](https://github.com/SoMarkAI/OXR) · [Powered by SoMark OXR](https://github.com/SoMarkAI/OXR)**

Lingee-OCR is a document parsing model derived from [SoMark OXR-1.0](https://github.com/SoMarkAI/OXR), released by the
Multimodal Algorithm Team of Kingdee Software (China) Co., Ltd. for document-parsing research and benchmarking.
It is not part of any Kingdee product, and no hosted API is provided.

- [Lingee-OCR v1.1](#lingee-ocr-v11) (2026-12-23, current leaderboard version): three LoRA variants of the OXR-1.0 recognition model, one per layout block type.
- [Lingee-OCR v1.0](#lingee-ocr-v10) (2026-12-16): one LoRA variant for all block types.

## Results on OmniDocBench v1.6_full (1,651 pages)

| Model | Methods | Size | Overall ↑ | Text<sup>Edit</sup> ↓ | Formula<sup>CDM</sup> ↑ | Table<sup>TEDS</sup> ↑ | Table<sup>TEDS-S</sup> ↑ | Read Order<sup>Edit</sup> ↓ |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Lingee-OCR v1.1** | Specialized VLMs | 1.3B<sup>†</sup> | **97.61** | 0.0244 | 98.2846 | 96.9983 | 98.7112 | 0.1193 |
| Uzhi-OCR Luma 3.1 | Specialized VLMs | 0.85B | 97.52 | 0.0231 | 98.8063 | 96.0696 | 98.1477 | 0.1074 |
| Lingee-OCR v1.0 | Specialized VLMs | 1.3B | 97.49 | 0.0251 | 98.2992 | 96.6924 | 98.5026 | 0.1195 |
| PaddleOCR-VL-1.8 | Specialized VLMs | 0.9B | 97.43 | 0.0259 | 98.2547 | 96.6264 | 98.3333 | 0.1129 |
| Ki-OCR | Specialized VLMs | 1.3B | 97.27 | 0.0241 | 97.5894 | 96.6351 | 98.4606 | 0.1203 |
| Sangfor-OCR | Specialized VLMs | 1.2B | 97.12 | 0.0288 | 98.5932 | 95.6527 | 97.5051 | 0.1174 |
| Youtu-Parsing-Omni | Omni-modal Parser | 5B | 97.11 | 0.026 | 96.84 | 97.13 | 98.55 | 0.11 |
| OXR-1.0 | Specialized VLMs | 1.3B | 97.03 | 0.0244 | 96.93 | 96.61 | 98.44 | 0.1216 |

<sup>†</sup> Three LoRA variants of the 1.3B OXR-1.0 recognition model; every recognition request runs one of them.

*Lingee-OCR v1.1: our run of the official OmniDocBench evaluator Docker image (quick_match, page-level metrics) on predictions
from the steps below, 1× NVIDIA H200. Other rows: the
[OmniDocBench leaderboard](https://github.com/opendatalab/OmniDocBench#end-to-end-evaluation) as of 2026-12-23
(Lingee-OCR v1.0 as re-run by the OmniDocBench team).*

## Lingee-OCR v1.1

### What changed

- The OXR-1.0 pipeline is unchanged: the same layout model, parsing API and prompts, run in the official OXR all-in-one image.
- The recognition model uses three LoRA variants of OXR-1.0 (each merged into its own weight file), one per layout block type:

  | Weights | Used for |
  | --- | --- |
  | `text/` | text blocks, reading order and all other block types |
  | `formula/` | display formulas |
  | `table/` | tables |

- [`multi_lora/entrypoint.py`](multi_lora/entrypoint.py) starts one vLLM server per weight file inside the official
  image, and [`multi_lora/route_proxy.py`](multi_lora/route_proxy.py) sends each recognition request to the matching one.
  The parsing API, the layout model and the image health check are the official ones.
- The training data contains no OmniDocBench samples and was de-duplicated against OmniDocBench.

### Reproduce on OmniDocBench

Requirements: Linux, Docker, NVIDIA Container Toolkit, an NVIDIA GPU with BF16 support (results above measured on one
NVIDIA H200; we recommend the same GPU for reproduction; the three vLLM servers reserve 75% of GPU memory in total),
Python 3 with `requests`.

```bash
git clone https://github.com/sharonjunjun/Lingee-OCR.git
cd Lingee-OCR
python -m pip install -U huggingface_hub requests
hf download sharonjunjun/Lingee-OCR-v1.1 --local-dir ./models/Lingee-OCR-v1.1
bash scripts/serve_v1.1.sh
DATA=/path/to/OmniDocBench bash eval_omnidocbench.sh
```

[`scripts/serve_v1.1.sh`](scripts/serve_v1.1.sh) builds the same official OXR image as Lingee-OCR v1.0 (commit `b2ee4ac`), mounts
`text/` at `/models/oxr-model` (the image's default model path), `formula/` and `table/` next to it and `multi_lora/` at
`/multi_lora`, and starts `multi_lora/entrypoint.py` on `http://127.0.0.1:18000`. It returns when the container health check
passes (the three vLLM servers start one after another; the first start compiles CUDA graphs). Options: `MODEL_DIR`,
`GPU` (default 0), `PORT` (default 18000), `GPU_UTIL` (default 0.25 per vLLM server).
`eval_omnidocbench.sh` is the same as for Lingee-OCR v1.0 (see [step 3](#3-run-inference-and-the-official-evaluator)).

## Lingee-OCR v1.0

### What changed from OXR-1.0

- Only the language-model part of the OXR-1.0 recognition model was fine-tuned, with LoRA, for display-formula recognition.
  The adapter is merged into `model.safetensors`; tensor names, shapes and dtypes are identical to OXR-1.0.
- The layout model, the vLLM plugin, the configuration, the tokenizer, the inference pipeline and the prompts are unchanged.
  The service is the official OXR all-in-one image built from [SoMarkAI/OXR](https://github.com/SoMarkAI/OXR) at commit `b2ee4ac`.
- The training data contains no OmniDocBench samples; the formula training data was de-duplicated against OmniDocBench.

### Reproduce on OmniDocBench

Requirements: Linux, Docker, NVIDIA Container Toolkit, an NVIDIA GPU with BF16 support (tested on H200; the OXR image
reserves 70% of GPU memory by default), Python 3 with `requests`.

#### 1. Download the model

```bash
git clone https://github.com/sharonjunjun/Lingee-OCR.git
cd Lingee-OCR
python -m pip install -U huggingface_hub requests
hf download sharonjunjun/Lingee-OCR --local-dir ./models/Lingee-OCR
```

#### 2. Start the service

```bash
bash scripts/serve.sh
```

The script clones [SoMarkAI/OXR](https://github.com/SoMarkAI/OXR) at commit `b2ee4ac`, builds its official
`docker/Dockerfile.allinone` (base image `vllm/vllm-openai:v0.25.1`), and starts the container with `./models/Lingee-OCR`
mounted at `/models/oxr-model` (the image's default model path) on `http://127.0.0.1:18000`. It returns when the container
health check passes. Options: `MODEL_DIR`, `GPU` (default 0), `PORT` (default 18000).

If you already run the official OXR deployment, you can instead mount the Lingee-OCR directory as its model directory;
nothing else needs to change.

#### 3. Run inference and the official evaluator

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

Lingee-OCR (v1.0 and v1.1) is a Derivative Work of OXR-1.0 and is distributed under the [OXR Open Source License](LICENSE)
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
