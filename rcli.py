#!/usr/bin/env python3
"""
rcli - A command-line HTTP client built on top of requests library.

Features:
    - Support GET, POST, PUT, DELETE HTTP methods
    - Session persistence with cookie storage
    - Beautiful colored output for JSON responses
    - Detailed request and response information
    - Robust error handling
"""

import argparse
import json
import logging
import os
import sys
import time
from typing import Dict, Optional, Any, Union
from urllib.parse import urlparse

import requests
from requests import Session, Response, RequestException
from requests.cookies import RequestsCookieJar


__version__ = "1.0.0"
__author__ = "rcli Team"

# ANSI color codes
COLORS = {
    'red': '\033[31m',
    'green': '\033[32m',
    'yellow': '\033[33m',
    'blue': '\033[34m',
    'magenta': '\033[35m',
    'cyan': '\033[36m',
    'white': '\033[37m',
    'reset': '\033[0m',
    'bold': '\033[1m'
}

# Session file path
SESSION_FILE = os.path.join(os.path.expanduser("~"), ".rcli_session")


class ColorFormatter:
    """
    Helper class to format text with ANSI color codes.
    """

    @staticmethod
    def colorize(text: str, color: str, bold: bool = False) -> str:
        """
        Colorize the given text with specified color.

        Args:
            text: Text to colorize
            color: Color name from COLORS dict
            bold: Whether to make text bold

        Returns:
            Colorized text
        """
        if not sys.stdout.isatty():
            return text

        color_code = COLORS.get(color, COLORS['white'])
        bold_code = COLORS['bold'] if bold else ''
        return f"{bold_code}{color_code}{text}{COLORS['reset']}"


class SessionManager:
    """
    Manages HTTP session persistence with cookie storage.
    """

    @staticmethod
    def load_session() -> Session:
        """
        Load saved session from file.

        Returns:
            Session object with saved cookies
        """
        session = Session()

        if os.path.exists(SESSION_FILE):
            try:
                with open(SESSION_FILE, 'r', encoding='utf-8') as f:
                    cookie_data = json.load(f)
                    jar = RequestsCookieJar()
                    
                    for cookie in cookie_data:
                        jar.set(
                            cookie['name'],
                            cookie['value'],
                            domain=cookie.get('domain'),
                            path=cookie.get('path', '/'),
                            expires=cookie.get('expires'),
                            secure=cookie.get('secure', False),
                            httponly=cookie.get('httponly', False)
                        )
                    
                    session.cookies = jar
                    logging.debug("Loaded session cookies from file")
            except Exception as e:
                logging.warning(f"Failed to load session: {e}")

        return session

    @staticmethod
    def save_session(session: Session) -> None:
        """
        Save current session cookies to file.

        Args:
            session: Session object to save
        """
        try:
            cookie_data = []
            for cookie in session.cookies:
                cookie_data.append({
                    'name': cookie.name,
                    'value': cookie.value,
                    'domain': cookie.domain,
                    'path': cookie.path,
                    'expires': cookie.expires,
                    'secure': cookie.secure,
                    'httponly': cookie.has_nonstandard_attr('HttpOnly')
                })

            with open(SESSION_FILE, 'w', encoding='utf-8') as f:
                json.dump(cookie_data, f, indent=2)
            logging.debug("Session cookies saved to file")
        except Exception as e:
            logging.warning(f"Failed to save session: {e}")

    @staticmethod
    def clear_session() -> None:
        """
        Clear saved session file.
        """
        if os.path.exists(SESSION_FILE):
            try:
                os.remove(SESSION_FILE)
                print(ColorFormatter.colorize("Session cleared successfully", "green"))
            except Exception as e:
                logging.error(f"Failed to clear session: {e}")
                sys.exit(1)
        else:
            print(ColorFormatter.colorize("No session found to clear", "yellow"))


