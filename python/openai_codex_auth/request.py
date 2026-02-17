"""
Request transformation for Codex API

Transforms OpenAI SDK-style requests for the ChatGPT Codex backend.
"""

import json
from typing import Optional, List, Dict, Any

from .models import normalize_model, get_model_family
from .config import Config, get_reasoning_config, get_text_verbosity_config
from .prompts import get_codex_instructions, CODEX_OPENCODE_BRIDGE, TOOL_REMAP_MESSAGE
from .types import RequestBody
from .logger import get_logger

logger = get_logger(__name__)


def transform_tools(tools: Optional[List[Dict[str, Any]]]) -> Optional[List[Dict[str, Any]]]:
    """
    Transform tools from OpenAI Chat Completions format to Codex/Responses API format.
    
    OpenAI Chat Completions format:
        {"type": "function", "function": {"name": "...", "parameters": {...}}}
    
    Codex/Responses API format:
        {"type": "function", "name": "...", "parameters": {...}}
    
    Args:
        tools: List of tools in Chat Completions format
        
    Returns:
        List of tools in Responses API format
    """
    if not tools:
        return tools
    
    logger.debug(f"transform_tools: Input tools = {tools}")
    
    transformed = []
    for i, tool in enumerate(tools):
        logger.debug(f"transform_tools: Processing tool[{i}] = {tool}")
        
        # Check if tool is already in Responses API format (has top-level name)
        if "name" in tool:
            logger.debug(f"transform_tools: Tool[{i}] already has name, keeping as-is")
            transformed.append(tool)
            continue
        
        # Transform from Chat Completions format
        if tool.get("type") == "function" and "function" in tool:
            func = tool["function"]
            logger.debug(f"transform_tools: Tool[{i}] has function = {func}")
            transformed_tool = {
                "type": "function",
                "name": func.get("name", ""),
            }
            if "description" in func:
                transformed_tool["description"] = func["description"]
            if "parameters" in func:
                transformed_tool["parameters"] = func["parameters"]
            logger.debug(f"transform_tools: Transformed tool[{i}] = {transformed_tool}")
            transformed.append(transformed_tool)
        else:
            # Unknown format, pass through as-is
            logger.debug(f"transform_tools: Tool[{i}] unknown format, passing through")
            transformed.append(tool)
    
    logger.debug(f"transform_tools: Output tools = {transformed}")
    return transformed


def filter_input(input_items: Optional[List[Dict[str, Any]]]) -> Optional[List[Dict[str, Any]]]:
    """
    Filter input array for stateless Codex API (store: false).
    
    Three transformations:
    1. Remove AI SDK-specific items (not supported by Codex API)
    2. Convert "system" role to "developer" role (Codex API doesn't support "system")
    3. Strip IDs from message items only (stateless mode)
       - Keep IDs for function_call and function_call_output (needed for matching)
    
    Args:
        input_items: Original input array
        
    Returns:
        Filtered input array compatible with Codex API
    """
    if not input_items:
        return input_items
    
    filtered = []
    for item in input_items:
        # Remove AI SDK constructs not supported by Codex API
        if item.get("type") == "item_reference":
            continue  # AI SDK only - references server state
        
        item_type = item.get("type")
        
        # For function_call and function_call_output, keep IDs (needed for matching)
        if item_type in ("function_call", "function_call_output"):
            filtered.append(item)
        else:
            # Make a copy to avoid mutating the original
            item_copy = dict(item)
            
            # Convert "system" role to "developer" role (Codex API doesn't support "system")
            if item_copy.get("role") == "system":
                item_copy["role"] = "developer"
            
            # Strip IDs from message items (Codex API stateless mode)
            if "id" in item_copy:
                del item_copy["id"]
            
            filtered.append(item_copy)
    
    return filtered


def add_codex_bridge_message(
    input_items: Optional[List[Dict[str, Any]]],
    has_tools: bool
) -> Optional[List[Dict[str, Any]]]:
    """
    Add Codex-OpenCode bridge message to input if tools are present.
    
    Args:
        input_items: Input array
        has_tools: Whether tools are present in request
        
    Returns:
        Input array with bridge message prepended if needed
    """
    if not has_tools or not input_items:
        return input_items
    
    bridge_message = {
        "type": "message",
        "role": "developer",
        "content": CODEX_OPENCODE_BRIDGE,
    }
    
    return [bridge_message] + input_items


def add_tool_remap_message(
    input_items: Optional[List[Dict[str, Any]]],
    has_tools: bool
) -> Optional[List[Dict[str, Any]]]:
    """
    Add tool remapping message to input if tools are present.
    
    Args:
        input_items: Input array
        has_tools: Whether tools are present in request
        
    Returns:
        Input array with tool remap message prepended if needed
    """
    if not has_tools or not input_items:
        return input_items
    
    tool_remap_message = {
        "type": "message",
        "role": "developer",
        "content": TOOL_REMAP_MESSAGE,
    }
    
    return [tool_remap_message] + input_items


