"""
Unit tests for PlaywrightService.
"""

import asyncio
import os
import tempfile
from unittest.mock import AsyncMock, MagicMock, Mock, call, patch

import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from container.playwright_service import PlaywrightService


@pytest.fixture
def mock_playwright():
    """Create a mock playwright instance."""
    mock_pw = AsyncMock()
    mock_browser = AsyncMock()
    mock_context = AsyncMock()
    mock_page = AsyncMock()

    mock_pw.chromium.launch = AsyncMock(return_value=mock_browser)
    mock_browser.new_context = AsyncMock(return_value=mock_context)
    mock_context.new_page = AsyncMock(return_value=mock_page)
    mock_page.content = AsyncMock(return_value="<html>test</html>")
    mock_page.goto = AsyncMock()
    mock_page.wait_for_load_state = AsyncMock()
    mock_page.wait_for_selector = AsyncMock()
    mock_page.evaluate = AsyncMock(return_value=1000)
    mock_page.locator = Mock(return_value=AsyncMock())
    mock_page.set_extra_http_headers = AsyncMock()

    mock_context.add_cookies = AsyncMock()
    mock_context.close = AsyncMock()
    mock_browser.close = AsyncMock()
    mock_pw.stop = AsyncMock()

    return mock_pw, mock_browser, mock_context, mock_page


class TestPlaywrightServiceInit:
    """Tests for PlaywrightService initialization."""

    def test_init_default_params(self):
        """Test initialization with default parameters."""
        service = PlaywrightService()
        assert service.headless is True
        assert service.lambda_mode is False
        assert service.playwright is None
        assert service.browser is None

    def test_init_custom_params(self):
        """Test initialization with custom parameters."""
        service = PlaywrightService(headless=False, lambda_mode=True)
        assert service.headless is False
        assert service.lambda_mode is True


class TestPlaywrightServiceStartStop:
    """Tests for browser start and stop operations."""

    @pytest.mark.asyncio
    async def test_start_local_browser(self, mock_playwright):
        """Test starting browser in local mode."""
        mock_pw, mock_browser, _, _ = mock_playwright

        with patch("container.playwright_service.async_playwright") as mock_async_pw:
            mock_async_pw.return_value.start = AsyncMock(return_value=mock_pw)

            service = PlaywrightService(headless=True, lambda_mode=False)
            await service.start()

            assert service.playwright == mock_pw
            assert service.browser == mock_browser
            mock_pw.chromium.launch.assert_called_once_with(headless=True)

    @pytest.mark.asyncio
    async def test_start_lambda_browser(self, mock_playwright):
        """Test starting browser in Lambda mode."""
        mock_pw, mock_browser, _, _ = mock_playwright

        with patch("container.playwright_service.async_playwright") as mock_async_pw:
            mock_async_pw.return_value.start = AsyncMock(return_value=mock_pw)

            service = PlaywrightService(headless=True, lambda_mode=True)
            await service.start()

            assert service.playwright == mock_pw
            assert service.browser == mock_browser

            # Check that Lambda-specific args were used
            call_args = mock_pw.chromium.launch.call_args
            assert call_args[1]["headless"] is True
            assert "--no-sandbox" in call_args[1]["args"]
            assert "--disable-gpu" in call_args[1]["args"]

    @pytest.mark.asyncio
    async def test_stop(self, mock_playwright):
        """Test stopping browser and playwright."""
        mock_pw, mock_browser, _, _ = mock_playwright

        service = PlaywrightService()
        service.playwright = mock_pw
        service.browser = mock_browser

        await service.stop()

        mock_browser.close.assert_called_once()
        mock_pw.stop.assert_called_once()

    @pytest.mark.asyncio
    async def test_stop_no_browser(self):
        """Test stopping when browser is not initialized."""
        service = PlaywrightService()
        await service.stop()  # Should not raise exception


