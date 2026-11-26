"""Custom Desklib mean-pooling DeBERTa-v3-large inference wrapper."""

import threading
import torch
import torch.nn as nn
from transformers import AutoConfig, AutoModel, AutoTokenizer, PreTrainedModel

from .schemas import ChunkStatus

MODEL_ID = "desklib/ai-text-detector-academic-v1.01"


class DesklibAIDetectionModel(PreTrainedModel):
    """Mean-pooling sequence classifier matching desklib/ai-text-detector-academic-v1.01."""

    config_class = AutoConfig

    def __init__(self, config):
        super().__init__(config)
        self.model = AutoModel.from_config(config)
        self.classifier = nn.Linear(config.hidden_size, 1)
        self.post_init()

    def forward(self, input_ids, attention_mask=None, labels=None):
        outputs = self.model(input_ids, attention_mask=attention_mask)
        last_hidden_state = outputs[0]

        if attention_mask is None:
            attention_mask = torch.ones_like(input_ids)

        input_mask_expanded = (
            attention_mask.unsqueeze(-1).expand(last_hidden_state.size()).float()
        )
        sum_embeddings = torch.sum(last_hidden_state * input_mask_expanded, dim=1)
        sum_mask = torch.clamp(input_mask_expanded.sum(dim=1), min=1e-9)
        pooled_output = sum_embeddings / sum_mask

        logits = self.classifier(pooled_output)
        output = {"logits": logits}
        if labels is not None:
            loss_fct = nn.BCEWithLogitsLoss()
            output["loss"] = loss_fct(logits.view(-1), labels.float())
        return output


def get_best_device() -> torch.device:
    """Select Apple Silicon MPS, NVIDIA CUDA, or CPU fallback."""
    if torch.backends.mps.is_available():
        return torch.device("mps")
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


def classify_probability(probability: float, threshold: float = 0.90) -> ChunkStatus:
    """Map raw AI probability to PaperCheck Local's conservative 3-tier labels."""
    if probability >= threshold:
        return "review_recommended"
    if probability >= 0.70:
        return "inconclusive"
    return "low_signal"


class AcademicDetector:
    """Thread-safe local inference engine for Desklib academic AI detector."""

    def __init__(self, model_id: str = MODEL_ID) -> None:
        self.model_id = model_id
        self.device = get_best_device()
        self.tokenizer = None
        self.model: DesklibAIDetectionModel | None = None
        self.load_error: str | None = None
        self._lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self.tokenizer is not None and self.model is not None

    def load(self) -> None:
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            model = DesklibAIDetectionModel.from_pretrained(self.model_id)
            model.to(self.device)
            model.eval()
            self.model = model
            self.load_error = None
        except Exception as exc:  # noqa: BLE001
            self.load_error = str(exc)
            raise

    def predict_probabilities(self, texts: list[str], max_len: int = 768) -> list[float]:
        """Score a list of text chunks and return AI probabilities in [0, 1]."""
        if not self.is_loaded or self.tokenizer is None or self.model is None:
            raise RuntimeError(
                self.load_error or "Model is not loaded yet."
            )
        if not texts:
            return []

        probabilities: list[float] = []
        batch_size = 4
        with self._lock:
            with torch.no_grad():
                for i in range(0, len(texts), batch_size):
                    batch = texts[i : i + batch_size]
                    encoded = self.tokenizer(
                        batch,
                        padding=True,
                        truncation=True,
                        max_length=max_len,
                        return_tensors="pt",
                    )
                    input_ids = encoded["input_ids"].to(self.device)
                    attention_mask = encoded["attention_mask"].to(self.device)
                    outputs = self.model(input_ids=input_ids, attention_mask=attention_mask)
                    probs = torch.sigmoid(outputs["logits"].view(-1)).detach().cpu().tolist()
                    if isinstance(probs, float):
                        probs = [probs]
                    probabilities.extend(round(float(p), 4) for p in probs)
        return probabilities
