# Provenance and distribution boundaries

This repository is an independent engineering prototype. No licence for the author's original code or transfer of ownership is implied. Agree on project terms before distribution. This inventory is a technical starting point for review.

| Component | Role | Upstream terms or evidence |
|---|---|---|
| [Screenpipe checkpoint](https://huggingface.co/screenpipe/pii-image-redactor) | Reference for the problem only. No code, weights, predictions or teacher labels used. | CC BY-NC 4.0 on the linked card |
| [Roboflow RF-DETR Nano and Small detection models](https://roboflow.com/model-licenses/rf-detr) | Pretrained starting points | Apache 2.0 for these detection sizes |
| [GLiNER Small v2.5](https://huggingface.co/gliner-community/gliner_small-v2.5) | Full text profile | Apache 2.0 |
| [Presidio](https://github.com/microsoft/presidio/blob/main/LICENSE) | Structured recognisers | MIT |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) | Local model execution | MIT. Native component notices also apply. |

The Windows release checkpoint is a modified RF-DETR Nano detector. Changes include fine-tuning on 3,000 independently generated images, the twelve-class head and ONNX export. The [Windows demo ZIP](https://github.com/kalisilent/Cadrain_task/releases/download/v0.1.0/Recall-Windows-demo.zip) includes the model, [modification notice](../models/kaggle-nano-v3/nano/NOTICE.txt) and [upstream licence](../models/kaggle-nano-v3/nano/RF-DETR-LICENSE.txt). The model binary is excluded from Git. Setup downloads the six pinned Windows packages directly from PyPI and verifies their hashes. The original offline kit included the wheels and their notices. Review [the Apache terms](https://www.apache.org/licenses/LICENSE-2.0), upstream notices and attribution when preparing any distribution.

The compact environment also uses NumPy, Pillow, flatbuffers, packaging and protobuf. The [full environment metadata snapshot](../results/runtime-metadata.json) includes additional terms such as BSD for PyTorch and MPL-2.0 for certifi. Review the exact package builds, transitive and native components, operating-system OCR, Tcl/Tk, dependencies used in training, and the intended distribution model. This is not legal clearance.

## Trial identity

- Original offline trial archive SHA-256, 137,088,555 bytes
  `841c780f384b1d297a706be599cc2fbbc2a1139dfb8f0bb21d5850d85f70795a`
- Nano ONNX SHA-256, 107,663,555 bytes
  `67acfe63c6047a3320232299d376dca1023240f3bc45fa893d7d90cabd2e0c0d`

[The language model fetcher](../src/fetch_ner.py) records model and backbone revisions and a weight digest. Setup requires network access. Local inference uses installed assets. An integrity check cannot establish who supplied the original file.