class HTTPClient:
    """
    HTTP client that handles making requests and processing responses.
    """

    def __init__(self, timeout: int = 10):
        """
        Initialize HTTP client.

        Args:
            timeout: Request timeout in seconds
        """
        self.timeout = timeout
        self.session = SessionManager.load_session()
        self.color_formatter = ColorFormatter()

    def _validate_url(self, url: str) -> bool:
        """
        Validate if the given URL is properly formatted.

        Args:
            url: URL to validate

        Returns:
            True if URL is valid, False otherwise
        """
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except ValueError:
            return False

    def _prepare_request(self, method: str, url: str,
                        headers: Optional[Dict[str, str]] = None,
                        data: Optional[Union[str, Dict[str, Any]]] = None) -> None:
        """
        Prepare and display request information.

        Args:
            method: HTTP method
            url: Request URL
            headers: Request headers
            data: Request body data
        """
        print("\n" + "="*80)
        print(self.color_formatter.colorize("REQUEST INFORMATION", "bold", True))
        print("-"*80)
        
        print(f"{self.color_formatter.colorize('Method:', 'cyan')} {method.upper()}")
        print(f"{self.color_formatter.colorize('URL:', 'cyan')} {url}")
        
        if headers:
            print(f"\n{self.color_formatter.colorize('Headers:', 'cyan')}")
            for key, value in headers.items():
                print(f"  {key}: {value}")
        
        if data:
            print(f"\n{self.color_formatter.colorize('Body:', 'cyan')}")
            if isinstance(data, dict):
                print(json.dumps(data, indent=2))
            else:
                print(data)
        print("="*80 + "\n")

    def _process_response(self, response: Response) -> None:
        """
        Process and display response information.

        Args:
            response: Response object from requests
        """
        print("="*80)
        print(self.color_formatter.colorize("RESPONSE INFORMATION", "bold", True))
        print("-"*80)
        
        # Status code
        status_color = "green" if 200 <= response.status_code < 300 else "red"
        status_text = f"{response.status_code} ({requests.status_codes._codes[response.status_code][0].upper()})"
        print(f"{self.color_formatter.colorize('Status:', 'cyan')} {self.color_formatter.colorize(status_text, status_color, True)}")
        
        # Time elapsed
        print(f"{self.color_formatter.colorize('Time Elapsed:', 'cyan')} {response.elapsed.total_seconds():.3f}s")
        
        # Size
        size = len(response.content)
        size_str = f"{size / 1024:.2f} KB" if size > 1024 else f"{size} B"
        print(f"{self.color_formatter.colorize('Size:', 'cyan')} {size_str}")
        
        # Headers
        print(f"\n{self.color_formatter.colorize('Headers:', 'cyan')}")
        for key, value in response.headers.items():
            print(f"  {key}: {value}")
        
        # Response content
        print(f"\n{self.color_formatter.colorize('Response Body:', 'cyan', True)}")
        try:
            content_type = response.headers.get('content-type', '')
            if 'application/json' in content_type:
                self._print_json_response(response.json())
            else:
                print(response.text[:2000] + ("..." if len(response.text) > 2000 else ""))
        except Exception:
            print(response.text[:2000] + ("..." if len(response.text) > 2000 else ""))
        
        print("="*80 + "\n")

    def _print_json_response(self, data: Any, indent: int = 2, level: int = 0) -> None:
        """
        Pretty print JSON data with syntax highlighting.

        Args:
            data: JSON data to print
            indent: Indentation spaces
            level: Current nesting level
        """
        indent_str = " " * indent * level

        if isinstance(data, dict):
            if level == 0:
                print("{")
            
            items = list(data.items())
            for i, (key, value) in enumerate(items):
                comma = "," if i < len(items) - 1 else ""
                print(f"{indent_str}  {self.color_formatter.colorize(f'\"{key}\"', 'yellow')}: ", end="")
                
                if isinstance(value, (dict, list)):
                    print()
                    self._print_json_response(value, indent, level + 1)
                    print(f"{indent_str}  {comma}")
                elif isinstance(value, str):
                    print(f"{self.color_formatter.colorize(f'\"{value}\"', 'green')}{comma}")
                elif isinstance(value, bool):
                    print(f"{self.color_formatter.colorize(str(value).lower(), 'magenta')}{comma}")
                elif isinstance(value, (int, float)):
                    print(f"{self.color_formatter.colorize(str(value), 'cyan')}{comma}")
                elif value is None:
                    print(f"{self.color_formatter.colorize('null', 'magenta')}{comma}")
            
            if level == 0:
                print("}")
                
        elif isinstance(data, list):
            if level == 0:
                print("[")
                
            items = data
            for i, value in enumerate(items):
                comma = "," if i < len(items) - 1 else ""
                
                if isinstance(value, (dict, list)):
                    print(f"{indent_str}  ")
                    self._print_json_response(value, indent, level + 1)
                    print(f"{indent_str}  {comma}")
                elif isinstance(value, str):
                    print(f"{indent_str}  {self.color_formatter.colorize(f'\"{value}\"', 'green')}{comma}")
                elif isinstance(value, bool):
                    print(f"{indent_str}  {self.color_formatter.colorize(str(value).lower(), 'magenta')}{comma}")
                elif isinstance(value, (int, float)):
                    print(f"{indent_str}  {self.color_formatter.colorize(str(value), 'cyan')}{comma}")
                elif value is None:
                    print(f"{indent_str}  {self.color_formatter.colorize('null', 'magenta')}{comma}")
                    
            if level == 0:
                print("]")
                
        else:
            if isinstance(data, str):
                print(self.color_formatter.colorize(f'\"{data}\"', 'green'))
            elif isinstance(data, bool):
                print(self.color_formatter.colorize(str(data).lower(), 'magenta'))
            elif isinstance(data, (int, float)):
                print(self.color_formatter.colorize(str(data), 'cyan'))
            elif data is None:
                print(self.color_formatter.colorize('null', 'magenta'))

    def make_request(self, method: str, url: str,
                    headers: Optional[Dict[str, str]] = None,
                    data: Optional[Union[str, Dict[str, Any]]] = None) -> None:
        """
        Make HTTP request and handle response.

        Args:
            method: HTTP method
            url: Request URL
            headers: Request headers
            data: Request body data
        """
        # Validate URL
        if not self._validate_url(url):
            logging.error(f"Invalid URL: {url}")
            sys.exit(1)

        # Prepare request
        self._prepare_request(method, url, headers, data)

        try:
            # Make request
            start_time = time.time()
            
            if method.upper() == 'GET':
                response = self.session.get(url, headers=headers, timeout=self.timeout)
            elif method.upper() == 'POST':
                if headers and 'application/json' in headers.get('Content-Type', ''):
                    response = self.session.post(url, json=data, headers=headers, timeout=self.timeout)
                else:
                    response = self.session.post(url, data=data, headers=headers, timeout=self.timeout)
            elif method.upper() == 'PUT':
                if headers and 'application/json' in headers.get('Content-Type', ''):
                    response = self.session.put(url, json=data, headers=headers, timeout=self.timeout)
                else:
                    response = self.session.put(url, data=data, headers=headers, timeout=self.timeout)
            elif method.upper() == 'DELETE':
                response = self.session.delete(url, headers=headers, timeout=self.timeout)
            else:
                logging.error(f"Unsupported HTTP method: {method}")
                sys.exit(1)

            # Raise exception for HTTP errors
            response.raise_for_status()

        except requests.exceptions.Timeout:
            logging.error(f"Request timed out after {self.timeout} seconds")
            sys.exit(1)
        except requests.exceptions.ConnectionError:
            logging.error("Failed to connect to server. Please check your network connection and URL.")
            sys.exit(1)
        except requests.exceptions.HTTPError as e:
            logging.error(f"HTTP Error occurred: {e}")
            sys.exit(1)
        except RequestException as e:
            logging.error(f"Request failed: {e}")
            sys.exit(1)

        # Save session
        SessionManager.save_session(self.session)

        # Process and display response
        self._process_response(response)


