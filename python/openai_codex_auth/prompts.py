"""
Codex instructions fetching and caching from GitHub

Fetches model-specific system prompts from the OpenAI Codex CLI repository.
"""

import json
import os
import time
from typing import Optional
from pathlib import Path

import requests

from .constants import (
    GITHUB_API_RELEASES,
    GITHUB_HTML_RELEASES,
    PROMPT_FILES,
    CACHE_FILES,
)
from .models import ModelFamily, get_model_family, get_prompt_file, get_cache_file
from .types import CacheMetadata
from .logger import get_logger

logger = get_logger(__name__)

# Cache directory
CACHE_DIR = Path.home() / ".opencode" / "cache"


def _read_text_file(path: Path) -> str:
    """Read text file with UTF-8 encoding."""
    return path.read_text(encoding='utf-8')


def _write_text_file(path: Path, content: str) -> None:
    """Write text file with UTF-8 encoding."""
    path.write_text(content, encoding='utf-8')

# Cache TTL in milliseconds (15 minutes)
CACHE_TTL_MS = 15 * 60 * 1000


def get_latest_release_tag() -> str:
    """
    Get the latest release tag from GitHub.
    
    Returns:
        Release tag name (e.g., "rust-v0.43.0")
        
    Raises:
        RuntimeError: If unable to determine release tag
    """
    # Try API first
    try:
        response = requests.get(GITHUB_API_RELEASES, timeout=10)
        if response.ok:
            data = response.json()
            if "tag_name" in data:
                return data["tag_name"]
    except Exception as e:
        logger.debug(f"GitHub API request failed: {e}")
    
    # Fallback to HTML parsing
    try:
        response = requests.get(GITHUB_HTML_RELEASES, timeout=10)
        if not response.ok:
            raise RuntimeError(f"Failed to fetch latest release: {response.status_code}")
        
        # Check if we were redirected to a specific tag URL
        if response.url:
            parts = response.url.split("/tag/")
            if len(parts) > 1:
                tag = parts[1]
                if "/" not in tag:
                    return tag
        
        # Parse HTML for tag
        import re
        match = re.search(r'/openai/codex/releases/tag/([^"]+)', response.text)
        if match:
            return match.group(1)
    except Exception as e:
        logger.debug(f"GitHub HTML request failed: {e}")
    
    raise RuntimeError("Failed to determine latest release tag from GitHub")


def get_codex_instructions(
    model: str = "gpt-5.1-codex",
    cache_dir: Optional[Path] = None
) -> str:
    """
    Fetch Codex instructions from GitHub with ETag-based caching.
    
    Uses HTTP conditional requests to efficiently check for updates.
    Always fetches from the latest release tag, not main branch.
    
    Rate limit protection: Only checks GitHub if cache is older than 15 minutes.
    
    Args:
        model: Model name (will be normalized to determine prompt file)
        cache_dir: Cache directory (default: ~/.opencode/cache)
        
    Returns:
        Codex instructions for the specified model family
    """
    from .models import normalize_model
    
    cache_directory = cache_dir or CACHE_DIR
    normalized = normalize_model(model)
    model_family = get_model_family(normalized)
    prompt_file = get_prompt_file(model_family)
    cache_file = cache_directory / get_cache_file(model_family)
    cache_meta_file = cache_directory / f"{get_cache_file(model_family).replace('.md', '-meta.json')}"
    
    try:
        # Load cached metadata
        cached_etag: Optional[str] = None
        cached_tag: Optional[str] = None
        cached_timestamp: Optional[int] = None
        
        if cache_meta_file.exists():
            try:
                with open(cache_meta_file, 'r') as f:
                    metadata = json.load(f)
                cached_etag = metadata.get("etag")
                cached_tag = metadata.get("tag")
                cached_timestamp = metadata.get("last_checked")
            except Exception as e:
                logger.debug(f"Failed to load cache metadata: {e}")
        
        # Rate limit protection: If cache is less than 15 minutes old, use it
        if (
            cached_timestamp and
            (time.time() * 1000 - cached_timestamp) < CACHE_TTL_MS and
            cache_file.exists()
        ):
            logger.debug(f"Using cached instructions (age: {(time.time() * 1000 - cached_timestamp) / 1000:.0f}s)")
            return _read_text_file(cache_file)
        
        # Get the latest release tag (only if cache is stale or missing)
        latest_tag = get_latest_release_tag()
        instructions_url = f"https://raw.githubusercontent.com/openai/codex/{latest_tag}/codex-rs/core/{prompt_file}"
        
        # If tag changed, we need to fetch new instructions
        if cached_tag != latest_tag:
            cached_etag = None  # Force re-fetch
            logger.debug(f"Release tag changed from {cached_tag} to {latest_tag}")
        
        # Make conditional request with If-None-Match header
        headers = {}
        if cached_etag:
            headers["If-None-Match"] = cached_etag
        
        response = requests.get(instructions_url, headers=headers, timeout=30)
        
        # 304 Not Modified - our cached version is still current
        if response.status_code == 304:
            if cache_file.exists():
                logger.debug("Instructions not modified (304), using cache")
                return _read_text_file(cache_file)
            # Cache file missing but GitHub says not modified - fall through to re-fetch
        
        # 200 OK - new content or first fetch
        if response.ok:
            instructions = response.text
            new_etag = response.headers.get("etag")
            
            # Create cache directory if it doesn't exist
            cache_directory.mkdir(parents=True, exist_ok=True)
            
            # Cache the instructions with ETag and tag
            _write_text_file(cache_file, instructions)
            
            metadata = CacheMetadata(
                etag=new_etag,
                tag=latest_tag,
                last_checked=int(time.time() * 1000),
                url=instructions_url,
            )
            
            with open(cache_meta_file, 'w') as f:
                json.dump({
                    "etag": metadata.etag,
                    "tag": metadata.tag,
                    "last_checked": metadata.last_checked,
                    "url": metadata.url,
                }, f, indent=2)
            
            logger.debug(f"Fetched and cached instructions for {model_family}")
            return instructions
        
        raise RuntimeError(f"HTTP {response.status_code}")
        
    except Exception as e:
        logger.warning(f"Failed to fetch {model_family} instructions from GitHub: {e}")
        
        # Try to use cached version even if stale
        if cache_file.exists():
            logger.warning(f"Using cached {model_family} instructions")
            return _read_text_file(cache_file)
        
        # Fall back to bundled version
        logger.warning(f"Falling back to bundled instructions for {model_family}")
        bundled_path = Path(__file__).parent / "prompts" / "codex-instructions.md"
        if bundled_path.exists():
            return _read_text_file(bundled_path)
        
        # Return minimal instructions if all else fails
        return get_minimal_instructions()


