"""
Model normalization and family detection for Codex API

Handles model name normalization and prompt selection based on model family.
"""

from typing import Optional, Literal
from .constants import PROMPT_FILES, CACHE_FILES
from .logger import get_logger

logger = get_logger(__name__)

# Type for model family
ModelFamily = Literal[
    "gpt-5.2-codex",
    "codex-max", 
    "codex",
    "gpt-5.2",
    "gpt-5.1"
]


# Model normalization map - all known model variants
MODEL_MAP = {
    # GPT-5.2 Codex variants
    "gpt-5.2-codex": "gpt-5.2-codex",
    "gpt-5.2-codex-low": "gpt-5.2-codex",
    "gpt-5.2-codex-medium": "gpt-5.2-codex",
    "gpt-5.2-codex-high": "gpt-5.2-codex",
    "gpt-5.2-codex-xhigh": "gpt-5.2-codex",
    
    # GPT-5.1 Codex Max variants
    "gpt-5.1-codex-max": "gpt-5.1-codex-max",
    "gpt-5.1-codex-max-low": "gpt-5.1-codex-max",
    "gpt-5.1-codex-max-medium": "gpt-5.1-codex-max",
    "gpt-5.1-codex-max-high": "gpt-5.1-codex-max",
    "gpt-5.1-codex-max-xhigh": "gpt-5.1-codex-max",
    
    # GPT-5.1 Codex Mini variants
    "gpt-5.1-codex-mini": "gpt-5.1-codex-mini",
    "gpt-5.1-codex-mini-low": "gpt-5.1-codex-mini",
    "gpt-5.1-codex-mini-medium": "gpt-5.1-codex-mini",
    "gpt-5.1-codex-mini-high": "gpt-5.1-codex-mini",
    
    # GPT-5.1 Codex variants
    "gpt-5.1-codex": "gpt-5.1-codex",
    "gpt-5.1-codex-low": "gpt-5.1-codex",
    "gpt-5.1-codex-medium": "gpt-5.1-codex",
    "gpt-5.1-codex-high": "gpt-5.1-codex",
    
    # GPT-5.2 general variants
    "gpt-5.2": "gpt-5.2",
    "gpt-5.2-low": "gpt-5.2",
    "gpt-5.2-medium": "gpt-5.2",
    "gpt-5.2-high": "gpt-5.2",
    "gpt-5.2-xhigh": "gpt-5.2",
    
    # GPT-5.1 general variants
    "gpt-5.1": "gpt-5.1",
    "gpt-5.1-low": "gpt-5.1",
    "gpt-5.1-medium": "gpt-5.1",
    "gpt-5.1-high": "gpt-5.1",
    "gpt-5.1-xhigh": "gpt-5.1",
    
    # Legacy GPT-5 Codex variants (mapped to GPT-5.1 Codex)
    "gpt-5-codex": "gpt-5.1-codex",
    "gpt-5-codex-low": "gpt-5.1-codex",
    "gpt-5-codex-medium": "gpt-5.1-codex",
    "gpt-5-codex-high": "gpt-5.1-codex",
    
    # Legacy Codex Mini
    "codex-mini-latest": "codex-mini-latest",
    "gpt-5-codex-mini": "codex-mini-latest",
    
    # Legacy GPT-5 variants (mapped to GPT-5.1)
    "gpt-5": "gpt-5.1",
    "gpt-5-low": "gpt-5.1",
    "gpt-5-medium": "gpt-5.1",
    "gpt-5-high": "gpt-5.1",
    "gpt-5-mini": "gpt-5.1",
    "gpt-5-nano": "gpt-5.1",
}


