# SHEIN US Product Scraper

A production-grade, asynchronous Python scraper for extracting structured product data from **SHEIN US** product pages.

Built for speed, scalability, and reliability, the scraper uses asynchronous networking, lightweight JSON extraction, configurable retry logic, and rotating residential proxies to efficiently scrape thousands of products.

---

## Features

- ⚡ Asynchronous scraping using `asyncio` and `httpx`
- 🚀 Scalable architecture for 10,000+ product pages
- 🧠 Fast JSON extraction without BeautifulSoup
- 🔄 Automatic retries with exponential backoff
- 🌐 Supports ScraperAPI and ZenRows
- 📦 Modular and production-ready codebase
- 💾 JSON and JSONL output support
- ⚙️ Configurable concurrency and retry limits
- 🔐 Environment-based configuration

---

## Project Structure

```text
stylumnia/
├── shein_scraper/
│   ├── __init__.py
│   ├── cli.py
│   ├── config.py
│   ├── parser.py
│   └── scraper.py
│
├── data/
│   ├── urls.txt
│   ├── output.json
│   └── sample_output.json
│
├── .env
├── .gitignore
├── requirements.txt
├── run.py
└── README.md
```

---

## Installation

### Requirements

- Python 3.10+
- ScraperAPI or ZenRows account

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## Configuration

Create a `.env` file in the project root.

### Using ZenRows

```env
SCRAPERAPI_KEY=your_api_key
SCRAPERAPI_URL=https://api.zenrows.com/v1/
```

### Using ScraperAPI

```env
SCRAPERAPI_KEY=your_api_key
SCRAPERAPI_URL=http://api.scraperapi.com
```

---

## Usage

### Input

Add product URLs to:

```
data/urls.txt
```

Example:

```text
https://us.shein.com/product-1.html
https://us.shein.com/product-2.html
https://us.shein.com/product-3.html
```

Blank lines and lines beginning with `#` are ignored.

---

### Run

Default:

```bash
python run.py
```

Specify input/output:

```bash
python run.py -i data/urls.txt -o data/output.json
```

Specify concurrency and retries:

```bash
python run.py -i data/urls.txt -o data/output.json -c 5 -r 3
```

---

## How It Works

```
URLs
 │
 ▼
Async HTTP Client
 │
 ▼
Residential Proxy
 │
 ▼
SHEIN Product Page
 │
 ▼
Regex Extraction
(window.gbRawData)
 │
 ▼
json.loads()
 │
 ▼
Structured Product Data
 │
 ▼
JSON / JSONL Output
```

---

## Parsing Strategy

Unlike traditional web scrapers, this project does **not** use BeautifulSoup.

SHEIN embeds all product information inside:

```javascript
window.gbRawData = {...}
```

The scraper:

1. Downloads the HTML.
2. Extracts `window.gbRawData` using a compiled regular expression.
3. Parses the JSON using Python's built-in `json.loads()`.
4. Maps the required product fields into a structured output.

This approach significantly reduces CPU usage and memory overhead compared to full DOM parsing.

---

## Networking

The scraper is powered by:

- `asyncio`
- `httpx.AsyncClient`
- Connection pooling
- Configurable concurrency using semaphores

Concurrency can be adjusted via the CLI to match your proxy provider's limits.

---

## Anti-Bot Handling

SHEIN employs several anti-bot protections including:

- Akamai Bot Manager
- Cloudflare
- IP reputation checks

To improve reliability, the scraper supports residential proxy providers such as:

- ZenRows
- ScraperAPI

Recommended proxy parameters:

```
premium=true
keep_headers=true
```

When a request is blocked, the scraper:

1. Detects the challenge page or missing product data.
2. Waits using exponential backoff.
3. Retries the request.
4. Receives a new residential IP automatically.

---

## Output

Example output:

```json
{
  "product_id": "...",
  "title": "...",
  "brand": "...",
  "price": "...",
  "currency": "USD",
  "images": [],
  "variants": [],
  "sizes": [],
  "description": "...",
  "rating": "...",
  "reviews": "...",
  "url": "..."
}
```

---

## Scaling to 10,000+ Products

A production deployment should follow this architecture:

```
Sitemaps / Categories
          │
          ▼
Redis / RabbitMQ
          │
          ▼
Async Worker Pool
          │
          ▼
Residential Proxies
          │
          ▼
SHEIN Servers
          │
          ▼
Product Parser
          │
          ▼
JSONL / PostgreSQL / MongoDB
```

### Recommended Enhancements

- Sitemap crawler
- Category crawler
- Redis or RabbitMQ queues
- PostgreSQL or MongoDB storage
- Incremental crawling
- Distributed workers
- Airflow scheduling
- Monitoring and alerting

---

## Performance

The scraper is optimized for:

- Low memory usage
- High throughput
- Fast JSON parsing
- Efficient connection reuse
- Configurable concurrency
- Retry resilience

For large datasets, JSONL output is recommended since it writes each product immediately without keeping everything in memory.

---

## Limitations

- Residential proxies are strongly recommended.
- SHEIN may change its internal JSON schema.
- Excessive concurrency can exceed proxy provider limits.
- Product availability may vary by region.

---

## Roadmap

### Phase 1

- Proxy optimization
- Retry tuning
- Performance benchmarking
- Edge case handling

### Phase 2

- Queue-based processing
- Database integration
- Scheduler support
- Monitoring and alerting
- Distributed workers

---

## Disclaimer

This project is intended for educational and research purposes only.

Users are responsible for ensuring their use complies with SHEIN's Terms of Service and all applicable laws and regulations.

---

## License

MIT License