def transform_request(
    body: Dict[str, Any],
    config: Config,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Transform request body for Codex API.
    
    Applies:
    - Model normalization
    - Reasoning configuration
    - Input filtering
    - Codex instructions injection
    - Bridge/tool-remap message injection
    
    Args:
        body: Original request body
        config: Configuration instance
        model: Override model name (uses body.model if not provided)
        
    Returns:
        Transformed request body
    """
    # Create a copy to avoid mutating the original
    transformed = dict(body)
    
    # Get and normalize model
    original_model = model or body.get("model", "gpt-5.1")
    normalized_model = normalize_model(original_model)
    transformed["model"] = normalized_model
    
    logger.debug(f"Model: {original_model} -> {normalized_model}")
    
    # Codex required fields
    transformed["store"] = False
    transformed["stream"] = True  # Always stream, response handler converts to JSON if needed
    
    # Get Codex instructions for this model family
    instructions = get_codex_instructions(normalized_model)
    transformed["instructions"] = instructions
    
    # Get reasoning configuration
    reasoning_config = get_reasoning_config(
        normalized_model,
        config,
        body.get("reasoning", {}).get("effort") if isinstance(body.get("reasoning"), dict) else None,
        body.get("reasoning", {}).get("summary") if isinstance(body.get("reasoning"), dict) else None,
    )
    transformed["reasoning"] = reasoning_config
    
    # Set text verbosity (normalized for model support)
    requested_verbosity = body.get("text", {}).get("verbosity") if isinstance(body.get("text"), dict) else None
    text_verbosity = get_text_verbosity_config(normalized_model, config, requested_verbosity)
    transformed["text"] = {"verbosity": text_verbosity}
    
    # Set include for stateless operation
    include = body.get("include", ["reasoning.encrypted_content"])
    if "reasoning.encrypted_content" not in include:
        include.append("reasoning.encrypted_content")
    transformed["include"] = include
    
    # Filter and transform input
    input_items = body.get("input", [])
    if input_items:
        # Log original message IDs
        original_ids = [item.get("id") for item in input_items if item.get("id")]
        if original_ids:
            logger.debug(f"Filtering {len(original_ids)} message IDs from input")
        
        # Filter input
        filtered_input = filter_input(input_items)
        
        # Add bridge or tool remap message based on codex_mode
        has_tools = bool(body.get("tools"))
        if config.codex_mode:
            filtered_input = add_codex_bridge_message(filtered_input, has_tools)
        else:
            filtered_input = add_tool_remap_message(filtered_input, has_tools)
        
        transformed["input"] = filtered_input
    
    # Transform tools from Chat Completions format to Responses API format
    if body.get("tools"):
        transformed["tools"] = transform_tools(body["tools"])
    
    return transformed


def create_request_body(
    messages: List[Dict[str, Any]],
    model: str = "gpt-5.1-codex",
    tools: Optional[List[Dict[str, Any]]] = None,
    config: Optional[Config] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Create a request body for the Codex API.
    
    This is a convenience function for creating requests from a simple message list.
    
    Args:
        messages: List of messages (OpenAI chat format)
        model: Model name
        tools: Optional list of tools
        config: Configuration instance (uses defaults if not provided)
        **kwargs: Additional request parameters
        
    Returns:
        Transformed request body ready for Codex API
    """
    config = config or Config()
    
    # Convert chat messages to Codex input format
    input_items = []
    for msg in messages:
        # Check if already in Codex format (has 'type' field)
        if "type" in msg:
            # Already in Codex format, use as-is
            input_items.append(msg)
            continue
        
        # Convert from Chat Completions format
        role = msg.get("role", "user")
        
        # Convert "system" role to "developer" role (Codex API doesn't support "system")
        if role == "system":
            role = "developer"
        
        # Handle tool results (role: "tool")
        if role == "tool":
            input_items.append({
                "type": "function_call_output",
                "call_id": msg.get("tool_call_id"),
                "output": msg.get("content", ""),
            })
            continue
        
        # Handle assistant messages with tool_calls
        if role == "assistant" and "tool_calls" in msg:
            for tool_call in msg["tool_calls"]:
                input_items.append({
                    "type": "function_call",
                    "id": tool_call.get("id"),
                    "name": tool_call.get("function", {}).get("name", ""),
                    "arguments": tool_call.get("function", {}).get("arguments", "{}"),
                })
            continue
        
        # Regular message
        item = {
            "type": "message",
            "role": role,
        }
        
        content = msg.get("content", "")
        # Codex API expects content as a string, not an array
        if isinstance(content, str):
            item["content"] = content
        elif isinstance(content, list):
            # Extract text from content array
            text_parts = []
            for part in content:
                if isinstance(part, str):
                    text_parts.append(part)
                elif isinstance(part, dict) and part.get("type") == "text":
                    text_parts.append(part.get("text", ""))
                elif isinstance(part, dict) and part.get("type") == "input_text":
                    text_parts.append(part.get("text", ""))
            item["content"] = "\n".join(text_parts) if text_parts else ""
        else:
            item["content"] = str(content) if content else ""
        
        input_items.append(item)
    
    body = {
        "model": model,
        "input": input_items,
    }
    
    if tools:
        body["tools"] = tools
    
    # Add any additional parameters
    body.update(kwargs)
    
    return transform_request(body, config)
