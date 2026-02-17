"""
Type definitions for the openai-codex-auth library
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Literal
from enum import Enum


class ReasoningEffort(str, Enum):
    """Reasoning effort levels"""
    NONE = "none"
    MINIMAL = "minimal"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    XHIGH = "xhigh"


class ReasoningSummary(str, Enum):
    """Reasoning summary modes"""
    AUTO = "auto"
    CONCISE = "concise"
    DETAILED = "detailed"
    OFF = "off"
    ON = "on"


class TextVerbosity(str, Enum):
    """Text verbosity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class ConfigOptions:
    """Configuration options for reasoning and text settings"""
    reasoning_effort: Optional[ReasoningEffort] = None
    reasoning_summary: Optional[ReasoningSummary] = None
    text_verbosity: Optional[TextVerbosity] = None
    include: Optional[List[str]] = None


@dataclass
class ReasoningConfig:
    """Reasoning configuration for requests"""
    effort: ReasoningEffort = ReasoningEffort.MEDIUM
    summary: ReasoningSummary = ReasoningSummary.AUTO


@dataclass
class TokenInfo:
    """OAuth token information"""
    access_token: str
    refresh_token: str
    expires_at: int  # Unix timestamp in milliseconds
    account_id: Optional[str] = None
    
    @property
    def is_expired(self) -> bool:
        """Check if the token is expired"""
        import time
        return self.expires_at < int(time.time() * 1000)
    
    @property
    def expires_in_seconds(self) -> int:
        """Get seconds until expiration"""
        import time
        return max(0, (self.expires_at - int(time.time() * 1000)) // 1000)


@dataclass
class PKCEPair:
    """PKCE challenge and verifier"""
    challenge: str
    verifier: str


@dataclass
class AuthorizationFlow:
    """Authorization flow result"""
    pkce: PKCEPair
    state: str
    url: str


@dataclass
class InputMessage:
    """Input message item - content is a string for Codex API"""
    type: str = "message"
    role: str = "user"
    content: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        result = {
            "type": self.type,
            "role": self.role,
            "content": self.content
        }
        return result


@dataclass
class RequestBody:
    """Request body structure for Codex API"""
    model: str
    input: Optional[List[Dict[str, Any]]] = None
    instructions: Optional[str] = None
    tools: Optional[List[Dict[str, Any]]] = None
    store: bool = False
    stream: bool = True
    reasoning: Optional[Dict[str, Any]] = None
    text: Optional[Dict[str, Any]] = None
    include: Optional[List[str]] = None
    max_output_tokens: Optional[int] = None
    max_completion_tokens: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        result: Dict[str, Any] = {"model": self.model}
        
        if self.input is not None:
            result["input"] = self.input
        if self.instructions is not None:
            result["instructions"] = self.instructions
        if self.tools is not None:
            result["tools"] = self.tools
        result["store"] = self.store
        result["stream"] = self.stream
        if self.reasoning is not None:
            result["reasoning"] = self.reasoning
        if self.text is not None:
            result["text"] = self.text
        if self.include is not None:
            result["include"] = self.include
        if self.max_output_tokens is not None:
            result["max_output_tokens"] = self.max_output_tokens
        if self.max_completion_tokens is not None:
            result["max_completion_tokens"] = self.max_completion_tokens
            
        return result


@dataclass
class SSEEvent:
    """Server-Sent Event data"""
    type: str
    data: Optional[Dict[str, Any]] = None


@dataclass
class CacheMetadata:
    """Cache metadata for Codex instructions"""
    etag: Optional[str]
    tag: str
    last_checked: int
    url: str


@dataclass
class ModelFamily:
    """Model family type for prompt selection"""
    GPT_52_CODEX = "gpt-5.2-codex"
    CODEX_MAX = "codex-max"
    CODEX = "codex"
    GPT_52 = "gpt-5.2"
    GPT_51 = "gpt-5.1"
