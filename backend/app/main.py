"""FastAPI application for PaperCheck Local."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .chunker import aggregate_chunk_probabilities, build_scoring_plan
from .cleaner import clean_document
from .detector import AcademicDetector, MODEL_ID, classify_probability
from .parser import parse_document
from .report import generate_markdown_report
from .schemas import AnalyzeResponse, AnalyzeTextRequest, ChunkResult, HealthResponse

logger = logging.getLogger("papercheck")
detector = AcademicDetector()


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        logger.info("Loading %s on device %s...", MODEL_ID, detector.device)
        detector.load()
        logger.info("Model loaded successfully on %s.", detector.device)
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to load model on startup: %s", exc)
    yield


app = FastAPI(
    title="PaperCheck Local API",
    version="0.2.0",
    description="100% local, privacy-first academic writing pre-submission check.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _score_raw_text(
    raw_text: str,
    filename: str,
    threshold: float,
    strip_references: bool,
) -> AnalyzeResponse:
    cleaned_text, refs_stripped = clean_document(
        raw_text, strip_references=strip_references
    )
    plan = build_scoring_plan(cleaned_text)
    if not plan.chunks:
        raise HTTPException(
            status_code=400,
            detail="No analyzable text remained after preprocessing.",
        )

    window_probs = detector.predict_probabilities([w.text for w in plan.windows])
    prob_by_id = aggregate_chunk_probabilities(plan, window_probs)

    chunk_results: list[ChunkResult] = []
    total_words = 0
    analyzed_words = 0
    flagged_words = 0
    weighted_prob_sum = 0.0

    for chunk in plan.chunks:
        total_words += chunk.word_count
        if chunk.is_skipped:
            chunk_results.append(
                ChunkResult(
                    id=chunk.id,
                    text=chunk.text,
                    word_count=chunk.word_count,
                    ai_probability=None,
                    status="skipped",
                    section=chunk.section,
                )
            )
            continue

        prob = prob_by_id[chunk.id]
        status = classify_probability(prob, threshold=threshold)
        analyzed_words += chunk.word_count
        weighted_prob_sum += prob * chunk.word_count
        if status == "review_recommended":
            flagged_words += chunk.word_count

        chunk_results.append(
            ChunkResult(
                id=chunk.id,
                text=chunk.text,
                word_count=chunk.word_count,
                ai_probability=prob,
                status=status,
                section=chunk.section,
            )
        )

    flagged_pct = (
        round((flagged_words / analyzed_words) * 100, 1)
        if analyzed_words > 0
        else 0.0
    )
    avg_prob = (
        round(weighted_prob_sum / analyzed_words, 4)
        if analyzed_words > 0
        else 0.0
    )

    response = AnalyzeResponse(
        filename=filename,
        device=str(detector.device),
        total_words=total_words,
        analyzed_words=analyzed_words,
        flagged_word_percentage=flagged_pct,
        average_probability=avg_prob,
        threshold=round(threshold, 2),
        references_stripped=refs_stripped,
        chunks=chunk_results,
    )
    response.markdown_report = generate_markdown_report(response)
    return response


@app.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok" if detector.is_loaded else "degraded",
        model_loaded=detector.is_loaded,
        model_id=detector.model_id,
        device=str(detector.device),
        error=detector.load_error,
    )


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_document(
    file: UploadFile = File(...),
    threshold: float = Form(0.90),
    strip_references: bool = Form(True),
) -> AnalyzeResponse:
    if not (0.50 <= threshold <= 0.99):
        raise HTTPException(
            status_code=422,
            detail="threshold must be between 0.50 and 0.99.",
        )

    if not detector.is_loaded:
        raise HTTPException(
            status_code=503,
            detail=detector.load_error or "Model is still loading or unavailable.",
        )

    filename = file.filename or "document.txt"
    file_bytes = await file.read()

    try:
        raw_text = parse_document(file_bytes, filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _score_raw_text(
        raw_text=raw_text,
        filename=filename,
        threshold=threshold,
        strip_references=strip_references,
    )


@app.post("/api/analyze-text", response_model=AnalyzeResponse)
async def analyze_text(payload: AnalyzeTextRequest) -> AnalyzeResponse:
    if not detector.is_loaded:
        raise HTTPException(
            status_code=503,
            detail=detector.load_error or "Model is still loading or unavailable.",
        )

    return _score_raw_text(
        raw_text=payload.text,
        filename=payload.title.strip() or "Pasted Excerpt",
        threshold=payload.threshold,
        strip_references=payload.strip_references,
    )
