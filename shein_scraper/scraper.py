import asyncio
import random
import logging
from typing import List, Dict, Any, Callable
import httpx

logger = logging.getLogger("shein-scraper")

# List of popular desktop User-Agents to rotate for requests
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0 Safari/537.36"
]

class SheinScraper:
    def __init__(
        self,
        urls: List[str],
        concurrency: int = 5,
        max_retries: int = 3,
        backoff_factor: float = 2.0,
        proxy: str = None,
        scraping_api_url: str = None,
        scraping_api_key: str = None,
        render: bool = False
    ):
        """
        Initializes the SheinScraper.
        
        :param urls: List of product URLs to scrape
        :param concurrency: Maximum number of concurrent connections
        :param max_retries: Maximum retries per URL in case of block/error
        :param backoff_factor: Multiplier for exponential backoff sleep
        :param proxy: Single proxy URL (e.g. 'http://user:pass@host:port')
        :param scraping_api_url: Scraping API base URL (e.g., 'https://api.scrapingbee.com/v1/')
        :param scraping_api_key: API Key for the scraping service
        """
        self.urls = urls
        self.concurrency = concurrency
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.proxy = proxy
        self.scraping_api_url = scraping_api_url
        self.scraping_api_key = scraping_api_key
        self.render = render
        
        self.semaphore = asyncio.Semaphore(concurrency)
        self.results = []
        self.failed_urls = []

    def _get_headers(self, url: str) -> Dict[str, str]:
        """Generates realistic headers for SHEIN requests."""
        host = "us.shein.com"
        if "shein.com" in url:
            parts = url.split("/")
            if len(parts) > 2:
                host = parts[2]
                
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Host": host,
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0"
        }

    def _prepare_request_url_and_params(self, url: str) -> (str, Dict[str, Any]):
        """
        Determines the destination URL and parameters depending on whether
        a proxy scraping service is used.
        """
        if self.scraping_api_url and self.scraping_api_key:
            if "scrapingbee.com" in self.scraping_api_url:
                params = {
                    "api_key": self.scraping_api_key,
                    "url": url,
                    "render_js": "false",
                    "premium_proxy": "true",
                    "country_code": "us"
                }
                return self.scraping_api_url, params
            elif "scraperapi.com" in self.scraping_api_url:
                params = {
                    "api_key": self.scraping_api_key,
                    "url": url,
                    "country_code": "us",
                    "device_type": "desktop",
                    "premium": "true",
                    "keep_headers": "true"
                }
                if self.render:
                    params["render"] = "true"
                return self.scraping_api_url, params
            elif "zenrows.com" in self.scraping_api_url:
                params = {
                    "apikey": self.scraping_api_key,
                    "url": url,
                    "mode": "auto",
                    "proxy_country": "us"
                }
                return self.scraping_api_url, params
            else:
                params = {
                    "key": self.scraping_api_key,
                    "url": url
                }
                return self.scraping_api_url, params
                
        return url, {}

    async def _fetch_url(self, client: httpx.AsyncClient, url: str) -> (str, str):
        """
        Fetches the URL content, supporting retries, proxy, and validation.
        Returns (raw_html, final_url).
        """
        req_url, params = self._prepare_request_url_and_params(url)
        headers = self._get_headers(url) if not self.scraping_api_key else {}
        
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info(f"Scraping: {url} (Attempt {attempt}/{self.max_retries})")
                
                response = await client.get(
                    req_url,
                    headers=headers,
                    params=params,
                    timeout=70.0
                )
                
                if response.status_code != 200:
                    logger.warning(f"HTTP Status {response.status_code} for {url}")
                    raise httpx.HTTPStatusError(
                        message=f"Non-200 status code: {response.status_code}",
                        request=response.request,
                        response=response
                    )
                    
                html = response.text
                final_url = str(response.url)
                
                if "risk/challenge" in final_url or "/captcha" in final_url:
                    logger.warning(f"Bot detection challenge encountered on final URL: {final_url}")
                    raise ValueError("Blocked by anti-bot verification challenge (redirected to captcha)")
                    
                if "gbRawData" not in html:
                    logger.warning(f"Page retrieved successfully, but product data (gbRawData) is missing. HTML len: {len(html)}")
                    raise ValueError("Product data not found in response (likely bot detection or invalid page)")
                    
                logger.info(f"Successfully scraped: {url} (HTML length: {len(html)})")
                return html, final_url
                
            except Exception as e:
                logger.error(f"Error scraping {url} on attempt {attempt}: {repr(e)}")
                
                if attempt == self.max_retries:
                    logger.error(f"Max retries reached. Failed to scrape: {url}")
                    self.failed_urls.append(url)
                    return None, None
                    
                sleep_time = self.backoff_factor ** attempt + random.uniform(0.5, 1.5)
                logger.info(f"Sleeping for {sleep_time:.2f}s before retrying...")
                await asyncio.sleep(sleep_time)

    async def _worker(self, client: httpx.AsyncClient, url: str, parse_callback: Callable[[str, str], Any]):
        """Semaphore-controlled worker executing fetch and parsing."""
        async with self.semaphore:
            html, final_url = await self._fetch_url(client, url)
            if html:
                try:
                    product = parse_callback(html, url)
                    if product:
                        self.results.append(product)
                        logger.info(f"Successfully parsed product: {product.get('product_id')} - {product.get('name')[:30]}...")
                    else:
                        logger.error(f"Failed to parse product details from {url}")
                        self.failed_urls.append(url)
                except Exception as e:
                    logger.error(f"Exception during parsing of {url}: {str(e)}")
                    self.failed_urls.append(url)

    async def run(self, parse_callback: Callable[[str, str], Any]) -> List[Dict[str, Any]]:
        """Runs the scraper for all configured URLs concurrently."""
        limits = httpx.Limits(max_keepalive_connections=self.concurrency, max_connections=self.concurrency * 2)
        
        proxy = self.proxy if (self.proxy and not self.scraping_api_key) else None
        if proxy:
            logger.info(f"Using proxy: {proxy}")
            
        async with httpx.AsyncClient(
            proxy=proxy,
            limits=limits,
            follow_redirects=True
        ) as client:
            tasks = [
                self._worker(client, url, parse_callback)
                for url in self.urls
            ]
            await asyncio.gather(*tasks)
            
        logger.info(f"Scraping complete. Success: {len(self.results)}, Failures: {len(self.failed_urls)}")
        return self.results
