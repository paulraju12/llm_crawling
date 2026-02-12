# LLM Crawling -- GitHub REST API SCM URL Classifier

A two-stage pipeline that crawls the GitHub REST API documentation and uses
OpenAI GPT-4o-mini to classify each discovered URL as Source Code Management
(SCM) related or not.

## Architecture

```
+------------------+      +-----------+      +------------------+      +-----------------+
|  Scrapy Spider   | ---> | output.json| ---> | LLM Classifier   | ---> | scm_related_urls|
|  (github_spider) |      | (raw URLs,|      | (GPT-4o-mini via |      |   .json         |
|                  |      |  titles,   |      |  OpenAI API)     |      |                 |
|  Crawls GitHub   |      |  metadata) |      |  Classifies each |      | Only SCM URLs   |
|  REST docs       |      +-----------+      |  URL as SCM or   |      +-----------------+
+------------------+                          |  non-SCM         |
                                              +------------------+
```

```
Step 1: Scrapy Crawler  --->  Raw URLs + metadata  (output.json)
Step 2: LLM Filter      --->  SCM-related URLs     (scm_related_urls.json)
```

## Tech Stack

| Component       | Technology              | Purpose                                    |
|-----------------|-------------------------|--------------------------------------------|
| Web Crawler     | Scrapy 2.11+            | Async crawling of GitHub REST docs          |
| LLM             | OpenAI GPT-4o-mini      | Binary classification of URLs as SCM or not |
| Config          | python-dotenv           | Manage API keys via .env files              |
| Serialization   | JSON (stdlib)           | Data interchange between pipeline stages    |
| Containerization| Docker                  | Reproducible execution environment          |
| Testing         | pytest                  | Unit and integration tests                  |
| CI              | GitHub Actions          | Automated test and lint pipeline            |

## Prerequisites

- Python 3.11+
- An OpenAI API key with access to the `gpt-4o-mini` model

## Setup

```bash
# Clone the repository
git clone <repo-url>
cd llm_crawling/github_docs

# Create a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
.venv\Scripts\activate      # Windows

# Install dependencies
pip install -r requirements.txt

# Configure your OpenAI API key
cp .env.example .env
# Edit .env and set OPENAI_API_KEY=sk-...
```

## How to Run

### Step 1 -- Crawl GitHub REST API docs

```bash
cd llm_crawling/github_docs
scrapy crawl github_spider -o output.json
```

This produces `output.json` containing objects with `url`, `title`, and
`metadata` fields for every page linked from the GitHub REST API docs index.

### Step 2 -- Classify URLs with GPT-4o-mini

```bash
python llm_url_extractor.py
```

This reads `output.json`, sends each unique URL's metadata to GPT-4o-mini for
classification, and writes the SCM-related URLs to `scm_related_urls.json`.

## How to Run with Docker

```bash
cd llm_crawling/github_docs

# Build the image
docker build -t llm-crawling .

# Run the crawler (Step 1)
docker run --rm -v "$(pwd)/output:/app/output" llm-crawling

# Run the LLM classifier (Step 2)
docker run --rm \
  -e OPENAI_API_KEY=sk-your-key-here \
  -v "$(pwd)/output.json:/app/output.json" \
  llm-crawling python llm_url_extractor.py
```

## How to Run Tests

```bash
cd llm_crawling/github_docs

# Install test dependencies
pip install pytest

# Run all tests
python -m pytest tests/ -v
```

The test suite covers:

- **Spider tests** (`tests/test_spider.py`): `clean_text` sanitization, `parse`
  request generation, `parse_link` item structure, URL joining for both relative
  and absolute hrefs, metadata fallback logic.
- **LLM extractor tests** (`tests/test_llm_extractor.py`): JSON loading/error
  handling, OpenAI call mocking (SCM-related and not), `save_to_json` output
  correctness, full `main()` flow with mocks, and duplicate URL filtering.

## Design Decisions

### Why Scrapy?

Scrapy is the standard Python framework for structured web crawling. It provides
built-in support for request scheduling, concurrency, politeness (robots.txt),
link following, and export to JSON/CSV -- all of which this project uses. Its
middleware architecture makes it easy to add request throttling, retries, or
caching later without touching the spider logic.

### Why GPT-4o-mini for classification?

GPT-4o-mini strikes a good balance between cost and accuracy for binary
classification tasks. SCM relevance classification is a subjective, nuanced
judgment -- a page about "GitHub Actions" could arguably be SCM-adjacent. An
LLM handles this ambiguity far better than keyword matching would. GPT-4o-mini
is roughly 15x cheaper than GPT-4o while maintaining strong instruction
following for simple classification prompts.

## Tradeoffs

| Decision                 | Benefit                          | Cost                                     |
|--------------------------|----------------------------------|------------------------------------------|
| LLM over regex/keywords  | Handles nuance and edge cases    | API cost per URL (~$0.0001 each)         |
| GPT-4o-mini over GPT-4o  | 15x cheaper, faster              | Slightly lower accuracy on edge cases    |
| Sequential LLM calls     | Simple, easy to debug            | Slower than batched/async                |
| Two-stage pipeline       | Stages are independently testable| Requires intermediate file (output.json) |
| Crawling all linked pages| Complete coverage                | May crawl irrelevant pages               |

## Future Improvements

- **Async LLM calls**: Use `asyncio` + `openai.AsyncOpenAI` to classify
  multiple URLs concurrently, significantly reducing wall-clock time.
- **Response caching**: Cache LLM responses keyed by content hash to avoid
  paying for re-classification of unchanged pages on subsequent runs.
- **Rate limiting**: Add exponential backoff and token-bucket rate limiting
  for the OpenAI API to handle large crawl outputs without hitting rate limits.
- **Batch classification**: Send multiple URLs in a single prompt to reduce
  per-request overhead (trading off some classification granularity).
- **Structured output**: Use OpenAI function calling / JSON mode to get
  deterministic structured responses instead of parsing free-text.
- **Incremental crawling**: Track previously crawled URLs and only process
  new or updated pages.
- **Confidence scores**: Ask the LLM to return a confidence score alongside
  the classification to enable threshold-based filtering.
