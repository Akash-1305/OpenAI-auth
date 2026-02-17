"""
Constants used throughout the library
Centralized for easy maintenance and configuration
"""

# Plugin identifier for logging and error messages
PLUGIN_NAME = "openai-codex-python"

# Base URL for ChatGPT backend API
CODEX_BASE_URL = "https://chatgpt.com/backend-api"

# OAuth constants (from openai/codex)
CLIENT_ID = "app_EMoamEEZ73f0CkXaXp7hrann"
AUTHORIZE_URL = "https://auth.openai.com/oauth/authorize"
TOKEN_URL = "https://auth.openai.com/oauth/token"
REDIRECT_URI = "http://localhost:1455/auth/callback"
SCOPE = "openid profile email offline_access"

# HTTP Status Codes
HTTP_STATUS = {
    "OK": 200,
    "UNAUTHORIZED": 401,
    "NOT_FOUND": 404,
    "TOO_MANY_REQUESTS": 429,
}

# OpenAI-specific headers
OPENAI_HEADERS = {
    "BETA": "OpenAI-Beta",
    "ACCOUNT_ID": "chatgpt-account-id",
    "ORIGINATOR": "originator",
    "SESSION_ID": "session_id",
    "CONVERSATION_ID": "conversation_id",
}

# OpenAI-specific header values
OPENAI_HEADER_VALUES = {
    "BETA_RESPONSES": "responses=experimental",
    "ORIGINATOR_CODEX": "codex_cli_rs",
}

# URL path segments
URL_PATHS = {
    "RESPONSES": "/responses",
    "CODEX_RESPONSES": "/codex/responses",
}

# JWT claim path for ChatGPT account ID
JWT_CLAIM_PATH = "https://api.openai.com/auth"

# Error messages
ERROR_MESSAGES = {
    "NO_ACCOUNT_ID": "Failed to extract accountId from token",
    "TOKEN_REFRESH_FAILED": "Failed to refresh token, authentication required",
    "REQUEST_PARSE_ERROR": "Error parsing request",
    "NOT_AUTHENTICATED": "Not authenticated. Please run authenticate() first.",
    "AUTHENTICATION_FAILED": "Authentication failed",
}

# OAuth authorization labels
AUTH_LABELS = {
    "OAUTH": "ChatGPT Plus/Pro (Codex Subscription)",
    "OAUTH_MANUAL": "ChatGPT Plus/Pro (Manual URL Paste)",
    "INSTRUCTIONS": "A browser window should open. If it doesn't, copy the URL and open it manually.",
    "INSTRUCTIONS_MANUAL": "After logging in, copy the full redirect URL and paste it here.",
}

# GitHub URLs for Codex instructions
GITHUB_API_RELEASES = "https://api.github.com/repos/openai/codex/releases/latest"
GITHUB_HTML_RELEASES = "https://github.com/openai/codex/releases/latest"

# Prompt file mapping for each model family
PROMPT_FILES = {
    "gpt-5.2-codex": "gpt-5.2-codex_prompt.md",
    "codex-max": "gpt-5.1-codex-max_prompt.md",
    "codex": "gpt_5_codex_prompt.md",
    "gpt-5.2": "gpt_5_2_prompt.md",
    "gpt-5.1": "gpt_5_1_prompt.md",
}

# Cache file mapping for each model family
CACHE_FILES = {
    "gpt-5.2-codex": "gpt-5.2-codex-instructions.md",
    "codex-max": "codex-max-instructions.md",
    "codex": "codex-instructions.md",
    "gpt-5.2": "gpt-5.2-instructions.md",
    "gpt-5.1": "gpt-5.1-instructions.md",
}
