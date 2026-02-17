"""
OAuth authentication module for OpenAI ChatGPT Codex backend

Implements PKCE-based OAuth flow compatible with OpenAI's Codex CLI.
"""

import base64
import hashlib
import json
import secrets
import time
import webbrowser
from dataclasses import dataclass
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional, Tuple
from urllib.parse import urlencode, urlparse, parse_qs

import requests

from .constants import (
    CLIENT_ID,
    AUTHORIZE_URL,
    TOKEN_URL,
    REDIRECT_URI,
    SCOPE,
    JWT_CLAIM_PATH,
    ERROR_MESSAGES,
)
from .types import TokenInfo, PKCEPair, AuthorizationFlow
from .logger import get_logger

logger = get_logger(__name__)


def generate_pkce() -> PKCEPair:
    """
    Generate PKCE challenge and verifier pair.
    
    Uses S256 method (SHA-256 hash of verifier) as required by OpenAI.
    
    Returns:
        PKCEPair with challenge and verifier
    """
    # Generate random verifier (43-128 characters, URL-safe)
    verifier = secrets.token_urlsafe(64)
    
    # Generate challenge: SHA-256 hash of verifier, base64url encoded
    challenge_bytes = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(challenge_bytes).decode().rstrip('=')
    
    return PKCEPair(challenge=challenge, verifier=verifier)


def create_state() -> str:
    """
    Generate a random state value for OAuth security.
    
    Returns:
        Random hex string
    """
    return secrets.token_hex(16)


def decode_jwt(token: str) -> Optional[dict]:
    """
    Decode a JWT token to extract payload.
    
    Args:
        token: JWT token string
        
    Returns:
        Decoded payload dictionary or None if invalid
    """
    try:
        parts = token.split('.')
        if len(parts) != 3:
            return None
        
        # Decode payload (second part)
        payload = parts[1]
        # Add padding if needed
        padding = 4 - len(payload) % 4
        if padding != 4:
            payload += '=' * padding
        
        decoded = base64.urlsafe_b64decode(payload)
        return json.loads(decoded)
    except Exception as e:
        logger.debug(f"Failed to decode JWT: {e}")
        return None


def extract_account_id(token: str) -> Optional[str]:
    """
    Extract ChatGPT account ID from JWT access token.
    
    Args:
        token: JWT access token
        
    Returns:
        ChatGPT account ID or None if not found
    """
    payload = decode_jwt(token)
    if not payload:
        return None
    
    try:
        return payload.get(JWT_CLAIM_PATH, {}).get('chatgpt_account_id')
    except (AttributeError, TypeError):
        return None


def create_authorization_flow() -> AuthorizationFlow:
    """
    Create OAuth authorization flow with PKCE.
    
    Returns:
        AuthorizationFlow with PKCE pair, state, and authorization URL
    """
    pkce = generate_pkce()
    state = create_state()
    
    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPE,
        "code_challenge": pkce.challenge,
        "code_challenge_method": "S256",
        "state": state,
        "id_token_add_organizations": "true",
        "codex_cli_simplified_flow": "true",
        "originator": "codex_cli_rs",
    }
    
    url = f"{AUTHORIZE_URL}?{urlencode(params)}"
    
    return AuthorizationFlow(pkce=pkce, state=state, url=url)


def exchange_authorization_code(
    code: str,
    verifier: str,
    redirect_uri: str = REDIRECT_URI
) -> Optional[TokenInfo]:
    """
    Exchange authorization code for access and refresh tokens.
    
    Args:
        code: Authorization code from OAuth callback
        verifier: PKCE verifier
        redirect_uri: OAuth redirect URI
        
    Returns:
        TokenInfo on success, None on failure
    """
    data = {
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "code": code,
        "code_verifier": verifier,
        "redirect_uri": redirect_uri,
    }
    
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    
    try:
        response = requests.post(TOKEN_URL, data=data, headers=headers)
        
        if not response.ok:
            logger.error(f"Token exchange failed: {response.status_code} {response.text}")
            return None
        
        json_data = response.json()
        
        if not all(k in json_data for k in ['access_token', 'refresh_token', 'expires_in']):
            logger.error(f"Token response missing required fields: {json_data.keys()}")
            return None
        
        access_token = json_data['access_token']
        account_id = extract_account_id(access_token)
        
        return TokenInfo(
            access_token=access_token,
            refresh_token=json_data['refresh_token'],
            expires_at=int(time.time() * 1000) + (json_data['expires_in'] * 1000),
            account_id=account_id,
        )
    except Exception as e:
        logger.error(f"Token exchange error: {e}")
        return None


