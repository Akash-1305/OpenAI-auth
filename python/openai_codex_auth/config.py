"""
Configuration management for openai-codex-auth library
"""

import json
import os
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List

from .types import ConfigOptions, ReasoningEffort, ReasoningSummary, TextVerbosity
from .logger import get_logger

logger = get_logger(__name__)

# Default config file path
DEFAULT_CONFIG_PATH = "~/.opencode/openai-codex-auth-config.json"


class Config:
    """
    Configuration for the Codex client.
    
    Handles loading configuration from file and merging with defaults.
    """
    
    def __init__(
        self,
        reasoning_effort: Optional[ReasoningEffort | str] = None,
        reasoning_summary: Optional[ReasoningSummary | str] = None,
        text_verbosity: Optional[TextVerbosity | str] = None,
        include: Optional[List[str]] = None,
        codex_mode: bool = True,
        model_options: Optional[Dict[str, ConfigOptions]] = None,
    ):
        """
        Initialize Config with optional string or enum values.
        
        Args:
            reasoning_effort: Reasoning effort level (string or enum)
            reasoning_summary: Reasoning summary mode (string or enum)
            text_verbosity: Text verbosity level (string or enum)
            include: Include fields for stateless operation
            codex_mode: Use bridge prompt instead of tool remap
            model_options: Model-specific options
        """
        # Convert string values to enums
        if reasoning_effort is not None:
            if isinstance(reasoning_effort, str):
                try:
                    self.reasoning_effort = ReasoningEffort(reasoning_effort.lower())
                except ValueError:
                    self.reasoning_effort = ReasoningEffort.MEDIUM
            else:
                self.reasoning_effort = reasoning_effort
        else:
            self.reasoning_effort = ReasoningEffort.MEDIUM
        
        if reasoning_summary is not None:
            if isinstance(reasoning_summary, str):
                try:
                    self.reasoning_summary = ReasoningSummary(reasoning_summary.lower())
                except ValueError:
                    self.reasoning_summary = ReasoningSummary.AUTO
            else:
                self.reasoning_summary = reasoning_summary
        else:
            self.reasoning_summary = ReasoningSummary.AUTO
        
        if text_verbosity is not None:
            if isinstance(text_verbosity, str):
                try:
                    self.text_verbosity = TextVerbosity(text_verbosity.lower())
                except ValueError:
                    self.text_verbosity = TextVerbosity.MEDIUM
            else:
                self.text_verbosity = text_verbosity
        else:
            self.text_verbosity = TextVerbosity.MEDIUM
        
        self.include = include or ["reasoning.encrypted_content"]
        self.codex_mode = codex_mode
        self.model_options = model_options or {}
    
    @classmethod
    def from_file(cls, path: Optional[str] = None) -> "Config":
        """
        Load configuration from file.
        
        Args:
            path: Path to config file (default: ~/.opencode/openai-codex-auth-config.json)
            
        Returns:
            Config instance
        """
        config_path = os.path.expanduser(path or DEFAULT_CONFIG_PATH)
        
        if not os.path.exists(config_path):
            logger.debug(f"Config file not found at {config_path}, using defaults")
            return cls()
        
        try:
            with open(config_path, 'r') as f:
                data = json.load(f)
            
            return cls.from_dict(data)
        except Exception as e:
            logger.warning(f"Failed to load config from {config_path}: {e}")
            return cls()
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Config":
        """
        Create Config from dictionary.
        
        Args:
            data: Configuration dictionary
            
        Returns:
            Config instance
        """
        # Parse reasoning effort
        effort_str = data.get("reasoningEffort", "medium")
        try:
            reasoning_effort = ReasoningEffort(effort_str.lower())
        except ValueError:
            reasoning_effort = ReasoningEffort.MEDIUM
        
        # Parse reasoning summary
        summary_str = data.get("reasoningSummary", "auto")
        try:
            reasoning_summary = ReasoningSummary(summary_str.lower())
        except ValueError:
            reasoning_summary = ReasoningSummary.AUTO
        
        # Parse text verbosity
        verbosity_str = data.get("textVerbosity", "medium")
        try:
            text_verbosity = TextVerbosity(verbosity_str.lower())
        except ValueError:
            text_verbosity = TextVerbosity.MEDIUM
        
        # Parse include
        include = data.get("include", ["reasoning.encrypted_content"])
        if isinstance(include, str):
            include = [include]
        
        # Parse codex mode
        codex_mode = data.get("codexMode", True)
        
        # Parse model-specific options
        model_options = {}
        for model_name, model_data in data.get("models", {}).items():
            if isinstance(model_data, dict) and "options" in model_data:
                opts = model_data["options"]
                model_options[model_name] = ConfigOptions(
                    reasoning_effort=ReasoningEffort(opts.get("reasoningEffort", "").lower()) if opts.get("reasoningEffort") else None,
                    reasoning_summary=ReasoningSummary(opts.get("reasoningSummary", "").lower()) if opts.get("reasoningSummary") else None,
                    text_verbosity=TextVerbosity(opts.get("textVerbosity", "").lower()) if opts.get("textVerbosity") else None,
                    include=opts.get("include"),
                )
        
        return cls(
            reasoning_effort=reasoning_effort,
            reasoning_summary=reasoning_summary,
            text_verbosity=text_verbosity,
            include=include,
            codex_mode=codex_mode,
            model_options=model_options,
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert Config to dictionary.
        
        Returns:
            Configuration dictionary
        """
        return {
            "reasoningEffort": self.reasoning_effort.value,
            "reasoningSummary": self.reasoning_summary.value,
            "textVerbosity": self.text_verbosity.value,
            "include": self.include,
            "codexMode": self.codex_mode,
            "models": {
                name: {"options": {
                    "reasoningEffort": opts.reasoning_effort.value if opts.reasoning_effort else None,
                    "reasoningSummary": opts.reasoning_summary.value if opts.reasoning_summary else None,
                    "textVerbosity": opts.text_verbosity.value if opts.text_verbosity else None,
                    "include": opts.include,
                }}
                for name, opts in self.model_options.items()
            },
        }
    
    def save(self, path: Optional[str] = None) -> None:
        """
        Save configuration to file.
        
        Args:
            path: Path to config file (default: ~/.opencode/openai-codex-auth-config.json)
        """
        config_path = os.path.expanduser(path or DEFAULT_CONFIG_PATH)
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(config_path), exist_ok=True)
        
        with open(config_path, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
        
        logger.debug(f"Saved config to {config_path}")
    
    def get_model_config(self, model_name: str) -> ConfigOptions:
        """
        Get configuration for a specific model.
        
        Merges global options with model-specific options (model-specific takes precedence).
        
        Args:
            model_name: Model name
            
        Returns:
            ConfigOptions for the model
        """
        model_opts = self.model_options.get(model_name)
        
        return ConfigOptions(
            reasoning_effort=model_opts.reasoning_effort if model_opts and model_opts.reasoning_effort else self.reasoning_effort,
            reasoning_summary=model_opts.reasoning_summary if model_opts and model_opts.reasoning_summary else self.reasoning_summary,
            text_verbosity=model_opts.text_verbosity if model_opts and model_opts.text_verbosity else self.text_verbosity,
            include=model_opts.include if model_opts and model_opts.include else self.include,
        )


def get_reasoning_config(
    model: str,
    config: Config,
    requested_effort: Optional[str] = None,
    requested_summary: Optional[str] = None,
) -> Dict[str, str]:
    """
    Get reasoning configuration for a model.
    
    Applies model-specific rules and normalizes effort values.
    
    Args:
        model: Model name (will be normalized)
        config: Configuration instance
        requested_effort: User-requested effort (overrides config)
        requested_summary: User-requested summary (overrides config)
        
    Returns:
        Dictionary with 'effort' and 'summary' keys
    """
    from .models import (
        normalize_model, 
        is_codex_mini, 
        is_codex_max,
        is_gpt52_codex,
        supports_xhigh,
        supports_none_reasoning,
    )
    
    normalized = normalize_model(model)
    model_config = config.get_model_config(model)
    
    # Determine default effort based on model type
    if is_codex_mini(normalized):
        default_effort = ReasoningEffort.MEDIUM
    elif is_codex_max(normalized) or is_gpt52_codex(normalized):
        default_effort = ReasoningEffort.HIGH
    else:
        default_effort = ReasoningEffort.MEDIUM
    
    # Get effort from request, config, or default
    effort = requested_effort or (model_config.reasoning_effort.value if model_config.reasoning_effort else default_effort.value)
    
    # Normalize effort for Codex Mini
    if is_codex_mini(normalized):
        if effort in ("minimal", "low", "none"):
            effort = "medium"
        if effort == "xhigh":
            effort = "high"
        if effort not in ("high", "medium"):
            effort = "medium"
    
    # For models that don't support xhigh, downgrade to high
    if not supports_xhigh(normalized) and effort == "xhigh":
        effort = "high"
    
    # For models that don't support "none", upgrade to "low"
    if not supports_none_reasoning(normalized) and effort == "none":
        effort = "low"
    
    # Normalize "minimal" to "low" for all non-mini models
    if effort == "minimal" and not is_codex_mini(normalized):
        effort = "low"
    
    # Get summary
    summary = requested_summary or (model_config.reasoning_summary.value if model_config.reasoning_summary else "auto")
    
    return {"effort": effort, "summary": summary}


def get_text_verbosity_config(
    model: str,
    config: Config,
    requested_verbosity: Optional[str] = None,
) -> str:
    """
    Get text verbosity configuration for a model.
    
    Normalizes verbosity values based on model support.
    
    Args:
        model: Model name (will be normalized)
        config: Configuration instance
        requested_verbosity: User-requested verbosity (overrides config)
        
    Returns:
        Text verbosity string
    """
    from .models import normalize_model, is_codex_mini
    
    normalized = normalize_model(model)
    model_config = config.get_model_config(model)
    
    # Get verbosity from request or config
    verbosity = requested_verbosity or (model_config.text_verbosity.value if model_config.text_verbosity else "medium")
    
    # Codex models (gpt-5.1-codex, gpt-5.2-codex, codex-max) only support "medium"
    # Only codex-mini supports different verbosity levels
    if not is_codex_mini(normalized):
        # For non-mini codex models, force "medium"
        if normalized.startswith("gpt-5.1-codex") or normalized.startswith("gpt-5.2-codex"):
            verbosity = "medium"
    
    return verbosity