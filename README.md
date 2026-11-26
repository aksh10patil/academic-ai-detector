# Academic AI Detector (PaperCheck Local)

**A 100% local, free, open-source AI writing checker and pre-submission review tool for students, researchers, and academic writers.**

Academic AI Detector (**PaperCheck Local**) runs an academic-tuned open-weight transformer classifier ([`desklib/ai-text-detector-academic-v1.01`](https://huggingface.co/desklib/ai-text-detector-academic-v1.01), built on `microsoft/deberta-v3-large`) directly on your own computer. Upload a research paper, thesis chapter, essay, or manuscript (`.pdf`, `.docx`, `.txt`)—or paste draft text directly—to identify passages that exhibit strong AI-like statistical patterns before you submit to a university, advisor, conference, or journal.

> **Core Principle:** This is a **private pre-submission writing review aid**, **not** a plagiarism or academic misconduct detector. A high score means *"consider reviewing this passage for overly formulaic phrasing,"* never *"this passage is proven to be AI-generated."*

![PaperCheck Local — Academic AI Detector dashboard showing local analysis of a 2017 research paper](docs/dashboard-preview.jpg)

---

## Why This Project Exists (and Why It Helps Students & Researchers)

Students, PhD candidates, and researchers often want to check whether parts of their draft sound unintentionally robotic or heavily edited before submission—but existing online AI detectors create real problems:

1. **Privacy & IP Risk on Third-Party Websites:** Uploading an unpublished manuscript, thesis, grant proposal, or peer-review draft to a random web detector hands sensitive intellectual property to third-party servers. PaperCheck Local processes every document **100% in memory on `localhost`**—once the model weights are cached, it works completely offline.
2. **Paywalls & Arbitrary Word Limits:** Most commercial detectors cap free checks at 500–1,200 words and charge subscriptions for full papers. PaperCheck Local analyzes full 20+ page PDFs and DOCX manuscripts locally with zero usage limits.
3. **False Positives on Academic Formatting & ESL Prose:** General-purpose web detectors routinely misread reference lists, tables, footnotes, PDF line-break hyphens, and formal non-native English writing as "AI-generated." PaperCheck Local strips academic boilerplate, tables, and bibliographies before scoring, uses overlapping context windows, and applies a conservative `0.90` (90%) review threshold instead of a hair-trigger `0.50` cutoff.

### Who Is It Useful For?
- **University Students & Graduate Researchers** checking essays, dissertations, and theses locally before submission.
- **ESL / Non-Native Academic Writers** verifying which sections of a heavily proofread draft might trigger overly strict automated flags.
- **Journal & Conference Authors** reviewing manuscripts safely offline without violating confidentiality or publisher embargoes.
- **ML / NLP Learners** studying practical document layout parsing (`PyMuPDF`), sliding-window transformer inference (`DeBERTa-v3-large` mean pooling), and FastAPI + Next.js full-stack architecture.

---

## Key Features

- **100% Local & Private:** Runs on Apple Silicon (`mps`), NVIDIA GPUs (`cuda`), or `cpu` with zero cloud APIs, accounts, telemetry, or disk logging.
- **Multi-Format & Paste Support:** Upload `.pdf`, `.docx`, or `.txt` files via drag-and-drop, paste raw text directly in the **Paste Text** tab, or click **Test Demo Paper (2017)** to benchmark *Attention Is All You Need* (`arXiv:1706.03762`) locally.
- **Layout-Aware Academic PDF Parsing:** Automatically excludes detected tables, figure/table captions, running headers/footers, page numbers, footnotes, arXiv stamps, and author/email front-matter before scoring.
- **Smart Reference & Back-Matter Stripping:** Truncates `References`, `Bibliography`, `Works Cited`, `Acknowledgements`, and `Funding` sections (configurable toggle).
- **Overlapping Section-Aware Windows:** Splits prose along section boundaries, folds small subsections (`<150` words) for stable context, and scores ~50% overlapping sentence-aligned windows so boundary artifacts don't skew passage scores.
- **Plain-English Dashboard & Live Threshold Slider:** Displays an overall verdict (**Likely Human-Written**, **Mostly Human-Written**, **Mixed / Partially AI-Like**, **Most Likely AI-Generated**), word-weighted AI percentages, section badges, and instant client-side threshold updates (`0.50`–`0.99`) without re-running inference.
- **Exportable Reports:** Download a clean Markdown (`.md`) pre-submission report or print/save as PDF directly from the browser.

---

## How It Works

```text
[ PDF / DOCX / TXT Upload or Paste Text (Next.js UI @ localhost:3000) ]
                                 │
                                 ▼
[ FastAPI Local Server (@ localhost:8000) ]
   ├── 1. Layout Parser   (PyMuPDF block & table filtering / python-docx / UTF-8)
   ├── 2. Cleaner         (Repair split hyphens, ligatures, quotes; strip references)
   ├── 3. Section Chunker (Split by section; 220–300w display chunks; skip <45w)
   ├── 4. Sliding Windows (~50% overlapping ~240w sentence windows per section)
   ├── 5. Transformer     (desklib/ai-text-detector-academic-v1.01 on MPS/CUDA/CPU)
   └── 6. Aggregator      (Word-weighted smoothed scores + 3-tier confidence labels)
                                 │
                                 ▼
[ Interactive Highlighted Review + Live Threshold + Markdown / PDF Export ]
```

### Confidence Tiers
To avoid false alarms on formal scholarly prose, PaperCheck Local does **not** flag passages at a `0.50` probability cutoff:

| AI Probability | UI Label | API Status | Interpretation |
| :--- | :--- | :--- | :--- |
| `< 0.70` | **Likely Human** | `low_signal` | Statistical patterns align with typical human academic writing. |
| `0.70 – 0.89` | **Uncertain / Mixed** | `inconclusive` | Formal, repetitive, or lightly edited prose; insufficient signal to flag. |
| `>= 0.90` *(default)* | **Most Likely AI** | `review_recommended` | Strong AI-like statistical patterns worth reviewing before submission. |
| `< 45 words` | **Too Short** | `skipped` | Passage is too short for a reliable transformer classification. |

### Under the Hood: The Detection Model
The backend loads [`desklib/ai-text-detector-academic-v1.01`](https://huggingface.co/desklib/ai-text-detector-academic-v1.01) (MIT License) using a custom `DesklibAIDetectionModel(PreTrainedModel)` wrapper in [backend/app/detector.py](backend/app/detector.py):
- **Backbone:** `microsoft/deberta-v3-large` (24 layers, hidden size `1024`).
- **Pooling:** Attention-mask-weighted mean pooling across `last_hidden_state`.
- **Classifier Head:** Linear projection (`1024 -> 1`) followed by `sigmoid` to output an AI-likelihood probability in `[0, 1]`.

---

## Pre-AI Benchmark Check

Tested locally on Apple Silicon (`mps`) against the pre-AI 2017 landmark paper **Attention Is All You Need** (`arXiv:1706.03762`, included as the built-in demo paper):

| Pipeline Version | Word-Weighted Avg. AI Score | Flagged Words (`>= 0.90`) | Passage Breakdown |
| :--- | :---: | :---: | :--- |
| Naive `get_text` + hard chunks | `49.3%` (`0.4925`) | `9.20%` | `14` Likely Human, `4` Uncertain, `2` Flagged |
| **Layout-aware + overlapping windows** | **`32.5%` (`0.3246`)** | **`8.58%`** | **`16` Likely Human, `0` Uncertain, `2` Flagged** |

Every body section (`1 Introduction` through `6.3 English Constituency Parsing`) scored cleanly as **Likely Human** (`0.0442`–`0.6121`). Only the famous ~160-word `Abstract` and `7 Conclusion`—which are heavily echoed in modern LLM pretraining data—scored above `0.90`.

---

## Project Structure

```text
academic-ai-detector/
├── backend/
│   ├── pyproject.toml              # uv-managed Python 3.11–3.13 dependencies
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, lifespan loader, API routes
│   │   ├── parser.py               # Layout-aware PDF (PyMuPDF), DOCX, TXT extraction
│   │   ├── cleaner.py              # Hyphen repair, normalization & reference stripping
│   │   ├── chunker.py              # Section-aware chunking & overlapping window plan
│   │   ├── detector.py             # Custom Desklib mean-pooling DeBERTa-v3 wrapper
│   │   ├── schemas.py              # Pydantic request/response schemas
│   │   └── report.py               # Markdown pre-submission report generator
│   └── tests/
│       └── test_pipeline.py        # Unit & API tests (mocked model inference)
├── frontend/
│   ├── package.json
│   ├── public/samples/
│   │   └── attention_2017.pdf      # Built-in 2017 demo paper for local testing
│   └── src/
│       ├── app/page.tsx            # Upload / paste dashboard, demo loader, live threshold
│       ├── types/analysis.ts       # Shared TypeScript interfaces
│       └── components/
│           ├── FileDropzone.tsx
│           ├── ScoreSummary.tsx
│           ├── DocumentViewer.tsx
│           └── ExportButton.tsx
├── eval/
│   └── benchmark.py                # Local calibration script (pre-2022 human vs AI)
├── docs/
│   └── dashboard-preview.jpg       # Dashboard screenshot for README
└── project-guide.md                # Architecture and design specification
```

---

## Prerequisites

- **Python 3.11–3.13** and [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`
- **Node.js 20+** and `npm`
- **Memory & Disk:** At least 8 GB RAM (16 GB+ recommended) and ~2.5 GB free disk space for cached model weights
- **Hardware Acceleration:** Automatically selects Apple Silicon (`mps`) or NVIDIA (`cuda`) when available, with clean `cpu` fallback

---

## Local Setup & Installation

### 1. Clone the repository

```bash
git clone https://github.com/aksh10patil/academic-ai-detector.git
cd academic-ai-detector
```

### 2. Start the Backend (FastAPI + PyTorch)

```bash
cd backend
uv venv --python 3.12
source .venv/bin/activate
uv pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

> **First Run Note:** On first startup, Hugging Face downloads `desklib/ai-text-detector-academic-v1.01` (~1.74 GB) into `~/.cache/huggingface`. Every subsequent run starts and runs **100% offline**.

### 3. Start the Frontend (Next.js)

Open a second terminal from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:3000`** in your browser.

---

## API Reference

### `GET /api/health`
Returns server status (`ok` / `degraded`), `model_loaded`, `model_id`, and active compute `device` (`mps`, `cuda`, or `cpu`).

### `POST /api/analyze`
Analyze an uploaded `.pdf`, `.docx`, or `.txt` file (`multipart/form-data`):
- `file`: Document file (`.pdf`, `.docx`, or `.txt`)
- `threshold` *(optional, float, default `0.90`)*: Review cutoff between `0.50` and `0.99`
- `strip_references` *(optional, bool, default `true`)*: Strip `References` / `Bibliography` / `Acknowledgements`

### `POST /api/analyze-text`
Analyze pasted text directly (`application/json`):
```json
{
  "text": "Your academic draft text...",
  "title": "Draft Section",
  "threshold": 0.90,
  "strip_references": true
}
```

---

## Testing & Calibration

Run the backend test suite:

```bash
cd backend
.venv/bin/pytest -v
```

Run a production frontend type-check and build:

```bash
cd frontend
npm run build
```

Calibrate thresholds locally against your own dataset of pre-2022 human papers and AI-generated academic drafts:

```bash
backend/.venv/bin/python eval/benchmark.py \
  --human-dir ./path/to/pre2022_papers \
  --ai-dir ./path/to/ai_drafts \
  --threshold 0.90
```

---

## Known Limitations

- **Not Proof of Authorship:** Statistical classifiers estimate similarity to training distributions; they cannot prove whether a human or an LLM wrote a passage.
- **False Positives Still Occur:** Highly formulaic methods sections, literature reviews, and non-native English writing can still score high occasionally.
- **Does Not Predict Proprietary Detectors:** A low or high score here does not guarantee how closed commercial tools (such as Turnitin or Pangram) will score the same manuscript.
- **Short Texts:** Passages under 45 words cannot be scored reliably and are marked as `skipped`.

---

## License

MIT License — see [LICENSE](LICENSE). The underlying classifier ([`desklib/ai-text-detector-academic-v1.01`](https://huggingface.co/desklib/ai-text-detector-academic-v1.01)) is also released under the MIT License.
