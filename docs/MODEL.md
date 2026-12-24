# Data and model notes

## What was trained

This prototype treats screenshots as a region detection task. A classifier alone cannot locate the value to cover. Rectangles give a practical way to paint complete words with padding. RF-DETR was chosen for the detector approach and its Nano and Small licensing path. This experiment does not establish superiority over YOLO or other architectures.

The generator builds fictional HTML/CSS work screens using seeded Faker values, light and dark themes, fonts, zoom levels and a range of layouts. Chrome renders the screen and returns bounds of marked text. The packer converts these to COCO boxes. Source code lives in [batch.py](../src/batch.py), [render.mjs](../src/render.mjs) and [pack.py](../src/pack.py). Layouts vary by split. Fonts, browser versions, repeated styles and shared generation logic can affect realism and repeatability.

| Split | Screens | Clean | Private boxes |
|---|---:|---:|---:|
| Training | 3,000 | 300 | 27,208 |
| Validation | 500 | 50 | 4,360 |
| Test | 500 | 50 | 4,175 |

See [the split manifest](../data/screens-3000-500-500/summary.json). Only the 500-screen test split and its 24 available reference renders ship in Git. The private training archive contained the training and validation splits. No customer captures, Screenpipe outputs or public screenshot dataset images were used for training. WebPII was explored separately.

## Training recipe

The initial Nano and Small runs used frozen backbones for four epochs. The selected Nano run updated the backbone at 0.00001 and the other layers at 0.0002 on a Kaggle T4. The training loop uses batch size eight, AdamW, gradient clipping at 0.1 and a single query group. The matcher runs on the CPU. Gradients remain enabled for learning. Validation loss reached its minimum of 3.018 at epoch eight. See [the loss history](../results/training/loss.json) and [training code](../src/fit.py).

The exported ONNX input is one 384 × 384 RGB image in NCHW order. The [model description](../models/kaggle-nano-v3/nano/best.json) records the channel statistics and the twelve labels. The decoder converts normalised centre and size values into original pixel edges. It takes the highest sigmoid score over the twelve label channels. The runtime uses a 0.75 threshold for Nano v3. Default mode can suppress some apparent interface labels. Strict mode preserves these proposals. Neither guarantees complete coverage.

The [export check](../results/training/best.parity.json) compared matched PyTorch and ONNX predictions on twelve validation inputs at a provisional threshold of 0.30, with no detection-count change. This checks conversion fidelity. It does not measure privacy.

The [runtime threshold check](../results/training/nano3-runtime.parity.json) repeated the comparison with the deployed decoder at 0.75. All 54 proposed rectangles had identical integer coordinates across the 12 validation frames. The comparison runs before OCR fusion and UI filtering.

## Reproduce the generation workflow

From Windows PowerShell on D: with Python 3.13, Chrome and Node available, try a six-screen smoke run. Use a dedicated generator environment.

    . .\setup.ps1
    py -3.13 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-sample.txt
    .\.venv\Scripts\python.exe src/batch.py --sizes 2 2 2 --workers 1
    .\.venv\Scripts\python.exe src/pack.py screens-2-2-2

Generated splits go under tmp to preserve the checked-in evidence. For the original scale use sizes 3000 500 500 and pack screens-3000-500-500. Browser versions may change the raster. Do not mix annotations across runs.

Training is optional. The Windows package snapshot is [requirements-train-windows.txt](../requirements-train-windows.txt). The GPU run used a managed Linux environment. The following recipe requires a separate prepared training environment, pretrained weights, the full generated data and appropriate compute. It was not retrained during repository verification.

    python src/fit.py --model nano --batch 8 --epochs 8 --encoder-lr 0.00001 --limit 0 --val-limit 0 --out tmp/retrained
    python src/export_model.py tmp/retrained/nano/best.pt
    python src/parity.py tmp/retrained/nano/best.pt

Use the [Windows run guide](RUN.md) for the pinned evaluation model. Never replace it with a new training run while reporting the original results.
