# Local PII redaction for Cadrian Recall

Recall can see the same private detail three ways. A screenshot shows the pixels, optical character recognition (OCR) reads the words, and an accessibility trace identifies the control. This independent prototype uses all three to hide sensitive information on the device before a person reviews the result.

**Windows CPU prototype · Supervised use only.** No uploader is included. A masked screen can still leak private information. The real Recall application has not been integrated.

[Read the four-page evaluation (PDF)](docs/Evaluation.pdf) · [Run the demo](docs/RUN.md) · [Check the results](docs/RESULTS.md)

## Outlook before and after

The same name appears in the inbox, the open message and the signature. The **full model** covered all three locations and the visible part of the account address. Select either image to inspect it at full size.

| [Before &middot; Original screenshot](docs/images/outlook-before.png) | [After &middot; Automatic draft](docs/images/outlook-full.png) |
|:---:|:---:|
| [![Outlook inbox and open message before redaction](docs/images/outlook-before.png)](docs/images/outlook-before.png) | [![Full model output with black masks over the account, names and signature](docs/images/outlook-full.png)](docs/images/outlook-full.png) |

**What still needs review?** The green avatar still shows the sender's initials. The model also hid part of the toolbar and the greeting unnecessarily.

This was one screenshot processed locally on Windows, outside the 500-screen benchmark. The [full profile](docs/RUN.md#3-optional-full-environment) applied 45 masks in 2.31 seconds after setup. The output has no manual corrections. The compact demo missed the name in the inbox and the signature on this example.

## Run the live Windows demo

**[Download the Windows demo ZIP with the trained model](https://github.com/kalisilent/Cadrain_task/releases/download/v0.1.0/Recall-Windows-demo.zip)** · [Setup and troubleshooting](docs/RUN.md)

Use Windows x64 with 64-bit Python 3.13 (including the Python launcher and Tk), English Windows OCR and a writable D: drive. Setup needs internet once for six Python packages. The compact demo then runs locally on CPU.

1. Extract **Recall-Windows-demo.zip** to `D:\` so you have `D:\Recall-Windows\install_trial.py`. GitHub's source ZIP omits the trained model.
2. Open PowerShell and run these commands. If setup fails, stop and check the [run guide](docs/RUN.md).

```powershell
Set-Location 'D:\Recall-Windows'
py -3.13 install_trial.py
.\.compact\Scripts\python.exe src\run_local.py --compact --demo
```

Setup checks the model, runs tests and saves a redacted sample in `outputs`. On later visits skip the installation line. In the window, open **Mail** and hold the original button to compare. Try **Table**, drag over the missed team room, then undo and redraw the mask before saving.

Only have the source code? [Check the project in two minutes](#check-the-project-in-two-minutes) or [mask a screenshot without the model](#mask-a-screenshot-without-downloading-weights).

## Why the field matters

In this fictional example, **mulberry** is a customer reference. OCR reads it correctly, but the text and image detectors alone leave it visible. When the host marks the field private, the same run covers its box and removes the value from both text streams.

| OCR and vision | With accessibility and a field rule |
|---|---|
| ![The reference mulberry remains visible](docs/images/ocr.png) | ![The reference and protected control are covered](docs/images/combined.png) |

The Windows test reads the bounds and protected state of its own offscreen controls. The customer-reference rule is supplied by the demo app. The [original form](docs/images/form.png) and [recorded walkthrough](release/Recall-call.html) contain fictional content. Download the HTML and open it locally to view the recording.

The [phase-by-phase recheck](docs/RECHECK.md) covers the training data, model export, privacy fixes and remaining risks. The [portable regression tests](tests/test_privacy.py) recreate both images above from saved inputs.

## Check the project in two minutes

Download the repository ZIP and extract it, or clone it. In that folder, run the following with Python 3.13. On Windows, use `py -3.13` in place of `python` if needed.

```console
python review.py
```

No package installation, model download, GPU or login is needed. The script checks 532 PNG files, independently recalculates coverage from both sets of recorded masks, then runs the compact text rules on [a fictional note](samples/traces/sample.txt). It should end with **Checks passed**. This path does not repeat neural inference.

## Mask a screenshot without downloading weights

This example runs the text rules and paints a real PNG using the supplied fictional [OCR words](samples/traces/ocr.json) and [protected field](samples/traces/masked-field.json). It skips the neural image model. On Windows, extract the project to D: and run these commands in PowerShell at the repository root.

```powershell
. .\setup.ps1
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: "pillow>=11,<14" "numpy>=2.1,<3"
.\.venv\Scripts\python.exe src/redact.py samples/traces/sample.png --compact --model off --ocr samples/traces/ocr.json --ax samples/traces/masked-field.json --frame-id demo-1 --include-text --out outputs/trace-demo
```

Compare [the input](samples/traces/sample.png) with `outputs/trace-demo/redacted.png`. The passcode should be hidden in the image and replaced in `redacted.json`. Choose a fresh output folder on repeat runs. Use `--include-text` only for local inspection.

### Reproduce the customer reference example

With the same environment, run the following two commands. They use the same fictional form and saved Windows OCR. Only the second run adds the accessibility trace and the app's field rule. These commands need neither native OCR nor weights.

```powershell
.\.venv\Scripts\python.exe src/redact.py docs/images/form.png --compact --model off --ocr samples/traces/form-ocr.json --frame-id form-demo-1 --include-text --out outputs/form-ocr
.\.venv\Scripts\python.exe src/redact.py docs/images/form.png --compact --model off --ocr samples/traces/form-ocr.json --ax samples/traces/form-ax.json --frame-id form-demo-1 --include-text --out outputs/form-combined
```

Compare the two folders. In the second PNG and JSON, the customer reference should disappear while the display mode stays readable. This reproduces the illustrated result on one example. The [live field test](src/fields_demo.py) also runs the image model and collects fresh Windows control data.

For live neural inference, use the [Windows demo](#run-the-live-windows-demo). The full text profile adds Presidio and GLiNER and requires more memory.

## What happened on 500 screenshots?

The same 450 sensitive and 50 clean synthetic screens were scored on Windows CPU without accessibility hints. The test split was excluded from training and inspected during development. It measures regression performance on these layouts.

| Measure | Full | Compact |
|---|---:|---:|
| Sensitive screens with every marked rectangle covered | **362/450 (80.4%)** | **283/450 (62.9%)** |
| Screens with at least one entirely untouched field | 67/450 | 148/450 |
| Individual rectangles fully covered | 4,066/4,175 | 3,910/4,175 |
| Clean screens with an unwanted mask | 22/50 | 22/50 |
| All changed text pixels hidden on paired positive screens | 18/22 | 15/22 |
| Warm median per frame | 893 ms | 574 ms |
| Peak Python memory in a separate 26-case test | 1,560 MiB | 215 MiB |

The timing runs overlapped on one PC. Peak memory excludes the OCR process. [Read the results and limitations](docs/RESULTS.md) or inspect the [full](results/full/summary.json) and [compact](results/compact/summary.json) metrics directly.

### A failure worth seeing

![A visible first-row team room in the masked table](docs/images/miss.png)

The first team room remains readable even though other values are covered. The GUI lets a reviewer draw a mask over it. A nonzero mask count cannot authorise a transfer. The [host interface](src/recall.py) always denies automatic upload and offers an explicit callback for local review.

## Follow the implementation

| Question | Start here |
|---|---|
| How does Recall supply a frame or plain text? | [Integration contract](docs/INTEGRATION.md) and [host code](src/recall.py) |
| How are text and pixels linked? | [Text detectors](src/detect.py) and [mask fusion](src/redact.py) |
| How can a person correct a miss? | [Local runner](src/run_local.py) and [review window](src/review_ui.py) |
| Where did the image model come from? | [Data, training and export](docs/MODEL.md) |
| How were the numbers calculated? | [Evaluator](src/evaluate.py), [pixel scorer](src/score.py) and [independent recount](review.py) |
| What was verified locally? | [Verification report](docs/VERIFICATION.md) |
| What can be redistributed? | [Model provenance and dependency notices](docs/NOTICES.md) |

The next useful test is a consented, on-device comparison of the same workflow with and without Recall's own field metadata. Count text leaks, image leaks and unwanted masks separately. Mac execution, real-world performance and commercial distribution remain open.
