# Lingee-OCR

[English](README.md) | **中文**

[Hugging Face：Lingee-OCR v1.1](https://huggingface.co/sharonjunjun/Lingee-OCR-v1.1) · [Hugging Face：Lingee-OCR v1.0](https://huggingface.co/sharonjunjun/Lingee-OCR)

**Based on [SoMark OXR-1.0](https://github.com/SoMarkAI/OXR) · [Powered by SoMark OXR](https://github.com/SoMarkAI/OXR)**

Lingee-OCR 是金蝶软件（中国）有限公司多模态算法团队基于 [SoMark OXR-1.0](https://github.com/SoMarkAI/OXR) 改进的文档解析模型，
用于文档解析的研究和基准评测。它不属于金蝶的任何产品，也不提供托管 API。

- [Lingee-OCR v1.1](#lingee-ocr-v11)（2026-12-23，当前提交榜单的版本）：OXR-1.0 识别模型的三个 LoRA 变体，按版面块类型各用一个。
- [Lingee-OCR v1.0](#lingee-ocr-v10)（2026-12-16）：一个 LoRA 变体，所有块都用它。

## OmniDocBench v1.6_full 结果（1,651 页）

| 模型 | 类型 | 参数量 | Overall ↑ | Text<sup>Edit</sup> ↓ | Formula<sup>CDM</sup> ↑ | Table<sup>TEDS</sup> ↑ | Table<sup>TEDS-S</sup> ↑ | Read Order<sup>Edit</sup> ↓ |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Lingee-OCR v1.1** | Specialized VLMs | 1.3B<sup>†</sup> | **97.61** | 0.0244 | 98.2846 | 96.9983 | 98.7112 | 0.1193 |
| Uzhi-OCR Luma 3.1 | Specialized VLMs | 0.85B | 97.52 | 0.0231 | 98.8063 | 96.0696 | 98.1477 | 0.1074 |
| Lingee-OCR v1.0 | Specialized VLMs | 1.3B | 97.49 | 0.0251 | 98.2992 | 96.6924 | 98.5026 | 0.1195 |
| PaddleOCR-VL-1.8 | Specialized VLMs | 0.9B | 97.43 | 0.0259 | 98.2547 | 96.6264 | 98.3333 | 0.1129 |
| Ki-OCR | Specialized VLMs | 1.3B | 97.27 | 0.0241 | 97.5894 | 96.6351 | 98.4606 | 0.1203 |
| Sangfor-OCR | Specialized VLMs | 1.2B | 97.12 | 0.0288 | 98.5932 | 95.6527 | 97.5051 | 0.1174 |
| Youtu-Parsing-Omni | Omni-modal Parser | 5B | 97.11 | 0.026 | 96.84 | 97.13 | 98.55 | 0.11 |
| OXR-1.0 | Specialized VLMs | 1.3B | 97.03 | 0.0244 | 96.93 | 96.61 | 98.44 | 0.1216 |

<sup>†</sup> 1.3B 的 OXR-1.0 识别模型的三个 LoRA 变体，每个识别请求只用其中一个。

*Lingee-OCR v1.1：按下面的步骤推理，用 OmniDocBench 官方评测镜像打分（quick_match，页级指标），1 张 NVIDIA H200。
其余各行取自 2026-12-23 的 [OmniDocBench 榜单](https://github.com/opendatalab/OmniDocBench#end-to-end-evaluation)
（Lingee-OCR v1.0 是 OmniDocBench 团队复测的分数）。*

## Lingee-OCR v1.1

### 改了什么

- OXR-1.0 的流程不变：版面模型、解析接口和提示词都一样，跑在 OXR 官方 all-in-one 镜像里。
- 识别模型用 OXR-1.0 的三个 LoRA 变体（各自合并成一份权重），按版面块类型各用一份：

  | 权重 | 用于 |
  | --- | --- |
  | `text/` | 文字块、阅读顺序和其余所有块类型 |
  | `formula/` | 行间公式 |
  | `table/` | 表格 |

- [`multi_lora/entrypoint.py`](multi_lora/entrypoint.py) 在官方镜像里为每份权重起一个 vLLM，
  [`multi_lora/route_proxy.py`](multi_lora/route_proxy.py) 把每个识别请求转给对应的那份。解析接口、版面模型和镜像的健康检查都是官方的。
- 训练数据不含 OmniDocBench 的任何样本，并和 OmniDocBench 做过查重。

### 在 OmniDocBench 上复现

环境：Linux、Docker、NVIDIA Container Toolkit、支持 BF16 的 NVIDIA 显卡（上面的结果在 1 张 NVIDIA H200 上测得，建议用 H200 复现；三个 vLLM 合计占 75% 显存）、
装了 `requests` 的 Python 3。

```bash
git clone https://github.com/sharonjunjun/Lingee-OCR.git
cd Lingee-OCR
python -m pip install -U huggingface_hub requests
hf download sharonjunjun/Lingee-OCR-v1.1 --local-dir ./models/Lingee-OCR-v1.1
bash scripts/serve_v1.1.sh
DATA=/path/to/OmniDocBench bash eval_omnidocbench.sh
```

[`scripts/serve_v1.1.sh`](scripts/serve_v1.1.sh) 构建和 Lingee-OCR v1.0 相同的 OXR 官方镜像（提交 `b2ee4ac`），把 `text/`
挂到 `/models/oxr-model`（镜像默认的模型路径），`formula/`、`table/` 挂在旁边，`multi_lora/` 挂到 `/multi_lora`，
启动 `multi_lora/entrypoint.py`，服务地址 `http://127.0.0.1:18000`，健康检查通过后返回（三个 vLLM 依次启动，第一次启动要编译
CUDA graph）。可调参数：`MODEL_DIR`、`GPU`（默认 0）、`PORT`（默认 18000）、`GPU_UTIL`（每个 vLLM 的显存份额，默认 0.25）。
`eval_omnidocbench.sh` 和 Lingee-OCR v1.0 相同（见[第 3 步](#3-推理并用官方评测器打分)）。

## Lingee-OCR v1.0

### 相对 OXR-1.0 改了什么

- 只用 LoRA 微调了 OXR-1.0 识别模型的语言模型部分，方向是行间公式识别；适配器已合并进 `model.safetensors`，
  张量名、形状、精度和 OXR-1.0 完全一致。
- 版面模型、vLLM 插件、配置、分词器、推理流程和提示词都没有改。服务用的是 [SoMarkAI/OXR](https://github.com/SoMarkAI/OXR)
  提交 `b2ee4ac` 的官方 all-in-one 镜像。
- 训练数据不含 OmniDocBench 的任何样本；公式训练数据和 OmniDocBench 做过查重。

### 在 OmniDocBench 上复现

环境：Linux、Docker、NVIDIA Container Toolkit、支持 BF16 的 NVIDIA 显卡（我们用 H200；OXR 镜像默认占 70% 显存）、
装了 `requests` 的 Python 3。

#### 1. 下载模型

```bash
git clone https://github.com/sharonjunjun/Lingee-OCR.git
cd Lingee-OCR
python -m pip install -U huggingface_hub requests
hf download sharonjunjun/Lingee-OCR --local-dir ./models/Lingee-OCR
```

#### 2. 启动服务

```bash
bash scripts/serve.sh
```

脚本会拉取 [SoMarkAI/OXR](https://github.com/SoMarkAI/OXR) 的提交 `b2ee4ac`，用官方 `docker/Dockerfile.allinone`
（基础镜像 `vllm/vllm-openai:v0.25.1`）构建镜像，再把 `./models/Lingee-OCR` 挂到容器里的 `/models/oxr-model`
（镜像默认的模型路径）启动，服务地址 `http://127.0.0.1:18000`，健康检查通过后返回。
可调参数：`MODEL_DIR`、`GPU`（默认 0）、`PORT`（默认 18000）。

已经部署了官方 OXR 的话，把 Lingee-OCR 目录挂成它的模型目录即可，其他都不用改。

#### 3. 推理并用官方评测器打分

```bash
DATA=/path/to/OmniDocBench bash eval_omnidocbench.sh
```

`DATA` 是 [OmniDocBench v1.6 数据集](https://huggingface.co/datasets/opendatalab/OmniDocBench) 目录，里面有 `OmniDocBench.json` 和 `images/`。脚本会：

1. 把每张页面图发给 `POST /v1/parse/sync`，`output_formats=markdown`，其余参数用接口默认值，16 路并发，写成 `<图片名>.md`；
2. 用官方评测镜像 `ghcr.io/zeng-weijun/omnidocbench-eval:repro-ubuntu2204` 给 1,651 个 Markdown 打分，配置照 OmniDocBench README；
3. 打印 Overall、Text Edit、Formula CDM、Table TEDS / TEDS-S 和 Reading Order Edit（页级 "ALL" 值）。

预测、评测输出和 `summary.txt` 都在 `./omnidocbench_eval_<时间>/` 下。也可以分步跑：
`scripts/infer_omnidocbench.py`、`scripts/score_omnidocbench.sh`、`scripts/summarize_omnidocbench.py`。

## 许可和署名

Lingee-OCR（v1.0 和 v1.1）是 OXR-1.0 的衍生作品，按 [OXR 开源许可协议](LICENSE)（Apache License 2.0 加附加条款，
Apache 全文见 [LICENSE-APACHE-2.0.txt](LICENSE-APACHE-2.0.txt)）发布，和 OXR-1.0 权重的许可相同；改动见 [NOTICE](NOTICE)。
使用 Lingee-OCR 的任何人都要遵守这份许可。

**[Powered by SoMark OXR](https://github.com/SoMarkAI/OXR)**

## 引用

请引用 OXR-1.0：

```bibtex
@misc{somark2026oxr,
  author = {{SoMark}},
  title = {{OXR-1.0}},
  url = {https://github.com/SoMarkAI/OXR},
  note = {GitHub repository}
}
```
