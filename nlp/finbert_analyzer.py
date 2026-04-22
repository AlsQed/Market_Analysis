
"""
FinBERT sentiment analysis module.
Supports local-first model loading and long-text chunking.
"""
import os

from transformers import AutoTokenizer, AutoModelForSequenceClassification
from transformers import pipeline
import torch
from config import FINBERT_MODEL, FINBERT_LOCAL_MODEL_DIR, FINBERT_LOCAL_ONLY

_MODEL_NAME = FINBERT_MODEL


class FinBertAnalyzer:
	def __init__(self, model_name=_MODEL_NAME, device=None, local_files_only=None):
		model_ref, force_local = self._resolve_model_reference(model_name)
		if local_files_only is None:
			local_files_only = FINBERT_LOCAL_ONLY or force_local

		self.tokenizer = AutoTokenizer.from_pretrained(
			model_ref,
			local_files_only=local_files_only,
		)
		self.model = AutoModelForSequenceClassification.from_pretrained(
			model_ref,
			local_files_only=local_files_only,
		)
		if device is None:
			self.device = 0 if torch.cuda.is_available() else -1
		else:
			self.device = device
		self.nlp = pipeline(
			"sentiment-analysis",
			model=self.model,
			tokenizer=self.tokenizer,
			device=self.device,
			truncation=True,
			max_length=512,
		)

	@staticmethod
	def _resolve_model_reference(default_model_name: str) -> tuple[str, bool]:
		local_dir = FINBERT_LOCAL_MODEL_DIR.strip()
		if local_dir:
			if os.path.isdir(local_dir):
				return local_dir, True
			if FINBERT_LOCAL_ONLY:
				raise FileNotFoundError(
					f"FINBERT_LOCAL_MODEL_DIR does not exist: {local_dir}"
				)
		return default_model_name, False

	def analyze(self, text):
		"""
		Analyze a short text (<=512 tokens). Returns label and confidence score.
		"""
		if not text or not text.strip():
			return {"label": "neutral", "score": 0.0}
		result = self.nlp(text[:2000])  # rough char limit to avoid tokenizer blow-up
		label = result[0]["label"].lower()
		score = float(result[0]["score"])
		return {"label": label, "score": score}

	def analyze_long_text(self, text, max_chunk_words=400):
		"""
		Split long text into chunks, analyze each, and return a weighted-average result.
		"""
		if not text or not text.strip():
			return {"label": "neutral", "score": 0.0}

		words = text.split()
		if len(words) <= max_chunk_words:
			return self.analyze(text)

		chunks = []
		for i in range(0, len(words), max_chunk_words):
			chunks.append(" ".join(words[i:i + max_chunk_words]))

		label_scores = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
		for chunk in chunks:
			r = self.analyze(chunk)
			label_scores[r["label"]] += r["score"]

		total = sum(label_scores.values())
		if total == 0:
			return {"label": "neutral", "score": 0.0}

		best_label = max(label_scores, key=label_scores.get)
		return {"label": best_label, "score": round(label_scores[best_label] / total, 4)}


if __name__ == "__main__":
    analyzer = FinBertAnalyzer()
    sample = "The company's profit increased significantly."
    print(analyzer.analyze(sample))

