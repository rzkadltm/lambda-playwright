"""
AWS Lambda function for web scraping with Playwright.
Supports multiple endpoints: /visit and /render-html
"""

import asyncio
import json
import traceback
from enum import Enum
from typing import Any, Dict, Optional

from playwright_service import PlaywrightService


class Endpoint(Enum):
    """Supported Lambda endpoints."""

    VISIT = "/visit"
    RENDER_HTML = "/render-html"

    @classmethod
    def from_path(cls, path: str) -> Optional["Endpoint"]:
        """Get Endpoint enum from path string or return None."""
        try:
            normalized_path = path if path.startswith("/") else f"/{path}"
            for endpoint in cls:
                if endpoint.value == normalized_path:
                    return endpoint
            return None
        except (AttributeError, TypeError):
            return None

    @classmethod
    def get_valid_endpoints(cls) -> str:
        """Get comma-separated list of valid endpoint names."""
        return ", ".join(e.value for e in cls)


class RequestValidator:
    """Validates and extracts parameters from Lambda event."""

    @staticmethod
    def parse_event_body(event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse Lambda event to extract body.

        Args:
            event: Lambda event object

        Returns:
            Parsed body as dictionary
        """
        if "body" in event:
            # Function URL invocation - body is a JSON string
            return json.loads(event["body"])
        else:
            # Direct invocation from AWS console or SDK
            return event

    @staticmethod
    def validate_visit_request(
        body: Dict[str, Any],
    ) -> tuple[Optional[str], Optional[Dict]]:
        """
        Validate /visit endpoint request.

        Returns:
            Tuple of (error_message, validated_params)
        """
        url = body.get("url")
        if not url:
            return "Missing required parameter: url", None

        params = {
            "url": url,
            "options": {
                "headers": body.get("headers"),
                "cookies": body.get("cookies"),
                "user_agent": body.get("user_agent"),
                "actions": body.get("actions"),
                "max_retries": body.get("max_retries", 3),
                "timeout_ms": body.get("timeout_ms", 60000),
                "wait_for_network_idle": body.get("wait_for_network_idle", True),
                "scroll_to_bottom": body.get("scroll_to_bottom", True),
            },
        }
        return None, params

    @staticmethod
    def validate_render_html_request(
        body: Dict[str, Any],
    ) -> tuple[Optional[str], Optional[Dict]]:
        """
        Validate /render-html endpoint request.

        Returns:
            Tuple of (error_message, validated_params)
        """
        html_content = body.get("html_content")
        if not html_content:
            return "Missing required parameter: html_content", None

        params = {
            "html_content": html_content,
            "options": {
                "actions": body.get("actions"),
                "max_retries": body.get("max_retries", 3),
                "timeout_ms": body.get("timeout_ms", 60000),
                "wait_for_network_idle": body.get("wait_for_network_idle", True),
                "scroll_to_bottom": body.get("scroll_to_bottom", False),
            },
        }
        return None, params


class EndpointHandler:
    """Handles processing for different endpoints."""

    def __init__(self, playwright_service: PlaywrightService):
        self.service = playwright_service

    async def handle_visit(self, url: str, options: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle /visit endpoint - visit a URL and return HTML.

        Args:
            url: The URL to visit
            options: Configuration options

        Returns:
            Result dictionary with HTML content
        """
        result = await self.service.visit_page(
            url=url,
            headers=options.get("headers"),
            cookies=options.get("cookies"),
            user_agent=options.get("user_agent"),
            actions=options.get("actions"),
            max_retries=options.get("max_retries", 3),
            timeout_ms=options.get("timeout_ms", 60000),
            wait_for_network_idle=options.get("wait_for_network_idle", True),
            scroll_to_bottom=options.get("scroll_to_bottom", True),
        )
        return result

    async def handle_render_html(
        self, html_content: str, options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Handle /render-html endpoint - render HTML content and return final HTML.

        Args:
            html_content: HTML content to render
            options: Configuration options

        Returns:
            Result dictionary with rendered HTML content
        """
        result = await self.service.render_html(
            html_content=html_content,
            actions=options.get("actions"),
            max_retries=options.get("max_retries", 3),
            timeout_ms=options.get("timeout_ms", 60000),
            wait_for_network_idle=options.get("wait_for_network_idle", True),
            scroll_to_bottom=options.get("scroll_to_bottom", False),
        )
        return result


class ResponseBuilder:
    """Builds HTTP responses for Lambda."""

    @staticmethod
    def success(data: Dict[str, Any], message: str = "Success") -> Dict[str, Any]:
        """Build a success response."""
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"message": message, **data}),
        }

    @staticmethod
    def error(
        status_code: int, error_type: str, message: str, traceback_str: str = None
    ) -> Dict[str, Any]:
        """Build an error response."""
        body = {"error": error_type, "message": message}
        if traceback_str:
            body["traceback"] = traceback_str

        return {
            "statusCode": status_code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body),
        }


async def main(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Main async function to handle Lambda events.

    Args:
        event: Lambda event object

    Returns:
        HTTP response dict with statusCode, headers, and body
    """
    try:
        print("Event received:", json.dumps(event))

        body = RequestValidator.parse_event_body(event)

        raw_path = body.get("rawPath") or event.get("rawPath", "/visit")
        endpoint = Endpoint.from_path(raw_path)

        if not endpoint:
            return ResponseBuilder.error(
                status_code=400,
                error_type="InvalidEndpoint",
                message=f"Invalid endpoint '{raw_path}'. Valid endpoints: {Endpoint.get_valid_endpoints()}",
            )

        print(f"Processing endpoint: {endpoint.value}")

        validator = RequestValidator()
        if endpoint == Endpoint.VISIT:
            error_msg, params = validator.validate_visit_request(body)
        elif endpoint == Endpoint.RENDER_HTML:
            error_msg, params = validator.validate_render_html_request(body)
        else:
            return ResponseBuilder.error(
                status_code=400,
                error_type="UnsupportedEndpoint",
                message=f"Endpoint {endpoint.value} is not yet implemented",
            )

        if error_msg:
            return ResponseBuilder.error(
                status_code=400, error_type="ValidationError", message=error_msg
            )

        print(
            f"Parameters: {json.dumps({k: v for k, v in params.items() if k != 'html_content'})}"
        )
        if "html_content" in params:
            print(f"HTML content length: {len(params['html_content'])} characters")

        playwright_service = PlaywrightService(headless=True, lambda_mode=True)
        try:
            await playwright_service.start()

            handler = EndpointHandler(playwright_service)

            if endpoint == Endpoint.VISIT:
                result = await handler.handle_visit(
                    url=params["url"], options=params["options"]
                )
                response_data = {
                    "url": result["url"],
                    "attempt": result["attempt"],
                    "html": result["html"],
                    "html_content_length": len(result["html"]),
                }
                message = "Content retrieved successfully"

            elif endpoint == Endpoint.RENDER_HTML:
                result = await handler.handle_render_html(
                    html_content=params["html_content"], options=params["options"]
                )
                response_data = {
                    "attempt": result["attempt"],
                    "html": result["html"],
                    "html_content_length": len(result["html"]),
                    "html_original_length": len(params["html_content"]),
                }
                message = "HTML rendered successfully"

            print(
                f"Success: HTML content length = {response_data['html_content_length']} characters"
            )
            return ResponseBuilder.success(response_data, message)

        finally:
            await playwright_service.stop()

    except json.JSONDecodeError as e:
        return ResponseBuilder.error(
            status_code=400,
            error_type="JSONDecodeError",
            message=f"Invalid JSON in request body: {str(e)}",
        )
    except Exception as e:
        tb = traceback.format_exc()
        print(f"Error occurred: {tb}")
        return ResponseBuilder.error(
            status_code=500,
            error_type=type(e).__name__,
            message=str(e),
            traceback_str=tb,
        )


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    AWS Lambda handler function.

    Args:
        event: Lambda event object
        context: Lambda context object

    Returns:
        HTTP response dict
    """
    print("Lambda context:", context)
    print("Lambda event:", event)
    return asyncio.run(main(event))
