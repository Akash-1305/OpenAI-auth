#!/usr/bin/env python3
"""
Example usage of the openai-codex-auth library.

This script demonstrates how to use the CodexClient to interact with
OpenAI's Codex backend using ChatGPT Plus/Pro OAuth authentication.
"""

import os
import sys
from pathlib import Path

# Add parent directory to path for local development
sys.path.insert(0, str(Path(__file__).parent))

from openai_codex_auth import CodexClient, Config
from openai_codex_auth.logger import set_debug_enabled


def example_basic_chat():
    """Basic chat example"""
    print("\n" + "="*60)
    print("Example 1: Basic Chat")
    print("="*60)
    
    client = CodexClient(model="gpt-5.1-codex")
    
    # Authenticate if needed
    if not client.is_authenticated:
        print("\nPlease authenticate with your ChatGPT Plus/Pro account...")
        if not client.authenticate():
            print("Authentication failed!")
            return
    
    # Send a message
    print("\nSending: 'Write a hello world in Python'")
    response = client.chat("Write a hello world in Python")
    
    print(f"\nResponse:\n{response.content}")
    print(f"\nUsage: {response.usage}")


def example_with_history():
    """Chat with conversation history"""
    print("\n" + "="*60)
    print("Example 2: Chat with History")
    print("="*60)
    
    client = CodexClient(model="gpt-5.1-codex")
    
    if not client.is_authenticated:
        print("Please authenticate first!")
        return
    
    # First message
    print("\nUser: My name is Alice")
    response1 = client.chat("My name is Alice")
    print(f"Assistant: {response1.content}")
    
    # Second message with history
    history = [
        {"role": "user", "content": "My name is Alice"},
        {"role": "assistant", "content": response1.content},
    ]
    print("\nUser: What's my name?")
    response2 = client.chat("What's my name?", history=history)
    print(f"Assistant: {response2.content}")


def example_streaming():
    """Streaming response example"""
    print("\n" + "="*60)
    print("Example 3: Streaming Response")
    print("="*60)
    
    client = CodexClient(model="gpt-5.1-codex")
    
    if not client.is_authenticated:
        print("Please authenticate first!")
        return
    
    print("\nSending: 'Tell me a short story about a robot'")
    print("\nResponse (streaming):\n")
    
    for event in client.chat_stream("Tell me a short story about a robot"):
        event_type = event.get("type", "")
        
        # Handle different event types
        if event_type == "response.output_text.delta":
            # Text delta
            delta = event.get("delta", "")
            print(delta, end="", flush=True)
        
        elif event_type == "response.done":
            print("\n\n[Stream complete]")
            break


def example_with_tools():
    """Using tools/functions"""
    print("\n" + "="*60)
    print("Example 4: Using Tools")
    print("="*60)
    
    client = CodexClient(model="gpt-5.1-codex")
    
    if not client.is_authenticated:
        print("Please authenticate first!")
        return
    
    # Define tools
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get the current weather for a location",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "City name",
                        }
                    },
                    "required": ["location"],
                },
            },
        }
    ]
    
    def tool_handler(tool_name: str, tool_args: str) -> str:
        """Handle tool calls"""
        import json
        args = json.loads(tool_args)
        
        if tool_name == "get_weather":
            location = args.get("location", "Unknown")
            # Simulated weather response
            return json.dumps({
                "location": location,
                "temperature": "22°C",
                "condition": "Sunny",
                "humidity": "45%",
            })
        
        return f"Unknown tool: {tool_name}"
    
    print("\nSending: 'What's the weather in Tokyo?'")
    response = client.chat_with_tools(
        "What's the weather in Tokyo?",
        tools=tools,
        tool_handler=tool_handler,
    )
    
    print(f"\nResponse:\n{response.content}")


