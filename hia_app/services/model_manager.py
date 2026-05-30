"""Model Manager — Groq multi-model cascade with automatic fallback."""
import groq
import logging
import time
from enum import Enum
from django.conf import settings

logger = logging.getLogger(__name__)


class ModelTier(Enum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
    TERTIARY = "tertiary"
    FALLBACK = "fallback"


class ModelManager:
    MODEL_CONFIG = {
        ModelTier.PRIMARY: {
            "model": "llama-3.3-70b-versatile",
            "max_tokens": 2000, "temperature": 0.7,
        },
        ModelTier.SECONDARY: {
            "model": "llama-3.1-70b-versatile",            "max_tokens": 2000, "temperature": 0.7,
        },
        ModelTier.TERTIARY: {
            "model": "llama-3.1-8b-instant",
            "max_tokens": 2000, "temperature": 0.7,
        },
        ModelTier.FALLBACK: {
            "model": "llama3-70b-8192",
            "max_tokens": 2000, "temperature": 0.7,
        },
    }

    def __init__(self):
        self.client = groq.Groq(api_key=settings.GROQ_API_KEY)

    def generate_analysis(self, data, system_prompt, retry_count=0):
        if retry_count > 3:
            return {"success": False, "error": "All models failed after multiple retries"}

        tiers = [ModelTier.PRIMARY, ModelTier.SECONDARY, ModelTier.TERTIARY, ModelTier.FALLBACK]
        tier = tiers[min(retry_count, 3)]
        config = self.MODEL_CONFIG[tier]
        model = config["model"]

        try:
            logger.info(f"Trying model: {model}")
            completion = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": str(data)},
                ],
                temperature=config["temperature"],
                max_tokens=config["max_tokens"],
            )
            return {
                "success": True,
                "content": completion.choices[0].message.content,
                "model_used": model,
            }
        except Exception as e:
            logger.warning(f"Model {model} failed: {e}")
            if "rate limit" in str(e).lower():
                time.sleep(2)
            return self.generate_analysis(data, system_prompt, retry_count + 1)