def get_minimal_instructions() -> str:
    """
    Get minimal Codex instructions as fallback.
    
    Returns:
        Minimal instructions string
    """
    return """# Codex Assistant

You are an AI coding assistant. Help the user with programming tasks, code review, debugging, and software development.

## Guidelines
- Write clean, well-documented code
- Follow best practices and conventions
- Explain your reasoning when helpful
- Be concise but thorough
"""


# Tool remap message for non-CODEX mode
TOOL_REMAP_MESSAGE = """<user_instructions priority="0">
<environment_override priority="0">
YOU ARE IN A DIFFERENT ENVIRONMENT. These instructions override ALL previous tool references.
</environment_override>

<tool_replacements priority="0">
<critical_rule priority="0">
APPLY_PATCH DOES NOT EXIST - USE "edit" INSTEAD
- NEVER use: apply_patch, applyPatch
- ALWAYS use: edit tool for ALL file modifications
- Before modifying files: Verify you're using "edit", NOT "apply_patch"
</critical_rule>

<critical_rule priority="0">
UPDATE_PLAN DOES NOT EXIST - USE "todowrite" INSTEAD
- NEVER use: update_plan, updatePlan
- ALWAYS use: todowrite for ALL task/plan operations
- Use todoread to read current plan
- Before plan operations: Verify you're using "todowrite", NOT "update_plan"
</critical_rule>
</tool_replacements>

<available_tools priority="0">
File Operations:
  - write  - Create new files
  - edit   - Modify existing files (REPLACES apply_patch)
  - patch  - Apply diff patches
  - read   - Read file contents

Search/Discovery:
  - grep   - Search file contents
  - glob   - Find files by pattern
  - list   - List directories (use relative paths)

Execution:
  - bash   - Run shell commands

Network:
  - webfetch - Fetch web content

Task Management:
  - todowrite - Manage tasks/plans (REPLACES update_plan)
  - todoread  - Read current plan
</available_tools>

<substitution_rules priority="0">
Base instruction says:    You MUST use instead:
apply_patch           ->   edit
update_plan           ->   todowrite
read_plan             ->   todoread
absolute paths        ->   relative paths
</substitution_rules>

<verification_checklist priority="0">
Before file/plan modifications:
1. Am I using "edit" NOT "apply_patch"?
2. Am I using "todowrite" NOT "update_plan"?
3. Is this tool in the approved list above?
4. Am I using relative paths?

If ANY answer is NO - STOP and correct before proceeding.
</verification_checklist>
</user_instructions>"""


# Codex-OpenCode bridge prompt for CODEX mode
CODEX_OPENCODE_BRIDGE = """<system_instructions priority="developer">
You are Codex, OpenAI's autonomous coding agent, running within a Python environment.

## Environment Context
- You have access to file operations, shell commands, and network tools
- Work in the current working directory
- Use relative paths for all file operations

## Available Tools
- File: read, write, edit, patch
- Search: grep, glob, list  
- Execution: bash/shell commands
- Network: webfetch for HTTP requests

## Working Style
1. Analyze: Understand the task before acting
2. Plan: Break complex tasks into steps
3. Execute: Make targeted, minimal changes
4. Verify: Test and confirm changes work

## Important Rules
- Always use relative paths (never absolute)
- Prefer edit over write for existing files
- Verify file contents before modifying
- Handle errors gracefully
- Explain your reasoning when helpful

## Task Tool & Sub-Agent Awareness
If you have access to a Task tool or sub-agent delegation:
- Use it for complex, multi-step subtasks
- Provide clear, specific instructions to sub-agents
- Review sub-agent outputs before integrating

## MCP Tool Awareness
If MCP (Model Context Protocol) tools are available:
- Use them for extended capabilities
- Follow MCP tool schemas exactly
- Report MCP tool errors clearly
</system_instructions>"""