class TestPlaywrightServiceContext:
    """Tests for browser context creation."""

    @pytest.mark.asyncio
    async def test_create_context_default(self, mock_playwright):
        """Test creating context with default settings."""
        _, mock_browser, mock_context, _ = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        context = await service._create_context()

        assert context == mock_context
        mock_browser.new_context.assert_called_once_with()

    @pytest.mark.asyncio
    async def test_create_context_with_headers(self, mock_playwright):
        """Test creating context with custom headers."""
        _, mock_browser, mock_context, _ = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        headers = {"Authorization": "Bearer token"}
        context = await service._create_context(headers=headers)

        mock_browser.new_context.assert_called_once_with(extra_http_headers=headers)

    @pytest.mark.asyncio
    async def test_create_context_with_user_agent(self, mock_playwright):
        """Test creating context with custom user agent."""
        _, mock_browser, mock_context, _ = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        user_agent = "Custom Agent"
        context = await service._create_context(user_agent=user_agent)

        mock_browser.new_context.assert_called_once_with(user_agent=user_agent)

    @pytest.mark.asyncio
    async def test_create_context_lambda_mode_default_ua(self, mock_playwright):
        """Test that Lambda mode uses default user agent."""
        _, mock_browser, mock_context, _ = mock_playwright

        service = PlaywrightService(lambda_mode=True)
        service.browser = mock_browser

        context = await service._create_context()

        call_args = mock_browser.new_context.call_args[1]
        assert "user_agent" in call_args
        assert call_args["user_agent"] == service.DEFAULT_USER_AGENT

    @pytest.mark.asyncio
    async def test_create_context_with_cookies(self, mock_playwright):
        """Test creating context with cookies."""
        _, mock_browser, mock_context, _ = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        cookies = {"session": "abc123"}
        context = await service._create_context(cookies=cookies)

        mock_context.add_cookies.assert_called_once_with(cookies)


class TestPlaywrightServiceActions:
    """Tests for page actions."""

    @pytest.mark.asyncio
    async def test_perform_action_click(self, mock_playwright):
        """Test performing click action."""
        _, _, _, mock_page = mock_playwright

        service = PlaywrightService()
        actions = [{"type": "click", "selector": "#button"}]

        await service._perform_actions(mock_page, actions)

        mock_page.locator.assert_called_with("#button")
        mock_page.locator.return_value.click.assert_called_once()

    @pytest.mark.asyncio
    async def test_perform_action_fill(self, mock_playwright):
        """Test performing fill action."""
        _, _, _, mock_page = mock_playwright

        service = PlaywrightService()
        actions = [{"type": "fill", "selector": "#input", "value": "test"}]

        await service._perform_actions(mock_page, actions)

        mock_page.locator.assert_called_with("#input")
        mock_page.locator.return_value.fill.assert_called_once_with("test")

    @pytest.mark.asyncio
    async def test_perform_action_type(self, mock_playwright):
        """Test performing type action."""
        _, _, _, mock_page = mock_playwright

        service = PlaywrightService()
        actions = [
            {"type": "type", "selector": "#input", "text": "hello", "delay": 100}
        ]

        await service._perform_actions(mock_page, actions)

        mock_page.locator.return_value.type.assert_called_once_with("hello", delay=100)

    @pytest.mark.asyncio
    async def test_perform_action_press(self, mock_playwright):
        """Test performing press action."""
        _, _, _, mock_page = mock_playwright

        service = PlaywrightService()
        actions = [{"type": "press", "selector": "#input", "key": "Enter"}]

        await service._perform_actions(mock_page, actions)

        mock_page.locator.return_value.press.assert_called_once_with("Enter")

    @pytest.mark.asyncio
    async def test_perform_action_wait_for_selector(self, mock_playwright):
        """Test performing wait_for_selector action."""
        _, _, _, mock_page = mock_playwright

        service = PlaywrightService()
        actions = [
            {"type": "wait_for_selector", "selector": "#element", "timeout": 5000}
        ]

        await service._perform_actions(mock_page, actions)

        mock_page.wait_for_selector.assert_called_once_with("#element", timeout=5000)

    @pytest.mark.asyncio
    async def test_perform_action_sleep(self, mock_playwright):
        """Test performing sleep action."""
        _, _, _, mock_page = mock_playwright

        service = PlaywrightService()
        actions = [{"type": "sleep", "duration": 0.1}]

        start = asyncio.get_event_loop().time()
        await service._perform_actions(mock_page, actions)
        elapsed = asyncio.get_event_loop().time() - start

        assert elapsed >= 0.1

    @pytest.mark.asyncio
    async def test_perform_action_evaluate(self, mock_playwright):
        """Test performing evaluate action."""
        _, _, _, mock_page = mock_playwright

        service = PlaywrightService()
        script = "window.scrollTo(0, 0)"
        actions = [{"type": "evaluate", "script": script}]

        await service._perform_actions(mock_page, actions)

        mock_page.evaluate.assert_called_with(script)

    @pytest.mark.asyncio
    async def test_perform_action_scroll_to_bottom(self, mock_playwright):
        """Test performing scroll_to_bottom action."""
        _, _, _, mock_page = mock_playwright
        mock_page.evaluate = AsyncMock(side_effect=[1000, 1000])

        service = PlaywrightService()
        actions = [{"type": "scroll_to_bottom"}]

        await service._perform_actions(mock_page, actions)

        assert mock_page.evaluate.call_count >= 2

    @pytest.mark.asyncio
    async def test_perform_action_unknown(self, mock_playwright):
        """Test performing unknown action type."""
        _, _, _, mock_page = mock_playwright

        service = PlaywrightService()
        actions = [{"type": "unknown_action"}]

        # Should not raise exception, just log warning
        await service._perform_actions(mock_page, actions)