def refresh_access_token(refresh_token: str) -> Optional[TokenInfo]:
    """
    Refresh access token using refresh token.
    
    Args:
        refresh_token: Refresh token
        
    Returns:
        TokenInfo on success, None on failure
    """
    data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": CLIENT_ID,
    }
    
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    
    try:
        response = requests.post(TOKEN_URL, data=data, headers=headers)
        
        if not response.ok:
            logger.error(f"Token refresh failed: {response.status_code} {response.text}")
            return None
        
        json_data = response.json()
        
        if not all(k in json_data for k in ['access_token', 'refresh_token', 'expires_in']):
            logger.error(f"Token refresh response missing required fields: {json_data.keys()}")
            return None
        
        access_token = json_data['access_token']
        account_id = extract_account_id(access_token)
        
        return TokenInfo(
            access_token=access_token,
            refresh_token=json_data['refresh_token'],
            expires_at=int(time.time() * 1000) + (json_data['expires_in'] * 1000),
            account_id=account_id,
        )
    except Exception as e:
        logger.error(f"Token refresh error: {e}")
        return None


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """HTTP request handler for OAuth callback"""
    
    # Class variables to store state
    state: str = ""
    callback_received = False
    auth_code: Optional[str] = None
    
    def log_message(self, format, *args):
        """Suppress default logging"""
        pass
    
    def do_GET(self):
        """Handle GET request (OAuth callback)"""
        parsed = urlparse(self.path)
        
        if parsed.path != "/auth/callback":
            self.send_error(404, "Not found")
            return
        
        query = parse_qs(parsed.query)
        
        # Validate state
        if query.get("state", [None])[0] != self.state:
            self.send_error(400, "State mismatch")
            return
        
        code = query.get("code", [None])[0]
        if not code:
            self.send_error(400, "Missing authorization code")
            return
        
        # Store the code
        OAuthCallbackHandler.auth_code = code
        OAuthCallbackHandler.callback_received = True
        
        # Send success response
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        
        # Success HTML
        html = """<!DOCTYPE html>
<html>
<head><title>Authentication Successful</title></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; 
             display: flex; justify-content: center; align-items: center; height: 100vh; 
             margin: 0; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);">
    <div style="background: white; padding: 40px; border-radius: 16px; text-align: center; box-shadow: 0 10px 40px rgba(0,0,0,0.2);">
        <h1 style="color: #10a37f; margin-bottom: 10px;">✓ Authentication Successful</h1>
        <p style="color: #666; font-size: 16px;">You can close this window and return to your application.</p>
    </div>
</body>
</html>"""
        self.wfile.write(html.encode())