def main() -> None:
    """
    Main entry point for the CLI tool.
    """
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(levelname)s: %(message)s',
        handlers=[logging.StreamHandler()]
    )

    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description=f"rcli v{__version__} - A command-line HTTP client",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  rcli -u https://httpbin.org/get
  rcli -m POST -u https://httpbin.org/post -d '{"key": "value"}' -H "Content-Type: application/json"
  rcli -m PUT -u https://httpbin.org/put -d "param1=value1&param2=value2"
  rcli -m DELETE -u https://httpbin.org/delete
  rcli --clear-session
        """
    )

    parser.add_argument('-v', '--version', action='version', version=f'%(prog)s v{__version__}')
    parser.add_argument('-m', '--method', default='GET', help='HTTP method (default: GET)')
    parser.add_argument('-u', '--url', help='Request URL')
    parser.add_argument('-d', '--data', help='Request body data')
    parser.add_argument('-t', '--timeout', type=int, default=10, help='Request timeout in seconds (default: 10)')
    parser.add_argument('-H', '--header', action='append', help='Request headers (can be used multiple times)')
    parser.add_argument('--clear-session', action='store_true', help='Clear saved session cookies')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')

    args = parser.parse_args()

    # Set logging level
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    # Handle clear session
    if args.clear_session:
        SessionManager.clear_session()
        return
    
    # Check for URL if not clearing session
    if not args.url:
        parser.error("the following arguments are required: -u/--url (unless using --clear-session)")

    # Parse headers
    headers = {}
    if args.header:
        for header in args.header:
            try:
                key, value = header.split(':', 1)
                headers[key.strip()] = value.strip()
            except ValueError:
                logging.error(f"Invalid header format: {header}. Use 'Key: Value'")
                sys.exit(1)

    # Parse data
    data = None
    if args.data:
        # Try to parse as JSON first
        try:
            data = json.loads(args.data)
            if 'Content-Type' not in headers:
                headers['Content-Type'] = 'application/json'
        except json.JSONDecodeError:
            # Fallback to form data
            data = args.data
            if 'Content-Type' not in headers:
                headers['Content-Type'] = 'application/x-www-form-urlencoded'

    # Create client and make request
    client = HTTPClient(timeout=args.timeout)
    client.make_request(args.method, args.url, headers, data)


if __name__ == "__main__":
    main()