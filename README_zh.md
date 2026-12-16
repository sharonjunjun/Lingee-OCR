# Lingee-OCR

[English](README.md) | **中文**

[Hugging Face](https://huggingface.co/sharonjunjun/Lingee-OCR)

**Based on [SoMark OXR-1.0](https://github.com/SoMarkAI/OXR) · [Powered by SoMark OXR](https://github.com/SoMarkAI/OXR)**

Lingee-OCR 是金蝶软件（中国）有限公司多模态算法团队基于 [SoMark OXR-1.0](https://github.com/SoMarkAI/OXR) 改进的文档解析模型，
用于文档解析的研究和基准评测。它不属于金蝶的任何产品，也不提供托管 API。

## 相对 OXR-1.0 改了什么

- 只用 LoRA 微调了 OXR-1.0 识别模型的语言模型部分，方向是行间公式识别；适配器已合并进 `model.safetensors`，
  张量名、形状、精度和 OXR-1.0 完全一致。
- 版面模型、vLLM 插件、配置、分词器、推理流程和提示词都没有改。本仓库只有部署和评测脚本，
  服务用的是 [SoMarkAI/OXR](https://github.com/SoMarkAI/OXR) 提交 `b2ee4ac` 的官方 all-in-one 镜像。
- 训练数据不含 OmniDocBench 的任何样本；公式训练数据和 OmniDocBench 做过查重。

## OmniDocBench v1.6_full 结果（1,651 页）

| 模型 | 类型 | 参数量 | Overall ↑ | Text<sup>Edit</sup> ↓ | Formula<sup>CDM</sup> ↑ | Table<sup>TEDS</sup> ↑ | Table<sup>TEDS-S</sup> ↑ | Read Order<sup>Edit</sup> ↓ |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Lingee-OCR** | Specialized VLMs | 1.3B | **97.49** | 0.0253 | 98.3086 | 96.6999 | 98.4932 | 0.1189 |
| PaddleOCR-VL-1.8 | Specialized VLMs | 0.9B | 97.43 | 0.0259 | 98.2547 | 96.6264 | 98.3333 | 0.1129 |
| Ki-OCR | Specialized VLMs | 1.3B | 97.27 | 0.0241 | 97.5894 | 96.6351 | 98.4606 | 0.1203 |
| Sangfor-OCR | Specialized VLMs | 1.2B | 97.12 | 0.0288 | 98.5932 | 95.6527 | 97.5051 | 0.1174 |
| Youtu-Parsing-Omni | Omni-modal Parser | 5B | 97.11 | 0.026 | 96.84 | 97.13 | 98.55 | 0.11 |
| OXR-1.0 | Specialized VLMs | 1.3B | 97.03 | 0.0244 | 96.93 | 96.61 | 98.44 | 0.1216 |

*Lingee-OCR：按下面的步骤推理，用 OmniDocBench 官方评测镜像打分（quick_match，页级指标），1 张 NVIDIA H200。
其余各行取自 2026-12-16 的 [OmniDocBench 榜单](https://github.com/opendatalab/OmniDocBench#end-to-end-evaluation)。*

## 在 OmniDocBench 上复现

环境：Linux、Docker、NVIDIA Container Toolkit、支持 BF16 的 NVIDIA 显卡（我们用 H200；OXR 镜像默认占 70% 显存）、
装了 `requests` 的 Python 3。

### 1. 下载模型

```bash
git clone https://github.com/sharonjunjun/Lingee-OCR.git
cd Lingee-OCR
python -m pip install -U huggingface_hub requests
hf download sharonjunjun/Lingee-OCR --local-dir ./models/Lingee-OCR
```

### 2. 启动服务

```bash
bash scripts/serve.sh
```

脚本会拉取 [SoMarkAI/OXR](https://github.com/SoMarkAI/OXR) 的提交 `b2ee4ac`，用官方 `docker/Dockerfile.allinone`
（基础镜像 `vllm/vllm-openai:v0.25.1`）构建镜像，再把 `./models/Lingee-OCR` 挂到容器里的 `/models/oxr-model`
（镜像默认的模型路径）启动，服务地址 `http://127.0.0.1:18000`，健康检查通过后返回。
可调参数：`MODEL_DIR`、`GPU`（默认 0）、`PORT`（默认 18000）。

已经部署了官方 OXR 的话，把 Lingee-OCR 目录挂成它的模型目录即可，其他都不用改。

### 3. 推理并用官方评测器打分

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

Lingee-OCR 是 OXR-1.0 的衍生作品，按 [OXR 开源许可协议](LICENSE)（Apache License 2.0 加附加条款，Apache 全文见
[LICENSE-APACHE-2.0.txt](LICENSE-APACHE-2.0.txt)）发布，和 OXR-1.0 权重的许可相同；改动见 [NOTICE](NOTICE)。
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