class TestPlaywrightServiceScrolling:
    """Tests for page scrolling functionality."""

    @pytest.mark.asyncio
    async def test_scroll_to_bottom_single_page(self, mock_playwright):
        """Test scrolling on a single-page (no dynamic content)."""
        _, _, _, mock_page = mock_playwright
        # Same height means no more content to load
        # First call gets initial height, second scrolls, third checks height again
        mock_page.evaluate = AsyncMock(side_effect=[1000, 1000, 1000])

        service = PlaywrightService()
        await service._scroll_to_bottom(mock_page)

        # Should call evaluate at least twice (initial height + check after scroll)
        assert mock_page.evaluate.call_count >= 2

    @pytest.mark.asyncio
    async def test_scroll_to_bottom_dynamic_content(self, mock_playwright):
        """Test scrolling with dynamic content loading."""
        _, _, _, mock_page = mock_playwright
        # Simulate content growing then stopping
        # Initial height, scroll, new height, scroll again, same height (stops)
        mock_page.evaluate = AsyncMock(side_effect=[1000, 2000, 2000, 2000])

        service = PlaywrightService()
        await service._scroll_to_bottom(mock_page)

        # Should call evaluate at least 3 times (initial + growth + final check)
        assert mock_page.evaluate.call_count >= 3

    @pytest.mark.asyncio
    async def test_scroll_to_bottom_max_scrolls(self, mock_playwright):
        """Test that scrolling stops after max attempts."""
        _, _, _, mock_page = mock_playwright
        # Simulate infinite growth
        mock_page.evaluate = AsyncMock(
            side_effect=lambda _: mock_page.evaluate.call_count * 1000
        )

        service = PlaywrightService()
        await service._scroll_to_bottom(mock_page)

        # Should stop at max_scrolls (10 + initial check)
        assert mock_page.evaluate.call_count <= 22

    @pytest.mark.asyncio
    async def test_scroll_to_bottom_error_handling(self, mock_playwright):
        """Test error handling during scrolling."""
        _, _, _, mock_page = mock_playwright
        mock_page.evaluate = AsyncMock(side_effect=Exception("Scroll error"))

        service = PlaywrightService()
        # Should not raise exception
        await service._scroll_to_bottom(mock_page)


