"""
Main client for OpenAI Codex API via ChatGPT OAuth

Provides a high-level interface for making requests to the Codex backend
using ChatGPT Plus/Pro subscription authentication.
"""

import json
from typing import Optional, List, Dict, Any, Union, Generator, Callable

import requests
from requests.models import Response as RequestsResponse

from .auth import OAuthManager, TokenInfo
from .config import Config, get_text_verbosity_config
from .constants import (
    CODEX_BASE_URL,
    OPENAI_HEADERS,
    OPENAI_HEADER_VALUES,
    URL_PATHS,
    ERROR_MESSAGES,
)
from .models import normalize_model
from .request import transform_request, create_request_body
from .response import (
    CodexResponse, 
    StreamProcessor, 
    extract_final_response,
    parse_sse_stream,
)
from .logger import get_logger

logger = get_logger(__name__)


class CodexClient:
    """
    Client for OpenAI Codex API via ChatGPT OAuth.
    
    This client enables Python applications to use OpenAI's Codex backend
    via ChatGPT Plus/Pro OAuth authentication.
    
    Example:
        >>> client = CodexClient()
        >>> client.authenticate()  # First time only
        >>> response = client.chat("Write a hello world in Python")
        >>> print(response.content)
        
        # Streaming
        >>> for chunk in client.chat_stream("Tell me a story"):
        ...     print(chunk, end="", flush=True)
    """
    
    def __init__(
        self,
        config: Optional[Config] = None,
        oauth_manager: Optional[OAuthManager] = None,
        model: str = "gpt-5.1-codex",
    ):
        """
        Initialize Codex client.
        
        Args:
            config: Configuration instance (uses defaults if not provided)
            oauth_manager: OAuth manager instance (creates new one if not provided)
            model: Default model to use
        """
        self.config = config or Config()
        self.oauth = oauth_manager or OAuthManager()
        self.model = model
        self._base_url = f"{CODEX_BASE_URL}{URL_PATHS['CODEX_RESPONSES']}"
    
    @property
    def is_authenticated(self) -> bool:
        """Check if client is authenticated"""
        return self.oauth.is_authenticated()
    
    @property
    def account_id(self) -> Optional[str]:
        """Get ChatGPT account ID"""
        return self.oauth.account_id
    
    def authenticate(
        self,
        open_browser: bool = True,
        timeout: int = 300
    ) -> bool:
        """
        Perform OAuth authentication flow.
        
        Args:
            open_browser: Whether to automatically open browser
            timeout: Timeout in seconds for authentication
            
        Returns:
            True if authentication successful
        """
        return self.oauth.authenticate(open_browser=open_browser, timeout=timeout)
    
    def logout(self) -> None:
        """Clear stored authentication"""
        self.oauth.logout()
    
    def _get_headers(self, prompt_cache_key: Optional[str] = None) -> Dict[str, str]:
        """
        Create headers for Codex API request.
        
        Args:
            prompt_cache_key: Optional cache key for prompt caching
            
        Returns:
            Headers dictionary
        """
        access_token = self.oauth.ensure_valid_token()
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            OPENAI_HEADERS["BETA"]: OPENAI_HEADER_VALUES["BETA_RESPONSES"],
            OPENAI_HEADERS["ACCOUNT_ID"]: self.oauth.account_id or "",
            OPENAI_HEADERS["ORIGINATOR"]: OPENAI_HEADER_VALUES["ORIGINATOR_CODEX"],
        }
        
        if prompt_cache_key:
            headers[OPENAI_HEADERS["CONVERSATION_ID"]] = prompt_cache_key
            headers[OPENAI_HEADERS["SESSION_ID"]] = prompt_cache_key
        
        return headers
    
    def _make_request(
        self,
        body: Dict[str, Any],
        stream: bool = False,
        prompt_cache_key: Optional[str] = None,
    ) -> RequestsResponse:
        """
        Make request to Codex API.
        
        Args:
            body: Request body (will be transformed)
            stream: Whether to stream the response
            prompt_cache_key: Optional cache key
            
        Returns:
            Requests Response object
        """
        # Ensure authenticated
        if not self.is_authenticated:
            raise RuntimeError(ERROR_MESSAGES["NOT_AUTHENTICATED"])
        
        # Transform request
        transformed = transform_request(body, self.config)
        
        # Get headers
        headers = self._get_headers(prompt_cache_key)
        
        logger.debug(f"Making request to {self._base_url}")
        logger.debug(f"Model: {transformed.get('model')}")
        
        # Make request
        response = requests.post(
            self._base_url,
            json=transformed,
            headers=headers,
            stream=True,  # Always stream, we handle conversion
        )
        
        # Handle errors
        if not response.ok:
            self._handle_error(response)
        
        return response
    
    def _handle_error(self, response: RequestsResponse) -> None:
        """
        Handle error responses.
        
        Args:
            response: Error response
            
        Raises:
            RuntimeError with error details
        """
        status = response.status_code
        text = response.text
        
        # Try to parse error
        try:
            error_data = response.json()
            error_msg = error_data.get("error", {}).get("message", text)
        except:
            error_msg = text
        
        # Map 404 usage limit errors to 429
        if status == 404:
            if any(x in text.lower() for x in ["usage_limit", "rate_limit"]):
                raise RuntimeError(f"Rate limit exceeded: {error_msg}")
        
        if status == 401:
            raise RuntimeError(f"Authentication error: {error_msg}")
        
        if status == 429:
            raise RuntimeError(f"Rate limit exceeded: {error_msg}")
        
        raise RuntimeError(f"API error ({status}): {error_msg}")
    
    def chat(
        self,
        message: str,
        model: Optional[str] = None,
        system: Optional[str] = None,
        history: Optional[List[Dict[str, str]]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        **kwargs
    ) -> CodexResponse:
        """
        Send a chat message and get a response.
        
        Args:
            message: User message
            model: Model to use (uses default if not provided)
            system: System message (prepended to conversation)
            history: Conversation history (list of {role, content} dicts)
            tools: List of tools available
            **kwargs: Additional request parameters
            
        Returns:
            CodexResponse with the result
        """
        # Build messages
        messages = []
        
        if system:
            messages.append({"role": "developer", "content": system})
        
        if history:
            messages.extend(history)
        
        messages.append({"role": "user", "content": message})
        
        # Create request body
        body = create_request_body(
            messages=messages,
            model=model or self.model,
            tools=tools,
            config=self.config,
            **kwargs
        )
        
        # Make request
        response = self._make_request(body, stream=False)
        
        # Process response
        processor = StreamProcessor(is_streaming=False)
        for chunk in response.iter_content(chunk_size=8192):
            processor.process_chunk(chunk)
        
        # Parse final response
        final_json = json.loads(processor.get_final_response())
        return CodexResponse(final_json)
    
    def chat_stream(
        self,
        message: str,
        model: Optional[str] = None,
        system: Optional[str] = None,
        history: Optional[List[Dict[str, str]]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        **kwargs
    ) -> Generator[Dict[str, Any], None, None]:
        """
        Send a chat message and stream the response.
        
        Yields SSE events as they arrive.
        
        Args:
            message: User message
            model: Model to use (uses default if not provided)
            system: System message (prepended to conversation)
            history: Conversation history
            tools: List of tools available
            **kwargs: Additional request parameters
            
        Yields:
            Parsed SSE event dictionaries
        """
        # Build messages
        messages = []
        
        if system:
            messages.append({"role": "developer", "content": system})
        
        if history:
            messages.extend(history)
        
        messages.append({"role": "user", "content": message})
        
        # Create request body
        body = create_request_body(
            messages=messages,
            model=model or self.model,
            tools=tools,
            config=self.config,
            **kwargs
        )
        
        # Make request
        response = self._make_request(body, stream=True)
        
        # Stream SSE events
        buffer = ""
        for chunk in response.iter_content(chunk_size=8192):
            # Decode bytes to string
            if isinstance(chunk, bytes):
                chunk = chunk.decode("utf-8", errors="replace")
            buffer += chunk
            
            # Process complete events
            while "\n\n" in buffer:
                event_text, buffer = buffer.split("\n\n", 1)
                
                for event in parse_sse_stream(event_text):
                    if event.data:
                        try:
                            yield json.loads(event.data)
                        except json.JSONDecodeError:
                            yield {"raw": event.data}
    
    def chat_with_tools(
        self,
        message: str,
        tools: List[Dict[str, Any]],
        tool_handler: Callable[[str, str], str],
        model: Optional[str] = None,
        max_iterations: int = 10,
        **kwargs
    ) -> CodexResponse:
        """
        Send a chat message with tool support.
        
        Automatically handles tool calls by calling the provided handler.
        
        Args:
            message: User message
            tools: List of tool definitions
            tool_handler: Function that takes (tool_name, tool_args) and returns result
            model: Model to use
            max_iterations: Maximum tool call iterations
            **kwargs: Additional request parameters
            
        Returns:
            Final CodexResponse
        """
        import uuid
        from .models import normalize_model
        from .config import get_reasoning_config
        from .prompts import get_codex_instructions, CODEX_OPENCODE_BRIDGE
        
        # Build input in Codex API format
        input_items = []
        
        for iteration in range(max_iterations):
            # Add user message only on first iteration
            if iteration == 0:
                input_items.append({
                    "type": "message",
                    "role": "user",
                    "content": message,
                })
            
            # Build the complete request body in Codex format
            normalized_model = normalize_model(model or self.model)
            instructions = get_codex_instructions(normalized_model)
            reasoning_config = get_reasoning_config(normalized_model, self.config)
            text_verbosity = get_text_verbosity_config(normalized_model, self.config)
            
            # Add bridge message if codex_mode is enabled
            current_input = list(input_items)  # Copy
            if self.config.codex_mode:
                bridge_message = {
                    "type": "message",
                    "role": "developer",
                    "content": CODEX_OPENCODE_BRIDGE,
                }
                current_input = [bridge_message] + current_input
            
            # Transform tools from Chat Completions format to Codex format
            from .request import transform_tools
            transformed_tools = transform_tools(tools)
            
            # Debug: Log the tools transformation
            logger.debug(f"Original tools: {tools}")
            logger.debug(f"Transformed tools: {transformed_tools}")
            
            # Debug: Log the input items
            logger.debug(f"Iteration {iteration}: Input items:")
            for i, item in enumerate(current_input):
                logger.debug(f"  [{i}] type={item.get('type')}, keys={list(item.keys())}")
            
            body = {
                "model": normalized_model,
                "input": current_input,
                "instructions": instructions,
                "tools": transformed_tools,
                "store": False,
                "stream": True,
                "reasoning": reasoning_config,
                "text": {"verbosity": text_verbosity},
                "include": ["reasoning.encrypted_content"],
            }
            body.update(kwargs)
            
            # Debug: Log the full request body
            logger.debug(f"Request body: {json.dumps(body, indent=2)}")
            
            # Get headers
            headers = self._get_headers()
            
            logger.debug(f"Making request to {self._base_url}")
            logger.debug(f"Model: {normalized_model}")
            
            # Make request directly without transform_request
            response = requests.post(
                self._base_url,
                json=body,
                headers=headers,
                stream=True,
            )
            
            # Handle errors
            if not response.ok:
                self._handle_error(response)
            
            # Process response
            processor = StreamProcessor(is_streaming=False)
            for chunk in response.iter_content(chunk_size=8192):
                processor.process_chunk(chunk)
            
            final_json = json.loads(processor.get_final_response())
            codex_response = CodexResponse(final_json)
            
            if not codex_response.has_tool_calls:
                return codex_response
            
            # Process each tool call: add function_call and function_call_output
            for tool_call in codex_response.tool_calls:
                tool_id = tool_call.get("id")
                # Generate an ID if not present
                if not tool_id:
                    tool_id = f"call_{uuid.uuid4().hex[:24]}"
                
                tool_name = tool_call.get("function", {}).get("name", "")
                tool_args = tool_call.get("function", {}).get("arguments", "{}")
                
                # Add function_call to input (use call_id, not id)
                input_items.append({
                    "type": "function_call",
                    "call_id": tool_id,
                    "name": tool_name,
                    "arguments": tool_args,
                })
                
                # Call tool handler
                result = tool_handler(tool_name, tool_args)
                
                # Add function_call_output to input
                input_items.append({
                    "type": "function_call_output",
                    "call_id": tool_id,
                    "output": result,
                })
        
        raise RuntimeError(f"Max tool iterations ({max_iterations}) exceeded")
    
    def create_completion(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[CodexResponse, Generator[Dict[str, Any], None, None]]:
        """
        Create a chat completion (OpenAI SDK-compatible interface).
        
        Args:
            messages: List of messages in OpenAI format
            model: Model to use
            tools: List of tools
            stream: Whether to stream the response
            **kwargs: Additional parameters
            
        Returns:
            CodexResponse or generator of events
        """
        body = create_request_body(
            messages=messages,
            model=model or self.model,
            tools=tools,
            config=self.config,
            **kwargs
        )
        
        response = self._make_request(body, stream=stream)
        
        if stream:
            # Return generator - use helper to avoid making this method a generator
            return self._stream_response(response)
        else:
            # Process complete response
            processor = StreamProcessor(is_streaming=False)
            for chunk in response.iter_content(chunk_size=8192):
                processor.process_chunk(chunk)
            
            final_json = json.loads(processor.get_final_response())
            return CodexResponse(final_json)
    
    def _stream_response(
        self,
        response: RequestsResponse,
    ) -> Generator[Dict[str, Any], None, None]:
        """
        Helper generator for streaming responses.
        
        Args:
            response: Response object to stream
            
        Yields:
            Parsed SSE event dictionaries
        """
        buffer = ""
        for chunk in response.iter_content(chunk_size=8192):
            # Decode bytes to string
            if isinstance(chunk, bytes):
                chunk = chunk.decode("utf-8", errors="replace")
            buffer += chunk
            
            while "\n\n" in buffer:
                event_text, buffer = buffer.split("\n\n", 1)
                
                for event in parse_sse_stream(event_text):
                    if event.data:
                        try:
                            yield json.loads(event.data)
                        except json.JSONDecodeError:
                            pass
    
    def __repr__(self) -> str:
        return f"CodexClient(authenticated={self.is_authenticated}, model={self.model})"


# Convenience function for quick usage
def ask(
    prompt: str,
    model: str = "gpt-5.1-codex",
    **kwargs
) -> str:
    """
    Quick helper to ask a single question.
    
    Authenticates if needed and returns the response text.
    
    Args:
        prompt: Question/prompt to send
        model: Model to use
        **kwargs: Additional parameters
        
    Returns:
        Response text
    """
    client = CodexClient(model=model)
    
    if not client.is_authenticated:
        client.authenticate()
    
    response = client.chat(prompt, **kwargs)
    return response.content
