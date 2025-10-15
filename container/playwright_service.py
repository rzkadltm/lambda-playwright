"""
Playwright service for browser automation with Lambda support.
Supports visiting URLs and rendering HTML content.
"""

import os
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
)
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import (
    async_playwright,
)
import asyncio


class PlaywrightService:
    """Service for managing Playwright browser operations with Lambda support."""

    # Default configurations
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_TIMEOUT_MS = 60_000
    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    )
    DEFAULT_HEADERS = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }

    def __init__(self, headless: bool = True, lambda_mode: bool = False):
        """
        Initialize the PlaywrightService.

        Args:
            headless: Whether to run browser in headless mode
            lambda_mode: Whether running in AWS Lambda environment
        """
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.headless = headless
        self.lambda_mode = lambda_mode

    async def start(self):
        """Initialize Playwright and launch the browser."""
        self.playwright = await async_playwright().start()

        if self.lambda_mode:
            self.browser = await self._launch_lambda_browser()
        else:
            self.browser = await self._launch_local_browser()

        print("✅ Browser started and ready to use.")

    async def stop(self):
        """Close the browser and stop Playwright."""
        if self.browser:
            await self.browser.close()
            print("🧹 Browser closed.")
        if self.playwright:
            await self.playwright.stop()
            print("🧹 Playwright closed.")

    async def _launch_lambda_browser(self) -> Browser:
        """Launch browser with Lambda-specific configuration."""
        return await self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-gpu",
                "--no-sandbox",
                "--single-process",
                "--disable-dev-shm-usage",
                "--no-zygote",
                "--disable-setuid-sandbox",
                "--disable-accelerated-2d-canvas",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-networking",
                "--disable-background-timer-throttling",
                "--disable-client-side-phishing-detection",
                "--disable-component-update",
                "--disable-default-apps",
                "--disable-domain-reliability",
                "--disable-features=AudioServiceOutOfProcess",
                "--disable-hang-monitor",
                "--disable-ipc-flooding-protection",
                "--disable-popup-blocking",
                "--disable-prompt-on-repost",
                "--disable-renderer-backgrounding",
                "--disable-sync",
                "--force-color-profile=srgb",
                "--metrics-recording-only",
                "--mute-audio",
                "--no-pings",
                "--use-gl=swiftshader",
                "--window-size=1280,1696",
            ],
        )

    async def _launch_local_browser(self) -> Browser:
        """Launch browser with local development configuration."""
        return await self.playwright.chromium.launch(headless=self.headless)

    async def _create_context(
        self,
        headers: Optional[Dict] = None,
        cookies: Optional[Dict] = None,
        user_agent: Optional[str] = None,
    ) -> BrowserContext:
        """
        Create a new browser context with optional headers, cookies, and user agent.

        Args:
            headers: Optional HTTP headers
            cookies: Optional cookies
            user_agent: Optional custom user agent

        Returns:
            Browser context
        """
        context_options = {}

        if headers:
            context_options["extra_http_headers"] = headers

        if user_agent:
            context_options["user_agent"] = user_agent
        elif self.lambda_mode:
            context_options["user_agent"] = self.DEFAULT_USER_AGENT

        context = await self.browser.new_context(**context_options)

        # if cookies:
        #     await context.add_cookies(cookies)

        return context

    async def _perform_actions(self, page: Page, actions: List[Dict[str, Any]]):
        """
        Perform a list of actions on the page.

        Args:
            page: Playwright page object
            actions: List of action dictionaries
        """
        for action in actions:
            print(f"Performing action: {action}")
            action_type = action.get("type")

            if action_type == "click":
                selector = action.get("selector")
                await page.locator(selector).click()

            elif action_type == "wait_for_selector":
                selector = action.get("selector")
                timeout = action.get("timeout", 10000)
                await page.wait_for_selector(selector, timeout=timeout)

            elif action_type == "sleep":
                duration = action.get("duration", 1)
                await asyncio.sleep(duration)

            elif action_type == "scroll_to_bottom":
                await self._scroll_to_bottom(page)

            elif action_type == "fill":
                selector = action.get("selector")
                value = action.get("value", "")
                await page.locator(selector).fill(value)

            elif action_type == "type":
                selector = action.get("selector")
                text = action.get("text", "")
                delay = action.get("delay", 0)
                await page.locator(selector).type(text, delay=delay)

            elif action_type == "press":
                selector = action.get("selector")
                key = action.get("key")
                await page.locator(selector).press(key)

            elif action_type == "evaluate":
                script = action.get("script")
                await page.evaluate(script)

            else:
                print(f"⚠️  Unknown action type: {action_type}")

    async def _scroll_to_bottom(self, page: Page):
        """
        Scroll to the bottom of the page, handling dynamic content.

        Args:
            page: Playwright page object
        """
        try:
            previous_height = await page.evaluate("document.body.scrollHeight")
            max_scrolls = 10  # Prevent infinite loops
            scroll_count = 0

            while scroll_count < max_scrolls:
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(3)
                current_height = await page.evaluate("document.body.scrollHeight")

                if current_height == previous_height:
                    break

                previous_height = current_height
                scroll_count += 1

            print(f"Scrolled {scroll_count} times to bottom of page")
        except Exception as e:
            print(f"Error during scrolling: {e}")

    async def _retry_operation(
        self, operation: Callable, max_retries: Optional[int] = None, **kwargs
    ) -> Dict[str, Any]:
        """
        Retry an operation with exponential backoff.

        Args:
            operation: The async function to execute
            max_retries: Maximum number of retry attempts
            **kwargs: Arguments to pass to the operation

        Returns:
            Dict containing the operation result

        Raises:
            Exception: If all retry attempts fail
        """
        if max_retries is None:
            max_retries = self.DEFAULT_MAX_RETRIES

        error = None
        for attempt in range(1, max_retries + 1):
            try:
                result = await operation(attempt=attempt, **kwargs)
                return result

            except PlaywrightTimeoutError as e:
                error = f"Timeout on attempt {attempt}: {str(e)}"
                print(f"⚠️ {error}")
            except Exception as e:
                error = f"Error on attempt {attempt}: {str(e)}"
                print(f"❌ {error}")

            if attempt < max_retries:
                wait_time = min(2**attempt, 10)  # Exponential backoff, max 10s
                print(f"Waiting {wait_time}s before retry...")
                await asyncio.sleep(wait_time)

        raise Exception(f"Failed after {max_retries} attempts: {error}")

    async def _visit_page_operation(
        self,
        attempt: int,
        url: str,
        headers: Dict,
        cookies: Dict,
        user_agent: str,
        timeout_ms: int,
        actions: List[Dict[str, Any]],
        wait_for_network_idle: bool,
        scroll_to_bottom: bool,
    ) -> Dict[str, Any]:
        """
        Internal operation for visiting a page with optional actions.

        Args:
            attempt: Current attempt number
            url: URL to visit
            headers: HTTP headers
            cookies: Cookies to set
            user_agent: User agent string
            timeout_ms: Timeout in milliseconds
            actions: List of actions to perform
            wait_for_network_idle: Whether to wait for network idle
            scroll_to_bottom: Whether to scroll to bottom

        Returns:
            Dict with status, attempt, url, and html content
        """
        context = await self._create_context(headers, cookies, user_agent)

        try:
            page = await context.new_page()

            if self.lambda_mode and not headers:
                await page.set_extra_http_headers(self.DEFAULT_HEADERS)

            print(f"Navigating to URL: {url} (attempt {attempt})")
            await page.goto(url, timeout=timeout_ms)

            if wait_for_network_idle:
                try:
                    await page.wait_for_load_state("networkidle", timeout=timeout_ms)
                    print("Network idle state reached")
                except PlaywrightTimeoutError:
                    print("Network idle timeout - continuing anyway")

            await asyncio.sleep(3)

            if scroll_to_bottom:
                await self._scroll_to_bottom(page)
                await asyncio.sleep(1)

            if actions:
                await self._perform_actions(page, actions)

            html = await page.content()
            print(f"Successfully retrieved content from {url}")

            return {
                "status": "success",
                "attempt": attempt,
                "url": url,
                "html": html,
            }
        finally:
            await context.close()

    async def _render_html_operation(
        self,
        attempt: int,
        html_content: str,
        timeout_ms: int,
        actions: List[Dict[str, Any]],
        wait_for_network_idle: bool,
        scroll_to_bottom: bool,
    ) -> Dict[str, Any]:
        """
        Internal operation for rendering HTML content.

        Args:
            attempt: Current attempt number
            html_content: HTML content to render
            timeout_ms: Timeout in milliseconds
            actions: List of actions to perform
            wait_for_network_idle: Whether to wait for network idle
            scroll_to_bottom: Whether to scroll to bottom

        Returns:
            Dict with status, attempt, and rendered html content
        """
        context = await self._create_context()
        temp_file = None

        try:
            page = await context.new_page()

            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".html", delete=False, encoding="utf-8"
            ) as f:
                f.write(html_content)
                temp_file = f.name

            file_url = f"file://{temp_file}"
            print(f"Loading HTML from temporary file: {temp_file} (attempt {attempt})")

            await page.goto(file_url, timeout=timeout_ms)

            if wait_for_network_idle:
                try:
                    await page.wait_for_load_state("networkidle", timeout=timeout_ms)
                    print("Network idle state reached")
                except PlaywrightTimeoutError:
                    print("Network idle timeout - continuing anyway")

            await asyncio.sleep(3)

            if scroll_to_bottom:
                await self._scroll_to_bottom(page)
                await asyncio.sleep(1)

            if actions:
                await self._perform_actions(page, actions)

            html = await page.content()
            print("Successfully rendered HTML content")

            return {
                "status": "success",
                "attempt": attempt,
                "html": html,
            }
        finally:
            await context.close()
            if temp_file and os.path.exists(temp_file):
                try:
                    os.unlink(temp_file)
                    print(f"Cleaned up temporary file: {temp_file}")
                except Exception as e:
                    print(f"⚠️  Failed to delete temporary file: {e}")

    async def visit_page(
        self,
        url: str,
        headers: Optional[Dict] = None,
        cookies: Optional[Dict] = None,
        user_agent: Optional[str] = None,
        actions: Optional[List[Dict[str, Any]]] = None,
        max_retries: Optional[int] = None,
        timeout_ms: Optional[int] = None,
        wait_for_network_idle: bool = True,
        scroll_to_bottom: bool = True,
    ) -> Dict[str, Any]:
        """
        Visit a page and return its HTML content.
        Optionally perform actions before extracting HTML.

        Args:
            url: The URL to visit
            headers: Optional HTTP headers
            cookies: Optional cookies (list of dicts with name, value, domain, path)
            user_agent: Optional custom user agent
            actions: Optional list of actions to perform
            max_retries: Maximum number of retry attempts
            timeout_ms: Timeout in milliseconds
            wait_for_network_idle: Whether to wait for network idle state
            scroll_to_bottom: Whether to scroll to bottom of page

        Returns:
            Dict containing status, attempt number, url, and html content

        Raises:
            Exception: If all retry attempts fail
        """
        if timeout_ms is None:
            timeout_ms = self.DEFAULT_TIMEOUT_MS

        return await self._retry_operation(
            operation=self._visit_page_operation,
            url=url,
            max_retries=max_retries,
            headers=headers or {},
            cookies=cookies or {},
            user_agent=user_agent,
            timeout_ms=timeout_ms,
            actions=actions or [],
            wait_for_network_idle=wait_for_network_idle,
            scroll_to_bottom=scroll_to_bottom,
        )

    async def render_html(
        self,
        html_content: str,
        actions: Optional[List[Dict[str, Any]]] = None,
        max_retries: Optional[int] = None,
        timeout_ms: Optional[int] = None,
        wait_for_network_idle: bool = True,
        scroll_to_bottom: bool = False,
    ) -> Dict[str, Any]:
        """
        Render HTML content in a browser and return the final HTML.
        Useful for executing JavaScript and getting the rendered result.

        Args:
            html_content: The HTML content to render
            actions: Optional list of actions to perform after loading
            max_retries: Maximum number of retry attempts
            timeout_ms: Timeout in milliseconds
            wait_for_network_idle: Whether to wait for network idle state
            scroll_to_bottom: Whether to scroll to bottom of page

        Returns:
            Dict containing status, attempt number, and rendered html content

        Raises:
            Exception: If all retry attempts fail
        """
        if timeout_ms is None:
            timeout_ms = self.DEFAULT_TIMEOUT_MS

        return await self._retry_operation(
            operation=self._render_html_operation,
            html_content=html_content,
            max_retries=max_retries,
            timeout_ms=timeout_ms,
            actions=actions or [],
            wait_for_network_idle=wait_for_network_idle,
            scroll_to_bottom=scroll_to_bottom,
        )
