# PaperCheck Local

**A 100% local, privacy-first pre-submission writing check for students and researchers.**

PaperCheck Local runs an academic-tuned open-weight transformer classifier directly on your machine to highlight passages in a draft (`.pdf`, `.docx`, `.txt`) that exhibit strong AI-like statistical patterns—so you can review and refine your work before submitting it to a university or journal.

> **Core Principle:** This tool is a private pre-submission review aid, **not** a plagiarism or misconduct detector. A high score means *"review this passage,"* never *"this passage is proven to be AI-generated."*

---

## Why Local-First?

* **Zero data leaves your machine:** Unpublished manuscripts, theses, and sensitive research drafts are processed in memory on `localhost` and never uploaded to third-party servers.
* **No paywalls or character caps:** Analyze full 20-page papers offline once the model weights are cached.
* **Built for academic prose:** Strips references, headers, and PDF formatting artifacts before scoring, and uses conservative thresholds (`>= 0.90`) to minimize false positives on formal and non-native English writing.

---

## Architecture

```text
[ PDF / DOCX / TXT Upload (Next.js UI @ localhost:3000) ]
                         │
                         ▼
[ FastAPI Local Server (@ localhost:8000) ]
   ├── 1. Parser         (PyMuPDF / python-docx -> raw text)
   ├── 2. Cleaner        (Strip references, headers, ligatures, broken hyphens)
   ├── 3. Chunker        (Sentence-aware 220–300 word windows; skip <45 words)
   ├── 4. Inference      (desklib/ai-text-detector-academic-v1.01 on MPS/CUDA/CPU)
   └── 5. Aggregator     (Word-weighted score + 3-tier confidence labels)
                         │
                         ▼
[ Interactive Highlighted Review + Exportable Markdown/PDF Report ]
```

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Inference Model** | [`desklib/ai-text-detector-academic-v1.01`](https://huggingface.co/desklib/ai-text-detector-academic-v1.01) (`deberta-v3-large`, MIT) |
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, PyTorch, Transformers, `uv` |
| **Document Parsing** | `PyMuPDF` (`fitz`) for PDF, `python-docx` for DOCX |
| **Frontend UI** | Next.js (App Router), TypeScript, Tailwind CSS |

---

## Project Structure

```text
papercheck-local/
├── backend/
│   ├── pyproject.toml          # uv-managed Python dependencies
│   └── app/
│       ├── main.py             # FastAPI app, CORS, lifespan model loader
│       ├── parser.py           # PDF, DOCX, TXT extraction
│       ├── cleaner.py          # Reference stripping & academic text normalization
│       ├── chunker.py          # Sentence-aware 220–300 word chunking
│       ├── detector.py         # Custom Desklib mean-pooling model wrapper
│       ├── schemas.py          # Pydantic request/response models
│       └── report.py           # Markdown report generator
├── frontend/
│   ├── package.json
│   └── src/
│       ├── app/
│       │   └── page.tsx        # Main upload + review dashboard
│       └── components/
│           ├── FileDropzone.tsx
│           ├── DocumentViewer.tsx
│           ├── ScoreSummary.tsx
│           └── ExportButton.tsx
├── eval/
│   └── benchmark.py            # Local sanity-check script (pre-2022 human vs AI)
└── README.md
```

---

## Prerequisites

* **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`
* **Node.js 20+** and `npm` / `pnpm`
* **RAM / Storage:** At least 8 GB RAM (16 GB+ recommended) and ~2.5 GB free disk space for the cached model weights.
* **GPU Acceleration:** Automatically uses Apple Silicon (`mps`) or NVIDIA (`cuda`) if available; falls back cleanly to `cpu`.

---

## Local Setup & Installation

### 1. Clone the repository

```bash
git clone [https://github.com/your-username/papercheck-local.git](https://github.com/your-username/papercheck-local.git)
cd papercheck-local
```

### 2. Start the Backend (FastAPI + Model)

```bash
cd backend
uv venv
source .venv/bin/activate
uv pip install fastapi uvicorn python-multipart pymupdf python-docx torch transformers sentencepiece protobuf pydantic
```

Run the API server:

```bash
uvicorn app.main:app --reload --port 8000
```

> **First Run Note:** On the very first startup, Hugging Face will download `desklib/ai-text-detector-academic-v1.01` (~1.74 GB) into your local cache (`~/.cache/huggingface`). Every subsequent run works **100% offline**.

### 3. Start the Frontend (Next.js)

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:3000`** in your browser.

---

## How Scoring & Chunking Work

### Preprocessing Rules
Academic papers contain structural elements that confuse text classifiers. Before scoring, the pipeline automatically:
1. Rejoins hyphenated words split across PDF line breaks.
2. Normalizes curly quotes, em-dashes, ligatures, and invisible Unicode characters.
3. Truncates text at the `References` / `Bibliography` / `Works Cited` section.
4. Flags blocks shorter than **45 words** as `skipped` rather than forcing an unreliable prediction.

### Confidence Tiers
To avoid false alarms on formal academic writing, PaperCheck Local does **not** flag passages at a `0.50` cutoff:

| Probability | Label | Meaning |
| :--- | :--- | :--- |
| `< 0.70` | **Low Signal** | Patterns align with typical human writing. |
| `0.70 – 0.89` | **Inconclusive** | Formal, repetitive, or lightly edited prose; not enough signal to flag. |
| `>= 0.90` | **Review Recommended** | Strong AI-like statistical patterns worth reviewing before submission. |

The document-level headline metric reports the **percentage of analyzed words** falling into the `Review Recommended` tier (`>= 0.90`), weighted by chunk word count.

---

## API Reference

### `POST /api/analyze`
Upload a document for local analysis.

* **Content-Type:** `multipart/form-data`
* **Form Fields:**
  * `file`: `.pdf`, `.docx`, or `.txt` file
  * `threshold` *(optional, float, default `0.90`)*: Review cutoff between `0.50` and `0.99`
  * `strip_references` *(optional, bool, default `true`)*: Ignore bibliography sections

**Example Response:**
```json
{
  "filename": "draft_v3.pdf",
  "device": "mps",
  "total_words": 3420,
  "analyzed_words": 3180,
  "flagged_word_percentage": 8.4,
  "average_probability": 0.21,
  "chunks": [
    {
      "id": 1,
      "text": "In this study, we investigate...",
      "word_count": 264,
      "ai_probability": 0.124,
      "status": "low_signal"
    },
    {
      "id": 2,
      "text": "Furthermore, the integration of...",
      "word_count": 248,
      "ai_probability": 0.931,
      "status": "review_recommended"
    }
  ]
}
```

### `GET /api/health`
Returns server readiness, active compute device (`mps` / `cuda` / `cpu`), and loaded model ID.

---

## Privacy & Data Handling

* Uploaded files are parsed in memory (or a temporary buffer deleted immediately after parsing).
* No documents, text snippets, or analytics are logged to disk or sent over the internet.
* No user accounts, API keys, or cloud databases are required.

---

## Known Limitations

* **Not proof of authorship:** Statistical classifiers estimate text similarity to training distributions; they cannot prove whether a human or an LLM wrote a passage.
* **False positives can still occur:** Highly formulaic methods sections, literature reviews, and non-native English writing may still score high occasionally.
* **Does not predict institutional detectors:** A clean score here does not guarantee how proprietary systems (such as Turnitin or Pangram) will score the same draft.
* **Short text:** Single sentences or brief abstracts under 45 words cannot be reliably scored.

---

## Verification Checklist (Before Trusting Your Build)

Before relying on the tool for real drafts, run `eval/benchmark.py` locally on:
1. **10 genuinely human-written pre-2022 papers** from your field (target: `< 5%` flagged words at `0.90`).
2. **10 raw AI-generated academic sections** (check recall).
3. **10 human drafts lightly edited for grammar** (verify your threshold isn't over-flagging basic proofreading).

---

## License

MIT License. The underlying model (`desklib/ai-text-detector-academic-v1.01`) is also released under the MIT License; check its Hugging Face model card before redistributing weights.