def normalize_model(model: Optional[str]) -> str:
    """
    Normalize model name to Codex-supported variants.
    
    Uses explicit model map for known models, with fallback pattern matching
    for unknown/custom model names.
    
    Args:
        model: Original model name (e.g., "gpt-5.1-codex-low", "openai/gpt-5-codex")
        
    Returns:
        Normalized model name (e.g., "gpt-5.1-codex")
    """
    if not model:
        return "gpt-5.1"
    
    # Strip provider prefix if present (e.g., "openai/gpt-5-codex" → "gpt-5-codex")
    model_id = model.split("/")[-1] if "/" in model else model
    
    # Try explicit model map first
    if model_id in MODEL_MAP:
        return MODEL_MAP[model_id]
    
    # Fallback: Pattern-based matching for unknown/custom model names
    normalized = model_id.lower()
    
    # Priority order for pattern matching (most specific first):
    # 1. GPT-5.2 Codex (newest codex model)
    if "gpt-5.2-codex" in normalized or "gpt 5.2 codex" in normalized:
        return "gpt-5.2-codex"
    
    # 2. GPT-5.2 (general purpose)
    if "gpt-5.2" in normalized or "gpt 5.2" in normalized:
        return "gpt-5.2"
    
    # 3. GPT-5.1 Codex Max
    if "gpt-5.1-codex-max" in normalized or "gpt 5.1 codex max" in normalized:
        return "gpt-5.1-codex-max"
    
    # 4. GPT-5.1 Codex Mini
    if "gpt-5.1-codex-mini" in normalized or "gpt 5.1 codex mini" in normalized:
        return "gpt-5.1-codex-mini"
    
    # 5. Legacy Codex Mini
    if "codex-mini-latest" in normalized or "gpt-5-codex-mini" in normalized or "gpt 5 codex mini" in normalized:
        return "codex-mini-latest"
    
    # 6. GPT-5.1 Codex
    if "gpt-5.1-codex" in normalized or "gpt 5.1 codex" in normalized:
        return "gpt-5.1-codex"
    
    # 7. GPT-5.1 (general-purpose)
    if "gpt-5.1" in normalized or "gpt 5.1" in normalized:
        return "gpt-5.1"
    
    # 8. GPT-5 Codex family (any variant with "codex")
    if "codex" in normalized:
        return "gpt-5.1-codex"
    
    # 9. GPT-5 family (any variant) - default to 5.1 as 5 is being phased out
    if "gpt-5" in normalized or "gpt 5" in normalized:
        return "gpt-5.1"
    
    # Default fallback - use gpt-5.1 as gpt-5 is being phased out
    return "gpt-5.1"


def get_model_family(normalized_model: str) -> ModelFamily:
    """
    Determine the model family based on the normalized model name.
    
    Args:
        normalized_model: The normalized model name (e.g., "gpt-5.2-codex", "gpt-5.1-codex-max")
        
    Returns:
        The model family for prompt selection
    """
    # Order matters - check more specific patterns first
    if "gpt-5.2-codex" in normalized_model or "gpt 5.2 codex" in normalized_model:
        return "gpt-5.2-codex"
    
    if "codex-max" in normalized_model:
        return "codex-max"
    
    if "codex" in normalized_model or normalized_model.startswith("codex-"):
        return "codex"
    
    if "gpt-5.2" in normalized_model:
        return "gpt-5.2"
    
    return "gpt-5.1"


def get_prompt_file(model_family: ModelFamily) -> str:
    """
    Get the prompt file name for a model family.
    
    Args:
        model_family: The model family
        
    Returns:
        Prompt file name
    """
    return PROMPT_FILES.get(model_family, PROMPT_FILES["gpt-5.1"])


def get_cache_file(model_family: ModelFamily) -> str:
    """
    Get the cache file name for a model family.
    
    Args:
        model_family: The model family
        
    Returns:
        Cache file name
    """
    return CACHE_FILES.get(model_family, CACHE_FILES["gpt-5.1"])


def is_codex_mini(model: str) -> bool:
    """
    Check if model is a Codex Mini variant.
    
    Args:
        model: Model name (normalized or not)
        
    Returns:
        True if model is Codex Mini
    """
    normalized = model.lower()
    return (
        "codex-mini" in normalized or 
        "codex mini" in normalized or 
        "codex_mini" in normalized or
        "codex-mini-latest" in normalized
    )


def is_codex_max(model: str) -> bool:
    """
    Check if model is a Codex Max variant.
    
    Args:
        model: Model name (normalized or not)
        
    Returns:
        True if model is Codex Max
    """
    normalized = model.lower()
    return "codex-max" in normalized or "codex max" in normalized


def is_gpt52_codex(model: str) -> bool:
    """
    Check if model is GPT-5.2 Codex.
    
    Args:
        model: Model name (normalized or not)
        
    Returns:
        True if model is GPT-5.2 Codex
    """
    normalized = model.lower()
    return "gpt-5.2-codex" in normalized or "gpt 5.2 codex" in normalized


def supports_xhigh(model: str) -> bool:
    """
    Check if model supports xhigh reasoning effort.
    
    GPT-5.2, GPT-5.2 Codex, and Codex Max support xhigh.
    
    Args:
        model: Model name (normalized or not)
        
    Returns:
        True if model supports xhigh
    """
    normalized = normalize_model(model)
    family = get_model_family(normalized)
    return family in ("gpt-5.2", "gpt-5.2-codex", "codex-max")


def supports_none_reasoning(model: str) -> bool:
    """
    Check if model supports "none" reasoning effort.
    
    GPT-5.1 and GPT-5.2 general purpose support "none".
    Codex models (including GPT-5.2 Codex) do NOT support "none".
    
    Args:
        model: Model name (normalized or not)
        
    Returns:
        True if model supports "none" reasoning
    """
    normalized = normalize_model(model)
    family = get_model_family(normalized)
    return family in ("gpt-5.2", "gpt-5.1")
