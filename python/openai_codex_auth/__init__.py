"""
OpenAI ChatGPT (Codex) OAuth Authentication Library for Python

This library enables Python applications to use OpenAI's Codex backend 
via ChatGPT Plus/Pro OAuth authentication, allowing users to leverage 
their ChatGPT subscription instead of OpenAI Platform API credits.

COMPLIANCE NOTICE:
This library uses OpenAI's official OAuth authentication flow (the same method
used by OpenAI's official Codex CLI at https://github.com/openai/codex).

INTENDED USE: Personal development and coding assistance with your own
ChatGPT Plus/Pro subscription.

NOT INTENDED FOR: Commercial resale, multi-user services, high-volume
automated extraction, or any use that violates OpenAI's Terms of Service.

Users are responsible for ensuring their usage complies with:
- OpenAI Terms of Use: https://openai.com/policies/terms-of-use/
- OpenAI Usage Policies: https://openai.com/policies/usage-policies/

For production applications, use the OpenAI Platform API: https://platform.openai.com/
"""

__version__ = "0.1.0"
__author__ = "numman-ali"

from .client import CodexClient
from .auth import OAuthManager, TokenInfo
from .config import Config, ConfigOptions
from .models import normalize_model, get_model_family

__all__ = [
    "CodexClient",
    "OAuthManager", 
    "TokenInfo",
    "Config",
    "ConfigOptions",
    "normalize_model",
    "get_model_family",
]
