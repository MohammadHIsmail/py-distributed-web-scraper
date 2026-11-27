import time

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from scraper.crawler.fetch import FetchResult, RetryableError

# Images, media and fonts are not needed to extract text; blocking them makes pages load faster.
BLOCKED_TYPES = {'image', 'media', 'font'}


class BrowserFetcher:
    def __init__(self, user_agent: str, timeout_s: float):
        self.user_agent, self.timeout_ms = user_agent, int(timeout_s * 1000)
        self._pw = self._browser = self._context = None

    # The browser starts on first use and is then reused, because launching Chromium per page is slow.
    def _ensure(self) -> None:
        if self._browser is not None:
            return
        self._pw = sync_playwright().start()
        # Container flags: Chromium's sandbox needs kernel features containers usually lack, and Docker's
        # default /dev/shm is too small for it.
        self._browser = self._pw.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
        self._context = self._browser.new_context(user_agent=self.user_agent)
        self._context.route(
            '**/*',
            lambda route: (
                route.abort() if route.request.resource_type in BLOCKED_TYPES else route.continue_()
            ),
        )

    def fetch(
        self,
        url: str,
        wait_selector: str | None = None,
        scroll: int = 0,
        wait_idle: bool = False,
        api_marker: str | None = None,
        api_allow: list[str] | None = None,
    ) -> FetchResult:
        self._ensure()
        page = self._context.new_page()
        allowed = api_allow or []
        # Some pages load their data from an API: calls containing api_marker are blocked unless they are on
        # the api_allow list, so the page cannot trigger other API calls.
        if api_marker:

            def guard(route):
                target = route.request.url
                if api_marker in target and not any(part in target for part in allowed):
                    route.abort()
                else:
                    route.fallback()

            page.route('**/*', guard)
        start = time.monotonic()
        try:
            resp = page.goto(url, wait_until='domcontentloaded', timeout=self.timeout_ms)
            if wait_idle:
                page.wait_for_load_state('networkidle', timeout=self.timeout_ms)
            if wait_selector:
                page.wait_for_selector(wait_selector, timeout=self.timeout_ms)
            # Scrolling triggers lazy loading and infinite lists; the pause lets new items render.
            for _ in range(scroll):
                page.mouse.wheel(0, 20000)
                page.wait_for_timeout(500)
            html = page.content()
            status = resp.status if resp else 0
        except PlaywrightTimeout as exc:
            raise RetryableError(f'browser timeout: {exc}') from exc
        # The page is always closed, even after a timeout, so tabs do not pile up in a long-running worker.
        finally:
            page.close()
        elapsed = int((time.monotonic() - start) * 1000)
        if status in (429, 502, 503, 504):
            raise RetryableError(f'HTTP {status}')
        return FetchResult(
            url=url,
            final_url=url,
            status_code=status,
            text=html,
            content_type='text/html',
            duration_ms=elapsed,
        )
