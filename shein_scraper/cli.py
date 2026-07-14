import argparse
import asyncio
import json
import os
import sys
from typing import List

from shein_scraper.config import SCRAPERAPI_KEY, SCRAPERAPI_URL
from shein_scraper.parser import extract_json_data, parse_product_details
from shein_scraper.scraper import SheinScraper, logger

def load_urls(input_file: str) -> List[str]:
    """Loads URLs from a text file, filtering out empty lines and comments."""
    if not os.path.exists(input_file):
        logger.error(f"Input file not found: {input_file}")
        sys.exit(1)
        
    urls = []
    with open(input_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                urls.append(line)
    return urls

def save_results(results: List[dict], output_file: str):
    """Saves output results as JSON array or JSONLines based on file extension."""
    if not results:
        logger.warning("No results to save.")
        return
        
    ext = os.path.splitext(output_file)[1].lower()
    
    # Ensure parent directories exist
    parent_dir = os.path.dirname(output_file)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
        
    try:
        if ext == ".jsonl":
            with open(output_file, "w", encoding="utf-8") as f:
                for item in results:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
            logger.info(f"Successfully saved {len(results)} products to JSONLines: {output_file}")
        else:
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            logger.info(f"Successfully saved {len(results)} products to JSON: {output_file}")
    except Exception as e:
        logger.error(f"Failed to save results to {output_file}: {str(e)}")

def parse_html_content(html_content: str, url: str) -> dict:
    """Combines HTML extraction and structured details parsing."""
    raw_data = extract_json_data(html_content)
    if not raw_data:
        return None
    return parse_product_details(raw_data, url)

async def async_main(args):
    urls = load_urls(args.input)
    if not urls:
        logger.error("No valid URLs found in the input file.")
        sys.exit(1)
        
    logger.info(f"Loaded {len(urls)} URLs from {args.input}")
    
    # Setup scraper with CLI parameters, defaulting to environment variables
    scraper = SheinScraper(
        urls=urls,
        concurrency=args.concurrency,
        max_retries=args.retries,
        proxy=args.proxy,
        scraping_api_url=args.api_url,
        scraping_api_key=args.api_key,
        render=args.render
    )
    
    results = await scraper.run(parse_html_content)
    save_results(results, args.output)
    
    print(f"\n--- Scraping Summary ---")
    print(f"Total processed: {len(urls)}")
    print(f"Successfully scraped: {len(results)}")
    print(f"Failed: {len(scraper.failed_urls)}")
    if scraper.failed_urls:
        print("Failed URLs:")
        for fu in scraper.failed_urls:
            print(f" - {fu}")
    print(f"------------------------\n")

def main():
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
    parser = argparse.ArgumentParser(
        description="Production-grade SHEIN US Product Scraper CLI"
    )
    parser.add_argument(
        "-i", "--input",
        default="data/urls.txt",
        help="Path to input text file containing SHEIN URLs (one per line, default: data/urls.txt)"
    )
    parser.add_argument(
        "-o", "--output",
        default="data/output.json",
        help="Path to output file (default: data/output.json, supports .json and .jsonl)"
    )
    parser.add_argument(
        "-c", "--concurrency",
        type=int,
        default=3,
        help="Max number of concurrent requests (default: 3)"
    )
    parser.add_argument(
        "-r", "--retries",
        type=int,
        default=3,
        help="Max retries per URL in case of block/error (default: 3)"
    )
    parser.add_argument(
        "--proxy",
        default=None,
        help="Proxy URL (e.g. http://user:pass@host:port)"
    )
    parser.add_argument(
        "--api-url",
        default=SCRAPERAPI_URL,
        help="Scraping API base URL (default: loaded from SCRAPERAPI_URL in .env)"
    )
    parser.add_argument(
        "--api-key",
        default=SCRAPERAPI_KEY,
        help="API Key for scraping service (default: loaded from SCRAPERAPI_KEY in .env)"
    )
    parser.add_argument(
        "--render",
        action="store_true",
        help="Enable JavaScript rendering in the scraping service (increases success rate on protected pages)"
    )
    
    args = parser.parse_args()
    
    try:
        asyncio.run(async_main(args))
    except KeyboardInterrupt:
        logger.info("Scraper interrupted by user.")
        sys.exit(0)

if __name__ == "__main__":
    main()
