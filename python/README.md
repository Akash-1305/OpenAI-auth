# OpenAI Codex Auth - Python Library

A Python library that enables using OpenAI's Codex backend via ChatGPT Plus/Pro OAuth authentication. This allows you to access GPT-5.1-codex, GPT-5.2-codex, and other Codex models through your ChatGPT subscription instead of OpenAI Platform API credits.

## Features

- 🔐 **OAuth Authentication** - PKCE-based OAuth flow compatible with OpenAI's Codex CLI
- 🔄 **Automatic Token Management** - Handles token refresh and expiration
- 📝 **OpenAI-Compatible API** - Similar interface to the OpenAI Python SDK
- 🌊 **Streaming Support** - Stream responses with SSE events
- 🛠️ **Tool/Function Calling** - Full support for tool use
- ⚙️ **Configurable** - Customizable reasoning effort, verbosity, and more
- 📦 **Zero External Dependencies** - Only requires `requests`

## Installation

```bash
pip install openai-codex-auth
```

Or install from source:

```bash
git clone https://github.com/numman-ali/opencode-openai-codex-auth
cd opencode-openai-codex-auth/python
pip install -e .
```

## Quick Start

### Basic Usage

```python
from openai_codex_auth import CodexClient

# Create client
client = CodexClient(model="gpt-5.1-codex")

# Authenticate (first time only)
if not client.is_authenticated:
    client.authenticate()  # Opens browser for OAuth

# Send a message
response = client.chat("Write a hello world in Python")
print(response.content)
```

### Quick Ask Helper

```python
from openai_codex_auth.client import ask

# One-liner (handles authentication automatically)
answer = ask("What is the capital of France?")
print(answer)
```

### Streaming Responses

```python
client = CodexClient()

for event in client.chat_stream("Tell me a story"):
    if event.get("type") == "response.output_text.delta":
        print(event.get("delta", ""), end="", flush=True)
```

### With Conversation History

```python
history = [
    {"role": "user", "content": "My name is Alice"},
    {"role": "assistant", "content": "Hello Alice! How can I help you?"},
]

response = client.chat("What's my name?", history=history)
print(response.content)  # "Your name is Alice."
```

### Tool/Function Calling

```python
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get weather for a location",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {"type": "string"}
                },
                "required": ["location"]
            }
        }
    }
]

def handle_tool(name: str, args: str) -> str:
    import json
    data = json.loads(args)
    if name == "get_weather":
        return json.dumps({"temp": "22°C", "condition": "Sunny"})
    return ""

response = client.chat_with_tools(
    "What's the weather in Tokyo?",
    tools=tools,
    tool_handler=handle_tool
)
print(response.content)
```

### OpenAI-Compatible Interface

```python
messages = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Hello!"},
]

response = client.create_completion(messages=messages)

# Convert to OpenAI format
openai_response = response.to_openai_format()
```

## Configuration

### Custom Configuration

```python
from openai_codex_auth import Config, CodexClient

config = Config(
    reasoning_effort="high",      # none, low, medium, high, xhigh
    reasoning_summary="auto",     # auto, concise, detailed, off, on
    text_verbosity="medium",      # low, medium, high
    codex_mode=True,              # Use Codex-OpenCode bridge prompt
)

client = CodexClient(config=config)
```

### Configuration File

Create `~/.opencode/openai-codex-auth-config.json`:

```json
{
  "reasoningEffort": "medium",
  "reasoningSummary": "auto",
  "textVerbosity": "medium",
  "codexMode": true,
  "models": {
    "gpt-5.1-codex": {
      "options": {
        "reasoningEffort": "high"
      }
    }
  }
}
```

## Available Models

| Model | Description | Reasoning Support |
|-------|-------------|-------------------|
| `gpt-5.2-codex` | Newest Codex model | low, medium, high, xhigh |
| `gpt-5.1-codex` | Standard Codex model | low, medium, high |
| `gpt-5.1-codex-max` | High-capability Codex | low, medium, high, xhigh |
| `gpt-5.1-codex-mini` | Lightweight Codex | medium, high |
| `gpt-5.2` | GPT-5.2 general | none, low, medium, high, xhigh |
| `gpt-5.1` | GPT-5.1 general | none, low, medium, high |

Legacy model names (e.g., `gpt-5-codex`) are automatically normalized to their GPT-5.1 equivalents.

## API Reference

### CodexClient

```python
client = CodexClient(
    config=None,          # Optional Config instance
    oauth_manager=None,   # Optional OAuthManager instance
    model="gpt-5.1-codex" # Default model
)
```

#### Methods

| Method | Description |
|--------|-------------|
| `authenticate(open_browser=True, timeout=300)` | Perform OAuth authentication |
| `logout()` | Clear stored authentication |
| `chat(message, model=None, system=None, history=None, tools=None, **kwargs)` | Send a chat message |
| `chat_stream(message, ...)` | Stream chat response |
| `chat_with_tools(message, tools, tool_handler, ...)` | Chat with automatic tool handling |
| `create_completion(messages, model=None, tools=None, stream=False, **kwargs)` | OpenAI-compatible completion |

### CodexResponse

```python
response.content      # Text content
response.tool_calls   # List of tool calls
response.usage        # Token usage dict
response.status       # Response status
response.to_openai_format()  # Convert to OpenAI format
```

### OAuthManager

```python
from openai_codex_auth import OAuthManager

oauth = OAuthManager()
oauth.is_authenticated()  # Check auth status
oauth.authenticate()      # Perform OAuth flow
oauth.logout()            # Clear tokens
oauth.access_token        # Current access token
oauth.account_id          # ChatGPT account ID
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `ENABLE_CODEX_DEBUG=1` | Enable debug logging |

## Compliance Notice

This library uses OpenAI's official OAuth authentication flow (the same method used by OpenAI's official Codex CLI).

**Intended Use**: Personal development and coding assistance with your own ChatGPT Plus/Pro subscription.

**Not Intended For**: Commercial resale, multi-user services, high-volume automated extraction, or any use that violates OpenAI's Terms of Service.

Users are responsible for ensuring their usage complies with:
- [OpenAI Terms of Use](https://openai.com/policies/terms-of-use/)
- [OpenAI Usage Policies](https://openai.com/policies/usage-policies/)

For production applications, use the [OpenAI Platform API](https://platform.openai.com/).

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Type checking
mypy openai_codex_auth

# Format code
black openai_codex_auth
isort openai_codex_auth
```

## License

MIT License with Usage Disclaimer. See [LICENSE](../LICENSE) file.

## Acknowledgments

This library is inspired by and compatible with OpenAI's official [Codex CLI](https://github.com/openai/codex).
