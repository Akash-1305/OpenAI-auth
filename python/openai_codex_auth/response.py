"""
Response handling for Codex API

Handles SSE stream parsing and conversion to JSON.
"""

import json
from typing import Optional, Dict, Any, Generator, Union
from dataclasses import dataclass

from .logger import get_logger

logger = get_logger(__name__)


@dataclass
class SSEEvent:
    """Server-Sent Event"""
    event: Optional[str] = None
    data: Optional[str] = None


def parse_sse_line(line: str) -> tuple[Optional[str], Optional[str]]:
    """
    Parse a single SSE line.
    
    Args:
        line: SSE line (e.g., "data: {...}" or "event: done")
        
    Returns:
        Tuple of (field, value)
    """
    if ":" not in line:
        return None, None
    
    field, value = line.split(":", 1)
    return field.strip(), value.strip() if value.startswith(" ") else value


def parse_sse_stream(sse_text: str) -> Generator[SSEEvent, None, None]:
    """
    Parse SSE stream text into events.
    
    Args:
        sse_text: Complete SSE stream text
        
    Yields:
        SSEEvent objects
    """
    event = SSEEvent()
    
    for line in sse_text.split("\n"):
        if not line:
            # Empty line dispatches event
            if event.data or event.event:
                yield event
                event = SSEEvent()
            continue
        
        field, value = parse_sse_line(line)
        
        if field == "data":
            if event.data is None:
                event.data = value
            else:
                event.data += "\n" + value
        elif field == "event":
            event.event = value
    
    # Yield final event if any
    if event.data or event.event:
        yield event


def extract_final_response(sse_text: str) -> Optional[Dict[str, Any]]:
    """
    Extract the final response from an SSE stream.
    
    Looks for response.done or response.completed events.
    
    Args:
        sse_text: Complete SSE stream text
        
    Returns:
        Final response object or None if not found
    """
    for event in parse_sse_stream(sse_text):
        if event.data:
            try:
                data = json.loads(event.data)
                
                # Look for response.done or response.completed event
                if data.get("type") in ("response.done", "response.completed"):
                    return data.get("response")
                
            except json.JSONDecodeError:
                continue
    
    return None


def convert_sse_to_json(sse_text: str) -> str:
    """
    Convert SSE stream to JSON response.
    
    Args:
        sse_text: Complete SSE stream text
        
    Returns:
        JSON string of the final response
    """
    final_response = extract_final_response(sse_text)
    
    if final_response:
        return json.dumps(final_response)
    
    # If no final response found, return the raw text
    logger.warning("Could not find final response in SSE stream")
    return json.dumps({"error": "No response.done event found", "raw": sse_text})


class StreamProcessor:
    """
    Process streaming responses from Codex API.
    
    Handles both streaming (SSE passthrough) and non-streaming (SSE to JSON) modes.
    """
    
    def __init__(self, is_streaming: bool = False):
        """
        Initialize stream processor.
        
        Args:
            is_streaming: Whether this is a streaming request
        """
        self.is_streaming = is_streaming
        self.buffer = ""
        self.events: list[Dict[str, Any]] = []
    
    def process_chunk(self, chunk: bytes) -> Optional[str]:
        """
        Process a chunk of the response.
        
        For streaming mode, returns the chunk as-is.
        For non-streaming mode, accumulates chunks.
        
        Args:
            chunk: Response chunk bytes
            
        Returns:
            For streaming: the chunk as string
            For non-streaming: None (accumulates internally)
        """
        text = chunk.decode("utf-8", errors="replace")
        
        if self.is_streaming:
            return text
        
        self.buffer += text
        return None
    
    def get_final_response(self) -> str:
        """
        Get the final response after all chunks have been processed.
        
        Returns:
            JSON string of the response
        """
        if self.is_streaming:
            return self.buffer
        
        return convert_sse_to_json(self.buffer)


def parse_tool_calls(response: Dict[str, Any]) -> list[Dict[str, Any]]:
    """
    Extract tool calls from a response.
    
    Args:
        response: Response object
        
    Returns:
        List of tool calls
    """
    tool_calls = []
    
    output = response.get("output", [])
    for item in output:
        if item.get("type") == "function_call":
            tool_calls.append({
                "id": item.get("id"),
                "type": "function",
                "function": {
                    "name": item.get("name"),
                    "arguments": item.get("arguments"),
                }
            })
    
    return tool_calls


def parse_content(response: Dict[str, Any]) -> str:
    """
    Extract text content from a response.
    
    Args:
        response: Response object
        
    Returns:
        Text content string
    """
    content_parts = []
    
    output = response.get("output", [])
    for item in output:
        if item.get("type") == "message":
            content = item.get("content", [])
            for part in content:
                if part.get("type") == "output_text":
                    content_parts.append(part.get("text", ""))
    
    return "".join(content_parts)


def parse_usage(response: Dict[str, Any]) -> Dict[str, int]:
    """
    Extract usage information from a response.
    
    Args:
        response: Response object
        
    Returns:
        Dictionary with input_tokens, output_tokens, etc.
    """
    usage = response.get("usage", {})
    
    return {
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "total_tokens": usage.get("total_tokens", 0),
        "reasoning_tokens": usage.get("output_tokens_details", {}).get("reasoning_tokens", 0),
    }


class CodexResponse:
    """
    Wrapper for Codex API response.
    
    Provides convenient access to response content, tool calls, and usage.
    """
    
    def __init__(self, response: Dict[str, Any]):
        """
        Initialize response wrapper.
        
        Args:
            response: Raw response dictionary
        """
        self._raw = response
        self._content: Optional[str] = None
        self._tool_calls: Optional[list] = None
        self._usage: Optional[Dict[str, int]] = None
    
    @property
    def raw(self) -> Dict[str, Any]:
        """Get raw response dictionary"""
        return self._raw
    
    @property
    def id(self) -> Optional[str]:
        """Get response ID"""
        return self._raw.get("id")
    
    @property
    def model(self) -> Optional[str]:
        """Get model name"""
        return self._raw.get("model")
    
    @property
    def content(self) -> str:
        """Get text content"""
        if self._content is None:
            self._content = parse_content(self._raw)
        return self._content
    
    @property
    def tool_calls(self) -> list[Dict[str, Any]]:
        """Get tool calls"""
        if self._tool_calls is None:
            self._tool_calls = parse_tool_calls(self._raw)
        return self._tool_calls
    
    @property
    def has_tool_calls(self) -> bool:
        """Check if response has tool calls"""
        return len(self.tool_calls) > 0
    
    @property
    def usage(self) -> Dict[str, int]:
        """Get usage information"""
        if self._usage is None:
            self._usage = parse_usage(self._raw)
        return self._usage
    
    @property
    def status(self) -> Optional[str]:
        """Get response status"""
        return self._raw.get("status")
    
    @property
    def is_completed(self) -> bool:
        """Check if response is completed"""
        return self.status == "completed"
    
    def to_openai_format(self) -> Dict[str, Any]:
        """
        Convert to OpenAI chat completion format.
        
        Returns:
            Dictionary in OpenAI format
        """
        return {
            "id": self.id,
            "object": "chat.completion",
            "created": self._raw.get("created"),
            "model": self.model,
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": self.content or None,
                    "tool_calls": self.tool_calls if self.has_tool_calls else None,
                },
                "finish_reason": "tool_calls" if self.has_tool_calls else "stop",
            }],
            "usage": self.usage,
        }
    
    def __repr__(self) -> str:
        return f"CodexResponse(id={self.id}, model={self.model}, status={self.status})"
