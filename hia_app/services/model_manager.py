"""
Model Manager — Multi-Provider Failover & Tier Cascade Engine
============================================================

This module implements an Object-Oriented multi-model strategy for AI inference.
It cascades through primary, secondary, tertiary, and fallback AI providers
(Groq Cloud LPU & OpenAI API) to guarantee high availability and resilience.

OOP Principles Demonstrated:
- Abstraction: ModelTier enum encapsulates model name strings into logical tiers.
- Encapsulation: ModelManager encapsulates API setup, failover logic, and exponential retry.
- Polymorphism: Standardized JSON dictionary interface returned regardless of underlying model provider.
"""

import groq
import openai
import logging
import time
from enum import Enum
from django.conf import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# OOP Abstraction: Model Tier Enumeration
# ---------------------------------------------------------------------------
class ModelTier(Enum):
    """Logical model tiers representing priority levels in the failover cascade."""
    PRIMARY = "primary"      # High-speed Llama-3.3-70B on Groq LPU
    SECONDARY = "secondary"  # Reliable OpenAI GPT-4o-mini
    TERTIARY = "tertiary"    # Lightweight Llama-3.1-8B on Groq
    FALLBACK = "fallback"    # Flagship OpenAI GPT-4o safety net


# ---------------------------------------------------------------------------
# OOP Encapsulation: Model Manager Class
# ---------------------------------------------------------------------------
class ModelManager:
    """Manages AI model dispatching, provider API calls, and automatic retries/failover."""

    MODEL_CONFIG = {
        # Tier 1: Groq Llama-3.3-70B (Primary inference model)
        ModelTier.PRIMARY: {
            "model": "llama-3.3-70b-versatile",
            "provider": "groq",
            "max_tokens": 2000,
            "temperature": 0.7,
        },
        # Tier 2: OpenAI GPT-4o-mini (First failover tier)
        ModelTier.SECONDARY: {
            "model": "gpt-4o-mini",
            "provider": "openai",
            "max_tokens": 2000,
            "temperature": 0.7,
        },
        # Tier 3: Groq Llama-3.1-8B Instant (Ultra-fast tier)
        ModelTier.TERTIARY: {
            "model": "llama-3.1-8b-instant",
            "provider": "groq",
            "max_tokens": 2000,
            "temperature": 0.7,
        },
        # Tier 4: OpenAI GPT-4o (Final safety net for complex queries)
        ModelTier.FALLBACK: {
            "model": "gpt-4o",
            "provider": "openai",
            "max_tokens": 2000,
            "temperature": 0.7,
        },
    }

    def __init__(self):
        """Initialize API client connections for Groq and OpenAI using environment settings."""
        self.groq_client = groq.Groq(api_key=settings.GROQ_API_KEY)
        self.openai_client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)

    def generate_analysis(self, data: str, system_prompt: str, retry_count: int = 0) -> dict:
        """Generate medical report analysis by attempting tiers sequentially.

        Recursively attempts model tiers upon error until successful or retries exceeded.

        Args:
            data (str): Report context and patient demographics.
            system_prompt (str): Clinical specialist prompt instructions.
            retry_count (int): Internal counter tracking current attempt index.

        Returns:
            dict: {
                "success": bool,
                "content": str,
                "model_used": str
            }
        """
        if retry_count > 3:
            logger.error("All AI model tiers failed after maximum retries.")
            return {"success": False, "error": "All AI model tiers failed after multiple retries."}

        tiers = [ModelTier.PRIMARY, ModelTier.SECONDARY, ModelTier.TERTIARY, ModelTier.FALLBACK]
        tier = tiers[min(retry_count, 3)]
        config = self.MODEL_CONFIG[tier]
        model = config["model"]
        provider = config.get("provider", "groq")

        try:
            logger.info(f"ModelManager: Attempting tier {tier.value} -> Model: {model} ({provider})")

            if provider == "openai":
                response = self.openai_client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": str(data)},
                    ],
                    temperature=config["temperature"],
                    max_tokens=config["max_tokens"],
                )
                content = response.choices[0].message.content
            else:
                # Groq Cloud API
                completion = self.groq_client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": str(data)},
                    ],
                    temperature=config["temperature"],
                    max_tokens=config["max_tokens"],
                )
                content = completion.choices[0].message.content

            return {
                "success": True,
                "content": content,
                "model_used": model,
            }
        except Exception as e:
            logger.warning(f"ModelManager Warning: Tier model {model} failed with error: {e}")
            if "rate limit" in str(e).lower():
                time.sleep(2)
            # Automatic recursive failover to next model tier
            return self.generate_analysis(data, system_prompt, retry_count + 1)
