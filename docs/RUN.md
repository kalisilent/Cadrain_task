# Windows run guide

Choose the path that fits what you have. Use only fictional samples until your data handling policy is settled.

| Available files | What you can do |
|---|---|
| Repository alone | Read the README, open the recording locally, run live text rules and verify the recorded metrics |
| Repository plus Pillow and NumPy | [Mask the included example using recorded OCR and field coordinates](../README.md#mask-a-screenshot-without-downloading-weights) |
| Windows demo ZIP (includes code and detector) | Run compact CPU inference, native OCR, the field demo, and the manual review window |
| Above plus the full text environment | Run the larger local model and Presidio |

[Download the live Windows demo](https://github.com/kalisilent/Cadrain_task/releases/download/v0.1.0/Recall-Windows-demo.zip) or [jump to installation](#2-install-and-run-the-compact-trial).

## 1. Check the repository alone

Use a local copy with Python 3.13 and open PowerShell at its root.

    py -3.13 review.py

This command has no external package dependencies. Expect 362/450 complete for full, 283/450 for compact, a masked sample note and a final confirmation. Open [the recording](../release/Recall-call.html) from disk to see all examples. GitHub can display HTML as source.

## 2. Install and run the compact trial

The Windows trial uses D: for working storage. Use 64-bit Python 3.13 including the Python launcher and Tk, Windows PowerShell, a working English Windows OCR language and a local writable directory on D:. No GPU is needed.

Download [Recall-Windows-demo.zip](https://github.com/kalisilent/Cadrain_task/releases/download/v0.1.0/Recall-Windows-demo.zip) and extract it to `D:\`. The archive contains a folder named `Recall-Windows`. Use this folder even if you already cloned the repository. The GitHub source archives omit the model. Choose a fresh location to avoid overwriting previous work.

Open PowerShell. For the first run, allow internet access to PyPI for the six packages. The installer verifies the ONNX file, creates a local Python environment, checks downloaded packages against pinned hashes, runs ten tests and processes a fictional mail image.

    Set-Location 'D:\Recall-Windows'
    py -3.13 install_trial.py

Wait for **Compact trial installed**. Check the PNG in `outputs`. From the same folder, open the review window with the following commands. You can repeat them offline.

    $py = '.\.compact\Scripts\python.exe'
    & $py src\run_local.py --compact --demo

Start on Mail and hold the original button. Select Table and drag over the first team room. Undo and redraw a mask, then save the reviewed copy. The worker can take a few seconds to start. Changes affect only the exported PNG.

### Installation help

- **Missing model**. Check for `models\kaggle-nano-v3\nano\best.onnx` in your extracted folder. Use the **Recall-Windows-demo.zip** release asset.
- **Python or Tk missing**. Check `py -3.13 -m tkinter`. A small test window should open. Use standard 64-bit Python 3.13 with the launcher and Tcl/Tk.
- **Download or hash error**. Check PyPI connectivity and use a fresh copy of the release. Keep hash verification enabled.
- **OCR fails**. Check that Windows has English optical character recognition installed. Run setup again after correcting the language configuration.
- **No D: drive or different platform**. Use the [repository check](#1-check-the-repository-alone) and the recorded walkthrough.

### Earlier offline kit

If you already have the original **Recall-Windows-trial.zip**, keep it zipped beside a fresh repository folder. From that folder run `py -3.13 install_trial.py ..\Recall-Windows-trial.zip`. This path checks the original archive and uses its model and six local packages without network access. Use the same launch commands above.

### Other entry points

    & $py src\run_local.py --compact samples\original.png
    & $py src\fields_demo.py --compact
    & $py src\redact.py samples\traces\sample.txt --compact --out outputs\text
    & $py src\redact.py samples\traces\sample.png --compact --ocr samples\traces\ocr.json --ax samples\traces\masked-field.json --frame-id demo-1 --include-text --out outputs\trace

Choose unused directories for text and trace outputs on repeat runs. The field demo writes release/Recall-controls-compact.html. The image CLI creates unique RGB PNG drafts. The trace CLI writes counts and review status by default. Use --include-text only to inspect potentially sensitive drafts locally. Output that looks clean can still leak data.

### Recompute all metrics from saved predictions

    & $py tests\replay.py
    & $py -m unittest discover -s tests -p 'test_*.py'
    & $py tests\review_smoke.py --compact

The raster scorer verifies both sets of 500 predictions, including paired render checks. It needs NumPy and Pillow. No model is loaded by the replay.

## 3. Optional full environment

The compact demo folder already contains the vision weights. The following separate setup requires internet for Python packages and the pinned language model. It uses the development machine's Windows package snapshot. A clean installation of the package snapshot was tested on the same PC. Another machine still needs compatible wheels, Python and the available package index.

    . .\setup.ps1
    py -3.13 -m venv .redact
    .\.redact\Scripts\python.exe -m pip install -r requirements-redact-windows.txt
    .\.redact\Scripts\python.exe src\fetch_ner.py
    $py = '.\.redact\Scripts\python.exe'
    & $py -m unittest discover -s tests -p 'test_*.py'
    & $py tests\review_smoke.py
    & $py src\run_local.py --demo

Leave --compact off in this environment for the full pipeline. The smaller environment runs 31 of the 56 unit tests and skips the 25 in the Presidio-dependent suite.

### Fresh full inference

Use a fresh output folder. This takes several minutes. The dataset and references are already in the repository. A different OCR version or processor may change outputs and timings.

    $data = 'data/screens-3000-500-500'
    $out = 'outputs/new-run'
    & $py src/evaluate.py "$data/test" --out $out
    & $py src/score.py "$data/test" $out --refs "$data/references"
    & $py src/eval_report.py $out

For compact inference use the .compact interpreter and add --compact to the evaluate command. Open report.html inside the new folder. Never replace the checked-in results.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Python launcher missing | Try python --version and use python if it is CPython 3.13 x64 |
| Only source code appears when opening the demo | Open the extracted HTML in a local browser |
| Missing ONNX or GLiNER files | The Git checkout excludes weights. Install the matching trial or use the repository-only check. Full mode additionally needs the language model |
| Unchanged frame withheld or exit 3 | The tool refused to export an unchanged image. Inspect in the reviewer and manually cover private values |
| No OCR output | Check Windows OCR language support and use a single, upright PNG. The supplied trace test can run without native OCR |
| Stale trace or invalid geometry | Verify the frame ID, origin, crop and unrounded rectangle order. Never force a mismatched trace to pass |
| Existing output | Pick a new destination. Source files are preserved |

macOS has an experimental [Vision adapter](../src/mac_ocr.swift). The separate Apple Silicon package has not been executed on a Mac. This Windows procedure does not validate it.