class TestPlaywrightServiceRetry:
    """Tests for retry mechanism."""

    @pytest.mark.asyncio
    async def test_retry_success_first_attempt(self):
        """Test successful operation on first attempt."""
        service = PlaywrightService()

        async def mock_operation(attempt, **kwargs):
            return {"status": "success", "attempt": attempt}

        result = await service._retry_operation(mock_operation, max_retries=3)

        assert result["status"] == "success"
        assert result["attempt"] == 1

    @pytest.mark.asyncio
    async def test_retry_success_after_failures(self):
        """Test successful operation after some failures."""
        service = PlaywrightService()
        call_count = 0

        async def mock_operation(attempt, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise Exception("Temporary error")
            return {"status": "success", "attempt": attempt}

        result = await service._retry_operation(mock_operation, max_retries=3)

        assert result["status"] == "success"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_timeout_error(self):
        """Test retry with PlaywrightTimeoutError."""
        service = PlaywrightService()

        async def mock_operation(attempt, **kwargs):
            raise PlaywrightTimeoutError("Timeout")

        with pytest.raises(Exception) as exc_info:
            await service._retry_operation(mock_operation, max_retries=2)

        assert "Failed after 2 attempts" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_retry_max_attempts_exhausted(self):
        """Test that retry stops after max attempts."""
        service = PlaywrightService()

        async def mock_operation(attempt, **kwargs):
            raise Exception("Persistent error")

        with pytest.raises(Exception) as exc_info:
            await service._retry_operation(mock_operation, max_retries=3)

        assert "Failed after 3 attempts" in str(exc_info.value)


class TestPlaywrightServiceVisitPage:
    """Tests for visit_page functionality."""

    @pytest.mark.asyncio
    async def test_visit_page_success(self, mock_playwright):
        """Test successful page visit."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        result = await service.visit_page(url="https://example.com", max_retries=1)

        assert result["status"] == "success"
        assert result["url"] == "https://example.com"
        assert "html" in result
        mock_page.goto.assert_called_once()

    @pytest.mark.asyncio
    async def test_visit_page_with_headers(self, mock_playwright):
        """Test page visit with custom headers."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        headers = {"Authorization": "Bearer token"}
        result = await service.visit_page(
            url="https://example.com", headers=headers, max_retries=1
        )

        assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_visit_page_with_actions(self, mock_playwright):
        """Test page visit with actions."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        actions = [{"type": "click", "selector": "#button"}]
        result = await service.visit_page(
            url="https://example.com", actions=actions, max_retries=1
        )

        assert result["status"] == "success"
        mock_page.locator.assert_called()

    @pytest.mark.asyncio
    async def test_visit_page_network_idle_timeout(self, mock_playwright):
        """Test page visit when network idle times out."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright
        mock_page.wait_for_load_state = AsyncMock(
            side_effect=PlaywrightTimeoutError("Network idle timeout")
        )

        service = PlaywrightService()
        service.browser = mock_browser

        # Should continue despite timeout
        result = await service.visit_page(
            url="https://example.com", wait_for_network_idle=True, max_retries=1
        )

        assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_visit_page_lambda_mode_default_headers(self, mock_playwright):
        """Test that Lambda mode sets default headers."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService(lambda_mode=True)
        service.browser = mock_browser

        result = await service.visit_page(url="https://example.com", max_retries=1)

        assert result["status"] == "success"
        mock_page.set_extra_http_headers.assert_called_once()

    @pytest.mark.asyncio
    async def test_visit_page_no_scroll(self, mock_playwright):
        """Test page visit without scrolling."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        result = await service.visit_page(
            url="https://example.com", scroll_to_bottom=False, max_retries=1
        )

        assert result["status"] == "success"
        # Should not have many evaluate calls (scrolling uses evaluate)
        assert mock_page.evaluate.call_count <= 1


class TestPlaywrightServiceRenderHTML:
    """Tests for render_html functionality."""

    @pytest.mark.asyncio
    async def test_render_html_success(self, mock_playwright):
        """Test successful HTML rendering."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        html_content = "<html><body>Test</body></html>"
        result = await service.render_html(html_content, max_retries=1)

        assert result["status"] == "success"
        assert "html" in result
        mock_page.goto.assert_called_once()

    @pytest.mark.asyncio
    async def test_render_html_with_actions(self, mock_playwright):
        """Test HTML rendering with actions."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        html_content = "<html><body>Test</body></html>"
        actions = [{"type": "evaluate", "script": "console.log('test')"}]
        result = await service.render_html(html_content, actions=actions, max_retries=1)

        assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_render_html_temp_file_cleanup(self, mock_playwright):
        """Test that temporary file is cleaned up."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        html_content = "<html><body>Test</body></html>"

        with patch("tempfile.NamedTemporaryFile") as mock_temp:
            mock_file = MagicMock()
            mock_file.__enter__ = Mock(return_value=mock_file)
            mock_file.__exit__ = Mock(return_value=False)
            mock_file.name = "/tmp/test.html"
            mock_file.write = Mock()
            mock_temp.return_value = mock_file

            with patch("os.path.exists", return_value=True):
                with patch("os.unlink") as mock_unlink:
                    result = await service.render_html(html_content, max_retries=1)

                    assert result["status"] == "success"
                    mock_unlink.assert_called_once()

    @pytest.mark.asyncio
    async def test_render_html_no_scroll(self, mock_playwright):
        """Test HTML rendering without scrolling (default)."""
        mock_pw, mock_browser, mock_context, mock_page = mock_playwright

        service = PlaywrightService()
        service.browser = mock_browser

        html_content = "<html><body>Test</body></html>"
        result = await service.render_html(
            html_content, scroll_to_bottom=False, max_retries=1
        )

        assert result["status"] == "success"


class TestPlaywrightServiceConstants:
    """Tests for service constants and defaults."""

    def test_default_constants(self):
        """Test that default constants are set correctly."""
        assert PlaywrightService.DEFAULT_MAX_RETRIES == 3
        assert PlaywrightService.DEFAULT_TIMEOUT_MS == 60_000
        assert PlaywrightService.DEFAULT_USER_AGENT is not None
        assert isinstance(PlaywrightService.DEFAULT_HEADERS, dict)
        assert "Accept" in PlaywrightService.DEFAULT_HEADERS
