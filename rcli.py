#!/usr/bin/env python3
"""
rcli.py - A command-line HTTP client built on top of requests library

Features:
1. Supports GET, POST, PUT, DELETE HTTP methods
2. Session persistence with cookie storage
3. Colorful and formatted JSON output
4. Detailed request/response information display
5. Comprehensive error handling
"""

import argparse
import json
import logging
import os
import sys
import time
import typing
from typing import Dict, Optional, Any, List
from urllib.parse import urlparse

import requests
from requests import Session, Response, exceptions


# ANSI color codes for terminal output
class Colors:
    """ANSI color codes for terminal output formatting"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


class SessionManager:
    """
    Manages HTTP session persistence with cookie storage
    
    Attributes:
        session_file: Path to the session file for cookie storage
        session: requests.Session object for making HTTP requests
    """
    def __init__(self, session_file: str = ".rcli_session"):
        self.session_file = session_file
        self.session = Session()
        self._load_session()

    def _load_session(self) -> None:
        """Load saved cookies from session file if it exists"""
        try:
            if os.path.exists(self.session_file):
                with open(self.session_file, 'r', encoding='utf-8') as f:
                    cookies = json.load(f)
                    self.session.cookies.update(cookies)
                logging.debug(f"Loaded session cookies from {self.session_file}")
        except Exception as e:
            logging.warning(f"Failed to load session: {str(e)}")

    def _save_session(self) -> None:
        """Save current cookies to session file"""
        try:
            cookies = requests.utils.dict_from_cookiejar(self.session.cookies)
            with open(self.session_file, 'w', encoding='utf-8') as f:
                json.dump(cookies, f, indent=2)
            logging.debug(f"Saved session cookies to {self.session_file}")
        except Exception as e:
            logging.warning(f"Failed to save session: {str(e)}")

    def clear_session(self) -> None:
        """Clear saved session file and reset current session"""
        try:
            if os.path.exists(self.session_file):
                os.remove(self.session_file)
                logging.info(f"Cleared session file {self.session_file}")
            self.session.cookies.clear()
        except Exception as e:
            logging.error(f"Failed to clear session: {str(e)}")

    def request(
        self,
        method: str,
        url: str,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: int = 30
    ) -> Response:
        """
        Make an HTTP request and automatically save session cookies
        
        Args:
            method: HTTP method to use (GET, POST, PUT, DELETE)
            url: Target URL for the request
            data: Request payload data
            json: JSON payload data
            headers: Custom request headers
            timeout: Request timeout in seconds
            
        Returns:
            requests.Response object containing the response
            
        Raises:
            requests.exceptions.RequestException: If request fails
        """
        try:
            response = self.session.request(
                method=method,
                url=url,
                data=data,
                json=json,
                headers=headers,
                timeout=timeout
            )
            self._save_session()
            return response
        except exceptions.RequestException as e:
            raise e


class ResponseFormatter:
    """
    Formats HTTP responses for beautiful terminal output
    """
    @staticmethod
    def format_request(method: str, url: str, headers: Optional[Dict[str, str]] = None, data: Optional[Any] = None) -> str:
        """
        Format request information for display
        
        Args:
            method: HTTP method
            url: Request URL
            headers: Request headers
            data: Request payload
            
        Returns:
            Formatted request information string
        """
        output = [f"{Colors.BOLD}{Colors.OKBLUE}=== Request ==={Colors.ENDC}"]
        output.append(f"{Colors.BOLD}Method:{Colors.ENDC} {method.upper()}")
        output.append(f"{Colors.BOLD}URL:{Colors.ENDC} {url}")
        
        if headers:
            output.append(f"\n{Colors.BOLD}Headers:{Colors.ENDC}")
            for key, value in sorted(headers.items()):
                output.append(f"  {key}: {value}")
        
        if data:
            output.append(f"\n{Colors.BOLD}Body:{Colors.ENDC}")
            try:
                formatted_data = json.dumps(data, indent=2)
                output.append(formatted_data)
            except (TypeError, ValueError):
                output.append(str(data))
        
        return "\n".join(output)

    @staticmethod
    def format_response(response: Response) -> str:
        """
        Format response information for display with color highlighting
        
        Args:
            response: requests.Response object
            
        Returns:
            Formatted response information string
        """
        output = [f"\n{Colors.BOLD}{Colors.OKGREEN}=== Response ==={Colors.ENDC}"]
        
        # Status code with color
        status_color = Colors.OKGREEN if 200 <= response.status_code < 300 else Colors.FAIL if 400 <= response.status_code < 600 else Colors.WARNING
        output.append(f"{Colors.BOLD}Status:{Colors.ENDC} {status_color}{response.status_code} {response.reason}{Colors.ENDC}")
        
        # Response time
        elapsed = response.elapsed.total_seconds() * 1000
        output.append(f"{Colors.BOLD}Time Elapsed:{Colors.ENDC} {elapsed:.2f}ms")
        
        # Headers
        output.append(f"\n{Colors.BOLD}Headers:{Colors.ENDC}")
        for key, value in sorted(response.headers.items()):
            output.append(f"  {key}: {value}")
        
        # Response content
        output.append(f"\n{Colors.BOLD}Body:{Colors.ENDC}")
        try:
            content_type = response.headers.get('content-type', '')
            if 'application/json' in content_type:
                json_data = response.json()
                # Generate properly formatted JSON string without double escaping
                formatted_json_str = json.dumps(json_data, indent=2)
                formatted_json = ResponseFormatter._colorize_json(formatted_json_str)
                output.append(formatted_json)
            else:
                output.append(response.text[:2000] + ("..." if len(response.text) > 2000 else ""))
        except (TypeError, ValueError) as e:
            logging.debug(f"Failed to parse JSON: {str(e)}")
            output.append(response.text[:2000] + ("..." if len(response.text) > 2000 else ""))
        
        return "\n".join(output)

    @staticmethod
    def _colorize_json(json_str: str) -> str:
        """
        Add ANSI color highlighting to JSON string
        
        Args:
            json_str: Raw JSON string
            
        Returns:
            Colorized JSON string for terminal output
        """
        # Color mappings for different JSON elements
        colors = {
            'keys': Colors.OKBLUE,
            'strings': Colors.OKGREEN,
            'numbers': Colors.WARNING,
            'booleans': Colors.HEADER,
            'null': Colors.FAIL
        }

        import re

        # Pattern for JSON keys: "key":
        key_pattern = r'"([^"]*)":'
        # Pattern for JSON strings: "value"
        string_pattern = r':\s*"([^"]*)"'
        # Pattern for booleans and null
        bool_null_pattern = r'\b(true|false|null)\b'
        # Pattern for numbers
        number_pattern = r'\b[-+]?\d*\.?\d+([eE][-+]?\d+)?\b'

        # Process keys first
        colored = re.sub(
            key_pattern,
            lambda match: f'{colors["keys"]}"{match.group(1)}"{Colors.ENDC}:',
            json_str
        )
        
        # Process strings
        colored = re.sub(
            string_pattern,
            lambda match: f': {colors["strings"]}"{match.group(1)}"{Colors.ENDC}',
            colored
        )
        
        # Process booleans and null
        colored = re.sub(
            bool_null_pattern,
            lambda match: f'{colors["booleans"] if match.group(1) in ("true", "false") else colors["null"]}{match.group(1)}{Colors.ENDC}',
            colored
        )
        
        # Process numbers (make sure they're not inside strings)
        def replace_number(match):
            # Check if match is inside quotes
            before = colored[:match.start()]
            after = colored[match.end():]
            if before.count('"') % 2 == 0 and after.count('"') % 2 == 0:
                return f'{colors["numbers"]}{match.group(0)}{Colors.ENDC}'
            return match.group(0)
        
        colored = re.sub(number_pattern, replace_number, colored)

        return colored


class HTTPClient:
    """
    Main HTTP client class that orchestrates request sending and response handling
    """
    def __init__(self):
        self.session_manager = SessionManager()
        self.formatter = ResponseFormatter()
        logging.basicConfig(
            level=logging.INFO,
            format='%(levelname)s: %(message)s'
        )

    def validate_url(self, url: str) -> bool:
        """
        Validate if the provided URL is properly formatted
        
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

    def run(self, args: argparse.Namespace) -> None:
        """
        Run the HTTP client with provided command line arguments
        
        Args:
            args: Parsed command line arguments
        """
        # Handle clear session command
        if args.clear_session:
            self.session_manager.clear_session()
            print(f"{Colors.OKGREEN}Session cleared successfully{Colors.ENDC}")
            return

        # Validate URL
        if not self.validate_url(args.url):
            logging.error(f"Invalid URL: {args.url}. Please provide a valid URL with scheme (http/https)")
            sys.exit(1)

        # Parse data if provided
        data = None
        if args.data:
            try:
                # Handle both single-quoted and double-quoted JSON from command line
                json_input = args.data
                
                # PowerShell tends to strip quotes, so we need to handle unquoted keys and values
                import re
                # Add double quotes around unquoted keys
                # Match word characters followed by colon at start of object or after comma
                # Handle both start of string and after punctuation
                json_input = re.sub(r'(?<![\"])(\b\w+\b)(?=\s*:)', r'"\1"', json_input)
                # Add double quotes around string values that don't have them
                # Match values after colon that look like strings but don't have quotes
                json_input = re.sub(r':\s*(\b[^\d{}\[\],]+\b)(?=[\s,}\]])', r': "\1"', json_input)
                
                # Replace single quotes with double quotes if the JSON seems to use single quotes
                if "'" in json_input and '{"' not in json_input:
                    json_input = json_input.replace("'", '"')
                    
                data = json.loads(json_input)
            except json.JSONDecodeError as e:
                logging.error(f"Invalid JSON data: {str(e)}")
                logging.debug(f"Input received: {repr(args.data)}")
                logging.debug(f"Processed input: {repr(json_input)}")
                sys.exit(1)

        # Parse headers if provided
        headers = {}
        if args.header:
            for header in args.header:
                try:
                    key, value = header.split(':', 1)
                    headers[key.strip()] = value.strip()
                except ValueError:
                    logging.error(f"Invalid header format: {header}. Use 'Key: Value' format")
                    sys.exit(1)

        try:
            # Show request information
            print(self.formatter.format_request(args.method, args.url, headers, data))

            # Send request
            start_time = time.time()
            # Use json parameter instead of data for JSON payloads
            request_kwargs = {
                'method': args.method,
                'url': args.url,
                'headers': headers,
                'timeout': args.timeout
            }
            
            if data is not None:
                if isinstance(data, dict):
                    request_kwargs['json'] = data
                else:
                    request_kwargs['data'] = data
            
            response = self.session_manager.request(**request_kwargs)

            # Show response information
            print(self.formatter.format_response(response))

            # Exit with appropriate code
            if 400 <= response.status_code < 600:
                sys.exit(1)

        except exceptions.Timeout:
            logging.error(f"Request timed out after {args.timeout} seconds")
            sys.exit(1)
        except exceptions.ConnectionError:
            logging.error("Failed to connect to the server. Please check your network connection and URL")
            sys.exit(1)
        except exceptions.SSLError:
            logging.error("SSL certificate verification failed. Try using HTTP instead of HTTPS if needed")
            sys.exit(1)
        except exceptions.RequestException as e:
            logging.error(f"Request failed: {str(e)}")
            sys.exit(1)


def main() -> None:
    """Main entry point for the rcli tool"""
    parser = argparse.ArgumentParser(
        description="rcli - A command-line HTTP client built on requests library",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )

    # Global arguments
    parser.add_argument('--clear-session', action='store_true', help='Clear saved session cookies')
    parser.add_argument('-v', '--verbose', action='store_true', help='Enable verbose logging')
    
    # Request arguments
    request_group = parser.add_argument_group('request arguments')
    request_group.add_argument('-u', '--url', help='Target URL for the request')
    request_group.add_argument('-m', '--method', default='GET', choices=['GET', 'POST', 'PUT', 'DELETE'], help='HTTP method to use')

    # Optional arguments
    request_group.add_argument('-d', '--data', help='JSON payload for POST/PUT requests')
    request_group.add_argument('-H', '--header', action='append', help='Custom headers in format "Key: Value" (can be used multiple times)')
    request_group.add_argument('-t', '--timeout', type=int, default=30, help='Request timeout in seconds')

    args = parser.parse_args()

    # Set logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Validate required arguments
    if not args.clear_session and not args.url:
        parser.error("the following arguments are required: -u/--url unless using --clear-session")

    # Create and run client
    client = HTTPClient()
    client.run(args)


if __name__ == "__main__":
    main()