class OAuthManager:
    """
    Manages OAuth authentication flow for OpenAI ChatGPT Codex.
    
    Example:
        >>> auth = OAuthManager()
        >>> if not auth.is_authenticated():
        ...     auth.authenticate()
        >>> # Now use auth.access_token for API calls
    """
    
    def __init__(self, token_storage_path: Optional[str] = None):
        """
        Initialize OAuth manager.
        
        Args:
            token_storage_path: Path to store tokens (default: ~/.opencode/codex-tokens.json)
        """
        import os
        self.token_storage_path = token_storage_path or os.path.expanduser(
            "~/.opencode/codex-tokens.json"
        )
        self._token_info: Optional[TokenInfo] = None
        self._load_tokens()
    
    def _load_tokens(self) -> None:
        """Load tokens from storage"""
        try:
            if self.token_storage_path:
                import os
                if os.path.exists(self.token_storage_path):
                    with open(self.token_storage_path, 'r') as f:
                        data = json.load(f)
                    self._token_info = TokenInfo(
                        access_token=data['access_token'],
                        refresh_token=data['refresh_token'],
                        expires_at=data['expires_at'],
                        account_id=data.get('account_id'),
                    )
                    logger.debug("Loaded tokens from storage")
        except Exception as e:
            logger.debug(f"Failed to load tokens: {e}")
            self._token_info = None
    
    def _save_tokens(self) -> None:
        """Save tokens to storage"""
        if not self._token_info or not self.token_storage_path:
            return
        
        try:
            import os
            os.makedirs(os.path.dirname(self.token_storage_path), exist_ok=True)
            
            data = {
                'access_token': self._token_info.access_token,
                'refresh_token': self._token_info.refresh_token,
                'expires_at': self._token_info.expires_at,
                'account_id': self._token_info.account_id,
            }
            
            with open(self.token_storage_path, 'w') as f:
                json.dump(data, f, indent=2)
            
            logger.debug("Saved tokens to storage")
        except Exception as e:
            logger.warning(f"Failed to save tokens: {e}")
    
    @property
    def token_info(self) -> Optional[TokenInfo]:
        """Get current token info"""
        return self._token_info
    
    @property
    def access_token(self) -> Optional[str]:
        """Get current access token"""
        return self._token_info.access_token if self._token_info else None
    
    @property
    def account_id(self) -> Optional[str]:
        """Get ChatGPT account ID"""
        return self._token_info.account_id if self._token_info else None
    
    def is_authenticated(self) -> bool:
        """
        Check if currently authenticated with valid tokens.
        
        Returns:
            True if authenticated with non-expired tokens
        """
        if not self._token_info:
            return False
        
        if self._token_info.is_expired:
            # Try to refresh
            return self._refresh_if_needed()
        
        return True
    
    def _refresh_if_needed(self) -> bool:
        """Refresh token if expired"""
        if not self._token_info:
            return False
        
        if not self._token_info.is_expired:
            return True
        
        logger.info("Token expired, refreshing...")
        new_token = refresh_access_token(self._token_info.refresh_token)
        
        if new_token:
            self._token_info = new_token
            self._save_tokens()
            return True
        
        logger.warning("Token refresh failed")
        return False
    
    def authenticate(
        self,
        open_browser: bool = True,
        timeout: int = 300,
        port: int = 1455
    ) -> bool:
        """
        Perform OAuth authentication flow.
        
        Args:
            open_browser: Whether to automatically open browser
            timeout: Timeout in seconds for authentication
            port: Port for local callback server
            
        Returns:
            True if authentication successful
        """
        flow = create_authorization_flow()
        
        print(f"\n{'='*60}")
        print("OpenAI ChatGPT Codex Authentication")
        print('='*60)
        print(f"\nOpening browser for authentication...")
        print(f"If the browser doesn't open, visit this URL:\n\n{flow.url}\n")
        
        # Set up callback handler
        OAuthCallbackHandler.state = flow.state
        OAuthCallbackHandler.callback_received = False
        OAuthCallbackHandler.auth_code = None
        
        server = None
        try:
            # Start local server
            server = HTTPServer(('127.0.0.1', port), OAuthCallbackHandler)
            server.timeout = 1  # Check for shutdown every second
            
            # Open browser
            if open_browser:
                try:
                    webbrowser.open(flow.url)
                except Exception as e:
                    logger.warning(f"Failed to open browser: {e}")
            
            print(f"Waiting for authentication (timeout: {timeout}s)...")
            
            # Wait for callback
            start_time = time.time()
            while time.time() - start_time < timeout:
                server.handle_request()  # Handle one request
                
                if OAuthCallbackHandler.callback_received:
                    break
            
            if not OAuthCallbackHandler.auth_code:
                print("\nAuthentication timed out or was cancelled.")
                return False
            
            # Exchange code for tokens
            print("\nExchanging authorization code for tokens...")
            token_info = exchange_authorization_code(
                OAuthCallbackHandler.auth_code,
                flow.pkce.verifier
            )
            
            if not token_info:
                print(ERROR_MESSAGES["AUTHENTICATION_FAILED"])
                return False
            
            self._token_info = token_info
            self._save_tokens()
            
            print(f"\n✓ Authentication successful!")
            print(f"  Account ID: {token_info.account_id}")
            print(f"  Expires in: {token_info.expires_in_seconds // 60} minutes")
            
            return True
            
        except OSError as e:
            if "Address already in use" in str(e) or e.errno == 10048:
                print(f"\nPort {port} is already in use.")
                print("Another authentication may be in progress.")
                print(f"\nVisit this URL manually:\n{flow.url}")
                print(f"\nThen paste the callback URL here:")
                
                # Manual mode
                callback_url = input("> ").strip()
                parsed = urlparse(callback_url)
                query = parse_qs(parsed.query)
                code = query.get("code", [None])[0]
                
                if code:
                    token_info = exchange_authorization_code(code, flow.pkce.verifier)
                    if token_info:
                        self._token_info = token_info
                        self._save_tokens()
                        return True
            
            logger.error(f"Server error: {e}")
            return False
            
        finally:
            if server:
                server.server_close()
        
        return False
    
    def logout(self) -> None:
        """Clear stored authentication"""
        self._token_info = None
        
        if self.token_storage_path:
            import os
            try:
                if os.path.exists(self.token_storage_path):
                    os.remove(self.token_storage_path)
            except Exception as e:
                logger.warning(f"Failed to remove token file: {e}")
        
        print("Logged out successfully.")
    
    def ensure_valid_token(self) -> str:
        """
        Ensure we have a valid access token.
        
        Returns:
            Valid access token
            
        Raises:
            RuntimeError: If not authenticated and refresh fails
        """
        if not self._token_info:
            raise RuntimeError(ERROR_MESSAGES["NOT_AUTHENTICATED"])
        
        if self._token_info.is_expired:
            if not self._refresh_if_needed():
                raise RuntimeError(ERROR_MESSAGES["TOKEN_REFRESH_FAILED"])
        
        return self._token_info.access_token
