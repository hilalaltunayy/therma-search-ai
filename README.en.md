<div align="center">

<img src="assets/readme/hero.svg" width="100%" alt="Therma Search AI — deep learning person detection in thermal UAV imagery">

<a href="README.md"><img src="https://img.shields.io/badge/T%C3%BCrk%C3%A7e-ge%C3%A7-22D3EE?style=for-the-badge&labelColor=0B1426" alt="Türkçe'ye geç"></a>&nbsp;<a href="README.en.md"><img src="https://img.shields.io/badge/English-active-C9B5F7?style=for-the-badge&labelColor=0B1426" alt="English (active)"></a>

<br>

![Python](https://img.shields.io/badge/Python-3.10+-A8D9FA?style=flat-square&logo=python&logoColor=A8D9FA&labelColor=16243A) ![YOLO11s](https://img.shields.io/badge/YOLO11s-baseline-F6D58E?style=flat-square&logo=ultralytics&logoColor=F6D58E&labelColor=16243A) ![Next.js](https://img.shields.io/badge/Next.js-App_Router-C9B5F7?style=flat-square&logo=nextdotjs&logoColor=C9B5F7&labelColor=16243A) ![TypeScript](https://img.shields.io/badge/TypeScript-strict-A8D9FA?style=flat-square&logo=typescript&logoColor=A8D9FA&labelColor=16243A) ![Tailwind](https://img.shields.io/badge/Tailwind_CSS-v4-C9B5F7?style=flat-square&logo=tailwindcss&logoColor=C9B5F7&labelColor=16243A) ![Colab](https://img.shields.io/badge/Google_Colab-notebooks-F6D58E?style=flat-square&logo=googlecolab&logoColor=F6D58E&labelColor=16243A) ![Status](https://img.shields.io/badge/UI-DEMO_%2F_MOCK-F6D58E?style=flat-square&labelColor=16243A)

</div>

<br>

## ◉ About

A computer engineering capstone project for deep learning based person detection in thermal UAV imagery. In the long term it will lay the groundwork for post-disaster regional search-and-rescue prioritization, mapping and accessible route suggestions.

> [!NOTE]
> **Phase 1 delivery:** A modular Python foundation and HIT-UAV exploration tools. At that point there was no training, model weight, model metric or real dataset measurement yet. The plan was to start with YOLO11s and then compare RF-DETR Small.
>
> **Current status:** YOLO11s training (Notebook 04), WiSARD external evaluation (Notebook 05) and error analysis (Notebook 06) have been added; Phase 07 is at the controlled-training preparation stage. The RF-DETR Small comparison is still planned. Details in the [notebook phases](#-notebook-phases) below. A synchronous single-image FastAPI service and frontend HTTP integration are also implemented; end-to-end testing with the real `best.pt` checkpoint has not been performed yet.

<img src="assets/readme/pipeline-en.svg" width="100%" alt="How it works: thermal UAV imagery → deep learning detection → search and rescue prioritization">

<div align="center">

| 🚀 Start | 💻 Product | 🧪 Research | 📚 Reference |
| :---: | :---: | :---: | :---: |
| [Getting started](#-getting-started) | [Interface](#-interface) | [Notebook phases](#-notebook-phases) | [Dependencies](#-dependencies) |
| [Web application](#-web-application-phase-2-web) | [Real vs. mock](#real-vs-mock) | [Roadmap](#-roadmap) | [Validation and limits](#-validation-and-limits) |
| [File tree](#-file-tree) | [Backend and API](#-backend-and-api) | | [Codex and Claude Code](#-codex-and-claude-code) |

</div>

## 💻 Interface

**Current interface** — in DEMO / MOCK mode while no backend is connected.

<table>
  <tr>
    <td width="50%"><img src="assets/readme/screenshots/01-detection-workspace.webp" alt="Detection Workspace — upload area and analysis task panel"><br><sub><b>Detection Workspace</b> · file upload, analysis task, confidence threshold</sub></td>
    <td width="50%"><img src="assets/readme/screenshots/02-detection-analytics.webp" alt="Detection Analytics — empty state before any analysis"><br><sub><b>Detection Analytics</b> · no sample values are shown without real data</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/readme/screenshots/03-search-rescue.webp" alt="Search & Rescue — planned module cards"><br><sub><b>Search &amp; Rescue</b> · second-term modules, "Planned · no data"</sub></td>
    <td width="50%"><img src="assets/readme/screenshots/04-model-dataset-lab.webp" alt="Model & Dataset Lab — planned engineering cards"><br><sub><b>Model &amp; Dataset Lab</b> · lists the expected source reports</sub></td>
  </tr>
</table>

<sub>The interface itself is in Turkish.</sub>

> [!IMPORTANT]
> The two images below are a **target design / concept**: they show how the interface will look once the model and backend are connected. The detections, scores and the "API connected / Model loaded" state in them are not output from a real run.

<table>
  <tr>
    <td width="50%"><img src="assets/readme/screenshots/05-concept-workspace.webp" alt="Concept: two person detections in a thermal image"><br><sub><b>Concept</b> · Person boxes on a thermal image</sub></td>
    <td width="50%"><img src="assets/readme/screenshots/06-concept-analytics.webp" alt="Concept: analysis summary, score distribution and history"><br><sub><b>Concept</b> · analysis summary, score distribution, history</sub></td>
  </tr>
</table>

## 🧭 Roadmap

<img src="assets/readme/roadmap-en.svg" width="100%" alt="Roadmap: Notebooks 01–06 and the web UI are complete, Phase 07 is in progress; RF-DETR, FastAPI wiring and search-and-rescue modules are planned">

> [!NOTE]
> The roadmap visual preserves the PR #14 stage. See [Backend and API](#-backend-and-api) for the current FastAPI implementation and validation status.

## 🚀 Getting started

Python **3.10+** and a CPU are enough. From the project root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python tests/validate_notebook.py
```

> [!TIP]
> Windows activation command: `.venv\Scripts\activate`. The notebook validator generates small synthetic data; it does not download any dataset or model. It writes its output under `outputs/validation/`, which is not tracked by Git.

## 🌐 Web application (Phase 2, `web/`)

The Therma Search AI operations interface: Next.js (App Router) + React + TypeScript (strict) + Tailwind CSS v4. It is independent of the Python project and requires Node.js **20.9+**.

```bash
cd web
npm ci
npm run dev        # http://localhost:3000  (redirects to Detection Workspace)
```

Production trial and checks:

```bash
npm run build && npm run start   # production build
npm run lint
npm run typecheck
npm test                         # vitest unit tests
```

> [!WARNING]
> **Mode separation:** The default `mock` mode runs an in-browser **DEMO / MOCK DATA** service: the file you upload is really previewed/played, but the boxes and scores are **synthetic, seeded random** values unrelated to the image content, and durations are simulated. Mock mode sends no files anywhere. `NEXT_PUBLIC_THERMA_API_MODE=http` (`web/.env.example`) uses the implemented synchronous FastAPI service for one JPEG/PNG and requires a trusted local Person YOLO11s checkpoint. Fake-model HTTP integration tests passed; **end-to-end testing with the real `best.pt` has not been performed yet**. HTTP errors never fall back to mock; video/job simulation remains DEMO-only.

### Real vs. mock

The table below preserves the default DEMO scope shown by PR #14. In HTTP mode, inference, boxes, scores, measured time and health/capabilities are now provided by the service; persistent history/GPS/routes remain planned. End-to-end validation with a real checkpoint is pending.

| ✅ Real (works) | 🧪 Mock / not yet available |
| --- | --- |
| File selection/drag-and-drop, type/size validation, image/video preview and playback | Detection boxes and scores (synthetic) |
| Threshold filter, box/label/class toggles, original/processed/split view | Model inference, processing time (simulated) |
| Job status flow: ready, processing, succeeded, error, cancelled (errors are simulated in mock) | GPS, risk score, map, route, teams and Model & Dataset Lab ("Planned" cards only) |
| Statistics/histogram/timeline calculations (over the given result) | Persistent analysis history, backend health/capability info |

DEMO-mode MP4 playback depends on the browser's H.264 support; a file that cannot be decoded is rejected with a clear error message. The legacy draft link [docs/api-contract.md](docs/api-contract.md) now points to the [single canonical contract](docs/inference_api_contract.md). Design system: [docs/frontend-design-system.md](docs/frontend-design-system.md).

## 🔌 Backend and API

| Feature | First real release |
| --- | --- |
| One image | Synchronous `POST /api/v1/detections`; multipart `image`, optional `confidence=0.25` |
| Health / capabilities | `GET /api/v1/health`, `GET /api/v1/capabilities` |
| Validation | JPEG/PNG, up to **10 MiB / 25 million pixels**; EXIF orientation is applied |
| Output | Person=0, oriented original-pixel `bbox_xyxy`; actual checkpoint SHA256/version and measured processing time |
| Scope | No video/asynchronous job endpoints; no model/data downloads or training |

> [!IMPORTANT]
> Automated validation uses a **fake model**. End-to-end testing with the real `best.pt` checkpoint has not been performed yet; no real model accuracy/latency result is claimed. Existing research metrics belong to separate experiments.

Copy a trusted local `best.pt` to the Git-ignored `weights/best.pt` beforehand. In your active Python environment, from the project root:

```bash
python -m pip install -r requirements-inference.txt
export THERMA_CHECKPOINT="$PWD/weights/best.pt"
export THERMA_DEVICE=cpu
export THERMA_CORS_ORIGINS=http://localhost:3000
uvicorn src.api.app:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Swagger: **http://localhost:8000/docs**. Example request:

```bash
curl --fail-with-body http://localhost:8000/api/v1/detections \
  -F 'image=@/absolute/path/thermal.png;type=image/png' \
  -F 'confidence=0.25'
```

Put the following in `web/.env.local` and restart Next.js (`cd web && npm ci && npm run dev`):

```dotenv
NEXT_PUBLIC_THERMA_API_MODE=http
NEXT_PUBLIC_THERMA_API_URL=http://localhost:8000
```

[📘 Setup · Windows/CUDA · real-checkpoint verification](docs/inference_service.md) · [🔗 Canonical contract](docs/inference_api_contract.md) · [✅ Executed validations](docs/validation_inference_service.md)

Use the Python/web checks and `python tests/run_api_web_integration.py` for fake-model live HTTP tests. Weights cannot be supplied through HTTP and are not committed; previous checkpoints/data/reports are preserved. Docker and ONNX remain separate future work. Linked implementation documents are in Turkish.

## 🌳 File tree

<img src="assets/readme/structure-en.svg" width="100%" alt="Repository structure diagram: Python core (src/data, src/training, src/evaluation), research workflow (notebooks, configs, tests), product and docs (web, docs, root files)">

<details>
<summary><b>Full file tree as text</b> (for copying)</summary>

```text
therma-search-ai/
├── README.md · README.en.md
├── AGENTS.md · CLAUDE.md
├── requirements.txt
├── requirements-colab.txt
├── requirements-training-colab.txt
├── requirements-api.txt · requirements-inference.txt · requirements-test.txt
├── .gitignore
├── .github/workflows/readme-change-audit.yml
├── .github/workflows/inference-tests.yml
├── assets/readme/                 # README visuals
├── web/                           # Phase 2 web application (Next.js)
│   └── src/ app · components · features · lib · state · config
├── configs/
│   ├── hit_uav.example.json
│   └── phase07_experiment_matrix.json
├── docs/
│   ├── api-contract.md · inference_api_contract.md
│   ├── inference_service.md · validation_inference_service.md
│   ├── frontend-design-system.md
│   ├── dataset_sources.md · research_decisions.md
│   ├── leakage_review.md · wisard_exploration.md
│   ├── yolo11s_baseline.md · wisard_external_evaluation.md
│   ├── phase06_error_analysis.md · phase06_evidence_review.md
│   ├── phase07_controlled_training.md · phase07_experiment_matrix.md
│   └── validation*.md             # validation logs
├── notebooks/
│   ├── 01_hit_uav_exploration.ipynb
│   ├── 02_hit_uav_real_audit.ipynb
│   ├── 03_wisard_exploration.ipynb
│   ├── 04_hit_uav_yolo_training.ipynb
│   ├── 05_wisard_external_evaluation.ipynb
│   ├── 06_hit_uav_error_analysis.ipynb
│   └── 07_hit_uav_controlled_training.ipynb
├── src/
│   ├── __init__.py
│   ├── api/                       # FastAPI: app.py · images.py · schemas.py
│   ├── data/
│   │   ├── inventory.py · annotations.py · audit.py
│   │   ├── download.py · exploration.py
│   │   ├── hit_uav.py · hit_uav_archive.py · hit_uav_reports.py
│   │   ├── leakage.py · leakage_reports.py
│   │   └── wisard.py · wisard_reports.py · wisard_sample*.py
│   ├── training/
│   │   ├── baseline.py · hit_uav_yolo.py
│   │   └── phase07_plan.py · phase07_runtime.py
│   └── evaluation/
│       ├── inference.py · person_detection.py · native_preflight.py
│       ├── error_analysis.py · phase06*.py
│       └── wisard_external*.py
└── tests/
    ├── test_*.py                  # unittest
    └── validate_*.py              # notebook validators
```

</details>

`data/`, `outputs/`, `.venv/`, large images/archives and model weights are ignored. Check the files separately with `git status --short` before committing.

<sub>In the Phase 1 delivery `training/` and `evaluation/` were placeholders only; the modules above were added in later phases.</sub>

## 🧪 Notebook phases

| Phase | Notebook | What it does | Runtime | Open |
| :---: | --- | --- | :---: | :---: |
| **01** | `01_hit_uav_exploration` | HIT-UAV exploration: file tree, raw labels, counts and quality | CPU | [Setup ↓](#01--running-the-notebook-in-colab) |
| **02** | `02_hit_uav_real_audit` | Real data audit from the Drive ZIP, unlabeled images, leakage review | CPU | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/feature/hit-uav-leakage-review/notebooks/02_hit_uav_real_audit.ipynb) |
| **03** | `03_wisard_exploration` | WiSARD IR/VIS sample: integrity, pairing hypotheses, similarity | CPU | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/03_wisard_exploration.ipynb) |
| **04** | `04_hit_uav_yolo_training` | Person-only YOLO11s training and a separate test | GPU | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/04_hit_uav_yolo_training.ipynb) |
| **05** | `05_wisard_external_evaluation` | WiSARD IR zero-shot external evaluation | GPU (preferred) | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/05_wisard_external_evaluation.ipynb) |
| **06** | `06_hit_uav_error_analysis` | Validation error analysis and a controlled experiment plan | GPU (preferred) | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/06_hit_uav_error_analysis.ipynb) |
| **07** | `07_hit_uav_controlled_training` | Controlled training preparation and GPU memory preflight; training gate closed | GPU | [Notebook ↗](notebooks/07_hit_uav_controlled_training.ipynb) |

The full description of each phase is below; click a title to expand it. The linked documents are in Turkish.

<details>
<summary><b>01 · Running the notebook in Colab</b></summary>

<a id="01--running-the-notebook-in-colab"></a>

1. Upload `notebooks/01_hit_uav_exploration.ipynb` to Colab or open it from your own GitHub repository. Choose a CPU runtime.
2. Upload **the entire project code** into `/content/therma-search-ai` or clone it with your own repository URL. Uploading the notebook alone does not provide the `src/` modules. This step does not provide the dataset.
3. Run `%pip install -r /content/therma-search-ai/requirements.txt` in a setup cell. Adjust the `PROJECT_ROOT` path in the notebook if needed.
4. First verify the fixed ID and terms of use of the official Zenodo **v1.2.1** record. Set `RECORD_ID` and `CHECK_REMOTE_METADATA` in the metadata section. This section only fetches metadata.
5. Mount the existing, integrity-checked data from Drive and choose `DATA_ROOT`. If you decide to download in the future, use the notebook's **separate and off-by-default** download/extraction sections; the file name and size limits are entered by the user.
6. Inspect the file tree and the raw labels. Fill a copy of `configs/hit_uav.example.json` with the real schema, coordinate convention and existing split paths; point `CONFIG_PATH` to that copy. `schema_confirmed` should be set to `true` only after this review. The example config contains no real data paths.
7. Run the counting, box display and quality cells. `HASH_IMAGES=True` enables the exact file duplicate check. Optionally save the report with `SAVE_REPORT=True`. Empty or faulty data is never presented as if it had been measured.

Detailed source/version status and the small WiSARD sample option: [docs/dataset_sources.md](docs/dataset_sources.md). Coordinate, class counting and methodology decisions: [docs/research_decisions.md](docs/research_decisions.md).

</details>

<details>
<summary><b>02 · Automated real data audit with the Drive archive</b></summary>

<br>

[02_hit_uav_real_audit.ipynb](notebooks/02_hit_uav_real_audit.ipynb) reads the existing ZIP **without downloading it and without fully extracting it**. It uses a separate HIT-UAV adapter for the `annotation`, `filename`, pixel `xywh` and 0–4 class mapping that the user verified in Colab. Notebook 01 and the generic COCO/VOC readers are preserved.

1. [Open Notebook 02 in Colab](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/feature/hit-uav-leakage-review/notebooks/02_hit_uav_real_audit.ipynb) and run the cells in order on a CPU runtime. The code revision is pinned inside the notebook; the real commit is written to the report.
2. The first cell prepares the public code repository and only checks the `requirements-colab.txt` packages with `--no-deps`. **Do not install the main requirements.txt in Colab:** this lightweight path does not change the ipykernel/jupyter-client packages; the existing Pillow 11.3.0 and Matplotlib 3.10.0 are compatible with the ranges.
3. Allow the Drive connection. Default archive: `/content/drive/MyDrive/ThermaSearchAI/datasets/hit_uav_v1.2.1.zip`. If your path is the same, no extra setting is needed. If the existing ZIP cannot be found, a clear error is raised instead of downloading.
4. Persistent outputs are saved automatically to `/content/drive/MyDrive/ThermaSearchAI/reports/hit_uav/run_.../`: class and Person size charts, three default boxed sample PNGs, a split CSV, a quality JSON and version/date/commit/configuration metadata. Earlier reports are preserved; not all images are saved again.

The user's earlier counts — train **2029/8533/17628**, val **290/1168/2460**, test **579/2611/4811** (images/Person/objects) — are a comparison reference only. The notebook recomputes them and shows any mismatch. The approximate 12×19 median is not copied into the result. DontCare is preserved. A shared file name check neither proves nor rules out near-frame/same-flight leakage; the splits do not change.

The real Drive archive is not accessible in this development environment; the new flow has been tested with a synthetic ZIP. The user's earlier MD5 verification is stored in the metadata as a **user statement**; this run does not claim to have recomputed MD5. ZIP CRC is checked for the members that are read. Reporting and scope details are in the notebook.

</details>

<details>
<summary><b>02 · Unlabeled images and leakage review (sections 9–11)</b></summary>

<br>

**Sections 9–11** were added to the end of Notebook 02; Notebook 01 did not change. Open the current notebook and run the existing analysis with the first setup/Drive/ZIP cells; then run the **9 · configuration**, **10 · scan/save** and **11 · visual review** cells in order. The new sections use the `src/data/leakage.py` and `leakage_reports.py` modules; the bootstrap code reference is pinned to the version that contains them. Open the new notebook in a clean Colab CPU runtime.

Images with zero **raw** annotations are selected; the 21/3/8 counts reported by the user are recomputed and compared. All contact sheet pages of each split are shown; assess human presence manually in `manual_review.csv`, which matches by file name and `review_id`. Human decision fields are left blank; no automatic negative acceptance or label change is made. DontCare counts as an annotation. Samples left empty because of a faulty box, or with a missing image record, are flagged with a separate reason.

SHA256 is computed for the image file bytes in the source ZIP and separately for the natural mode/size/pixels. **Exact duplicate overlaps** are reported separately from 64-bit dHash **Hamming ≤4** near candidates. The threshold and output limits are set in section 9. Uniform thermal scenes can produce false similarity; visual similarity is not definitive leakage. File name groups are an unverified hypothesis, not flight IDs. The possibility of missing near-flight frames remains.

The new package is saved under `run_leakage_.../` in the same Drive root: contact sheet PNGs, the manual CSV, a hash inventory, exact pair CSV/all-groups JSON, near candidate CSV, at most 12 pair images, file name hypotheses and a summary JSON with scope/error/limit/source information. Earlier reports and user decisions are preserved. All readable cross-split pairs are scanned; if the CSV limit is reached, the total and the truncation status are recorded explicitly. Details: [docs/leakage_review.md](docs/leakage_review.md).

</details>

<details>
<summary><b>03 · WiSARD: Run all</b></summary>

<br>

[Open Notebook 03 in Colab](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/03_wisard_exploration.ipynb) and choose **Runtime → Run all** on a CPU runtime. Google access permission may be needed on the first Drive connection. You do not need to enter cells, regexes, PairingSpec/LabelSpec or frame numbers.

Default existing ZIP: `/content/drive/MyDrive/ThermaSearchAI/datasets/WiSARD_Multi_Modal_Sample.zip`. On the known MtErie IR/VIS sample the notebook recounts all images/labels and runs checks for integrity, classes, empty/missing labels, box sizes, count.txt, two pairing hypotheses and within-modality dHash/SHA similarity. If each hypothesis has enough candidates, 10 different frames are saved with their ground-truth boxes. CSV/JSON, 200 DPI PNGs and an academic Markdown report in the new run folder are written automatically under `/content/drive/MyDrive/ThermaSearchAI/reports/wisard/run_wisard_.../`. Earlier reports are preserved.

IR n ↔ VIS n and IR n ↔ VIS n−1 are reported separately. The preference is a **provisional hypothesis**; count agreement/EXIF time candidates do not confirm physical synchronization. Human annotations are not a count of unique people; IR/VIS counts are kept separate. An empty TXT is not automatically accepted as negative. For an unknown ZIP, an explicit diagnostic report is produced without guessing labels/pairing. If the ZIP is missing it is not downloaded; an error record is written. No training or random split is created.

Notebooks 01/02, the HIT-UAV analyses, data files and old reports are preserved. The real WiSARD ZIP is not accessible in the development environment; validation is done with a synthetic fixture and notebook execution. [Method and output details](docs/wisard_exploration.md) · [New validation log](docs/validation_wisard_one_pass.md).

</details>

<details>
<summary><b>04 · First YOLO11s training</b></summary>

<br>

[Open Notebook 04 in Colab](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/04_hit_uav_yolo_training.ipynb), choose a **GPU** runtime and select **Run all**. The first Drive connection permission may be needed. The existing `ThermaSearchAI/datasets/hit_uav_v1.2.1.zip` is read automatically; the data is validated, a Person-only YOLO copy is prepared, YOLO11s is trained with 40 epochs/patience 10, and the `best.pt` selected by validation is tested separately. Without a GPU, CPU training does not start. The required pretrained weight is downloaded in Colab; model/data results were not produced in this development delivery.

Safe starting policy: images with zero **raw** annotations and images containing DontCare are excluded from all splits in the derived copy; boxes of other classes are out-of-target background. The excluded image/Person counts and the remaining Person-background samples are reported separately. The source data and the original split memberships are preserved. If there is a data/conversion error, training does not start. The results are an **exploratory baseline** on the filtered test subset; because of the 1880 reported dHash candidates, no independent field generalization is claimed.

Outputs are saved to Drive under `ThermaSearchAI/runs/hit_uav_yolo11s/run_yolo11s_.../`: best.pt, manifest, train/validation loss/metrics, separate test mAP and Precision/Recall at a fixed threshold, PR curves, confusion matrix, GT/prediction and FP/FN examples, duration/GPU/version/parameters. Weights are not pushed to GitHub. Notebooks 01–03 and the frontend files are not changed.

[Running, data policy and scientific scope](docs/yolo11s_baseline.md) · [Shared FastAPI/Next.js inference contract](docs/inference_api_contract.md) · [Validation log](docs/validation_yolo11s_baseline.md). The training dependency is in the separate `requirements-training-colab.txt`.

</details>

<details>
<summary><b>05 · WiSARD IR zero-shot external evaluation</b></summary>

<br>

[Open Notebook 05 in Colab](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/05_wisard_external_evaluation.ipynb), preferably choose a GPU and select **Runtime → Run all**. The first Drive permission may be needed. The notebook automatically uses `run_yolo11s_20261120T151540Z_78fb2af9/best.pt` and the existing WiSARD sample ZIP; it does not download a model/data and does not retrain.

Only verified IR images are evaluated. Ambiguous images with empty TXT files are excluded from scoring and saved for visual review. A corrupt IR annotation stops all scoring. Ultralytics mAP and fixed confidence=.25 / IoU=.50 TP-FP-FN results are computed separately; small-object recall uses explicit GT denominators. There is no threshold optimization, VIS, pairing or synchronization.

Model/ZIP SHA256, versions, device, configuration, per-image CSV/JSONL, 200 DPI images and reports are saved automatically under `ThermaSearchAI/reports/wisard_external_eval/run_wisard_external_.../`. CPU evaluation is possible without a GPU. This single-flight, temporally correlated sample is a limited cross-dataset stress test; it is not evidence of independent task generalization and is not a benchmark directly equivalent to the HIT-UAV scores.

[Protocol and running details](docs/wisard_external_evaluation.md) · [Validations actually run](docs/validation_wisard_external.md). Earlier notebooks, model runs, reports and the frontend are preserved.

</details>

<details>
<summary><b>06 · Source validation error analysis and controlled experiment plan</b></summary>

<br>

[Open Notebook 06 in Colab](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/06_hit_uav_error_analysis.ipynb), preferably choose a GPU and select **Run all**. The existing HIT-UAV checkpoint is examined only on the original filtered validation set; no training, test inference or WiSARD model selection is done. The earlier DontCare/zero-raw-annotation policy is preserved. If the WiSARD ZIP is present, only a GT/pixel description is made.

New error categories, small-object recall, confidence/contrast/size distributions, a native/fixed method check and reports are saved under `ThermaSearchAI/reports/phase06_error_analysis/run_phase06_.../`. [Running and method](docs/phase06_error_analysis.md) · [Additional package review](docs/phase06_evidence_review.md) · [Phase 07 experiment matrix (not run)](docs/phase07_experiment_matrix.md). WiSARD is now seen diagnostic data; final generalization needs new independent external data.

</details>

<details>
<summary><b>07 · Controlled training preparation</b></summary>

<br>

Phase 07 controlled training preparation: [Notebook 07](notebooks/07_hit_uav_controlled_training.ipynb) and the [real baseline settings/Colab instructions](docs/phase07_controlled_training.md). The default Run all performs preparation + a GPU memory preflight; the training gate is closed.

</details>

## 📦 Dependencies

<div align="center">

![Pillow](https://img.shields.io/badge/Pillow-images-A8D9FA?style=flat-square&labelColor=16243A) ![Matplotlib](https://img.shields.io/badge/Matplotlib-charts-C9B5F7?style=flat-square&labelColor=16243A) ![nbformat](https://img.shields.io/badge/nbformat-notebooks-F6D58E?style=flat-square&labelColor=16243A) ![nbclient](https://img.shields.io/badge/nbclient-execution-A8D9FA?style=flat-square&labelColor=16243A) ![ipykernel](https://img.shields.io/badge/ipykernel-kernel-C9B5F7?style=flat-square&labelColor=16243A)

</div>

| Direct dependency | Used for |
| --- | --- |
| Pillow | Image resolution, pixel loading and integrity checks |
| Matplotlib | Class/resolution distributions and boxed samples |
| nbformat | Notebook generation and schema validation |
| nbclient | Running cells from start to finish |
| ipykernel | Python notebook kernel |

Tests use the standard `unittest`; pytest is not required. Ranges are in requirements.txt; it is not a full environment lock. Each exploration report records the versions used. Training dependencies are in `requirements-training-colab.txt`, serving in `requirements-inference.txt`, and all Python tests including the fake model in `requirements-test.txt`; API dependencies are separate in `requirements-api.txt`.

## ✅ Validation and limits

The checks actually run and their results are recorded in [docs/validation.md](docs/validation.md). Synthetic tests are not real HIT-UAV validation.

<details>
<summary><b>Limits and next step from the Phase 1 delivery</b></summary>

<br>

In the first Phase 1 delivery, access to Zenodo and the WiSARD project site was blocked by policy from this Cloud environment. Therefore the Zenodo v1.2.1 record ID/license/checksums and the WiSARD distribution version/sample link could not be verified yet. Image counts, resolutions, DontCare details, the real label schema and split memberships have not yet been measured on local data. The compatibility of the generic COCO/VOC adapters with the real distribution also awaits verification.

**Next step:** Reproduce the counts in the existing Drive archive with Notebook 02 and review the persistent quality reports; complete the license/leakage review separately. User approval will be obtained for DontCare and the leakage/evaluation protocol before training.

</details>

## 🤖 Codex and Claude Code

[AGENTS.md](AGENTS.md) is the single main source of shared rules. Codex uses this file as its project instructions. [CLAUDE.md](CLAUDE.md) passes the same rules to Claude Code through `@AGENTS.md` on its first line, followed only by short usage notes specific to Claude Code. When shared rules change, AGENTS.md is updated; duplicate rules are not kept in both files. No Claude API, MCP, hook or automation has been set up.

<br>

<img src="assets/readme/footer.svg" width="100%" alt="">

<div align="center"><sub><a href="#">↑ Back to top</a> · <a href="README.md">Türkçe</a></sub></div>