def example_different_models():
    """Using different models"""
    print("\n" + "="*60)
    print("Example 5: Different Models")
    print("="*60)
    
    client = CodexClient()
    
    if not client.is_authenticated:
        print("Please authenticate first!")
        return
    
    models = [
        "gpt-5.1-codex",
        "gpt-5.1-codex-mini",
        "gpt-5.2-codex",
    ]
    
    prompt = "What is 2+2? Answer briefly."
    
    for model in models:
        print(f"\nModel: {model}")
        try:
            response = client.chat(prompt, model=model)
            print(f"Response: {response.content}")
        except Exception as e:
            print(f"Error: {e}")


def example_custom_config():
    """Using custom configuration"""
    print("\n" + "="*60)
    print("Example 6: Custom Configuration")
    print("="*60)
    
    # Create custom config
    # Note: gpt-5.1-codex only supports "medium" for text verbosity
    # Use gpt-5.1-codex-mini for different verbosity levels
    config = Config(
        reasoning_effort="high",
        text_verbosity="medium",  # Only "medium" supported for gpt-5.1-codex
        codex_mode=True,
    )
    
    client = CodexClient(config=config, model="gpt-5.1-codex")
    
    if not client.is_authenticated:
        print("Please authenticate first!")
        return
    
    print("\nSending with high reasoning effort and medium verbosity...")
    response = client.chat("Explain quantum computing in one paragraph")
    
    print(f"\nResponse:\n{response.content}")


def example_openai_compatible():
    """OpenAI SDK-compatible interface"""
    print("\n" + "="*60)
    print("Example 7: OpenAI-Compatible Interface")
    print("="*60)
    
    client = CodexClient(model="gpt-5.1-codex")
    
    if not client.is_authenticated:
        print("Please authenticate first!")
        return
    
    # OpenAI-style messages
    messages = [
        {"role": "system", "content": "You are a helpful coding assistant."},
        {"role": "user", "content": "Write a function to reverse a string in Python"},
    ]
    
    print("\nUsing OpenAI-compatible create_completion()...")
    response = client.create_completion(messages=messages)
    
    print(f"\nResponse:\n{response.content}")
    
    # Convert to OpenAI format
    print("\nOpenAI format:")
    openai_format = response.to_openai_format()
    print(f"ID: {openai_format['id']}")
    print(f"Model: {openai_format['model']}")
    print(f"Content: {openai_format['choices'][0]['message']['content']}")


def example_quick_ask():
    """Quick ask helper function"""
    print("\n" + "="*60)
    print("Example 8: Quick Ask Helper")
    print("="*60)
    
    from openai_codex_auth.client import ask
    
    print("\nUsing the quick ask() helper...")
    print("Asking: 'What is the capital of France?'")
    response = ask("What is the capital of France?")
    print(f"\nResponse: {response}")


def main():
    """Run all examples"""
    # Enable debug logging for development
    # set_debug_enabled(True)
    
    print("="*60)
    print("OpenAI Codex Auth - Python Library Examples")
    print("="*60)
    print("\nThis library enables using OpenAI's Codex backend")
    print("via ChatGPT Plus/Pro OAuth authentication.")
    print("\nNOTE: You need a ChatGPT Plus/Pro subscription to use this.")
    
    # Menu
    examples = {
        "1": ("Basic Chat", example_basic_chat),
        "2": ("Chat with History", example_with_history),
        "3": ("Streaming Response", example_streaming),
        "4": ("Using Tools", example_with_tools),
        "5": ("Different Models", example_different_models),
        "6": ("Custom Configuration", example_custom_config),
        "7": ("OpenAI-Compatible Interface", example_openai_compatible),
        "8": ("Quick Ask Helper", example_quick_ask),
        "9": ("Quit", None),
    }
    
    while True:
        print("\n" + "-"*40)
        print("Select an example:")
        for key, (name, _) in examples.items():
            print(f"  {key}. {name}")
        
        choice = input("\nEnter choice: ").strip().lower()
        
        if choice == "9":
            print("\nGoodbye!")
            break
        
        if choice in examples:
            _, func = examples[choice]
            if func:
                try:
                    func()
                except KeyboardInterrupt:
                    print("\n\nInterrupted!")
                except Exception as e:
                    print(f"\nError: {e}")
        else:
            print("Invalid choice!")


if __name__ == "__main__":
    main()
