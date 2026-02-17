"""
Logging utilities for openai-codex-auth library
"""

import logging
import os
import sys
from typing import Optional

# Environment variable to enable debug logging
DEBUG_ENV_VAR = "ENABLE_CODEX_DEBUG"


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for the given module name.
    
    Args:
        name: Module name (typically __name__)
        
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    # Only configure if not already configured
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter(
            '[%(name)s] %(levelname)s: %(message)s'
        ))
        logger.addHandler(handler)
        
        # Set level based on environment variable
        if os.environ.get(DEBUG_ENV_VAR, "0") == "1":
            logger.setLevel(logging.DEBUG)
        else:
            logger.setLevel(logging.INFO)
    
    return logger


def set_debug_enabled(enabled: bool) -> None:
    """
    Enable or disable debug logging globally.
    
    Args:
        enabled: Whether to enable debug logging
    """
    os.environ[DEBUG_ENV_VAR] = "1" if enabled else "0"
    
    # Update all existing loggers
    for name in logging.root.manager.loggerDict:
        if name.startswith("openai_codex_auth"):
            logger = logging.getLogger(name)
            logger.setLevel(logging.DEBUG if enabled else logging.INFO)
