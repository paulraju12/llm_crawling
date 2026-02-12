"""Shared pytest fixtures for the github_docs test suite."""

import json
import os
import tempfile
from typing import Any, Generator
from unittest.mock import MagicMock

import pytest
from scrapy.http import HtmlResponse, Request


@pytest.fixture
def sample_crawl_output() -> list[dict[str, str]]:
    """Sample output that the Scrapy spider would produce (saved to output.json)."""
    return [
        {
            "url": "https://docs.github.com/en/rest/repos",
            "title": "Repositories REST API",
            "metadata": "Create, manage, and control access to repositories.",
        },
        {
            "url": "https://docs.github.com/en/rest/pulls",
            "title": "Pull Requests REST API",
            "metadata": "Manage pull requests for repositories.",
        },
        {
            "url": "https://docs.github.com/en/rest/billing",
            "title": "Billing REST API",
            "metadata": "View and manage billing settings.",
        },
        {
            "url": "https://docs.github.com/en/rest/repos",
            "title": "Repositories REST API",
            "metadata": "Create, manage, and control access to repositories.",
        },
    ]


@pytest.fixture
def sample_json_file(sample_crawl_output: list[dict[str, str]]) -> Generator[str, None, None]:
    """Write sample crawl output to a temporary JSON file and return its path."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        json.dump(sample_crawl_output, f)
        path = f.name
    yield path
    os.unlink(path)


@pytest.fixture
def tmp_output_file() -> Generator[str, None, None]:
    """Provide a temporary file path for writing output JSON."""
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    yield path
    if os.path.exists(path):
        os.unlink(path)


def _fake_response(url: str, body: str, status: int = 200) -> HtmlResponse:
    """Build a minimal Scrapy HtmlResponse for testing."""
    request = Request(url=url)
    return HtmlResponse(
        url=url,
        request=request,
        body=body.encode("utf-8"),
        encoding="utf-8",
        status=status,
    )


@pytest.fixture
def fake_response() -> Any:
    """Expose the _fake_response helper as a callable fixture."""
    return _fake_response


@pytest.fixture
def index_html_response() -> HtmlResponse:
    """An HtmlResponse that mimics the GitHub REST docs index page with links."""
    body = """
    <html>
    <head><title>GitHub REST API</title></head>
    <body>
        <a href="/en/rest/repos">Repos</a>
        <a href="/en/rest/pulls">Pulls</a>
        <a href="https://external.example.com/other">External</a>
    </body>
    </html>
    """
    return _fake_response(
        url="https://docs.github.com/en/rest?apiVersion=2022-11-28",
        body=body,
    )


@pytest.fixture
def detail_html_response() -> HtmlResponse:
    """An HtmlResponse that mimics a single REST-endpoint documentation page."""
    body = """
    <html>
    <head>
        <meta name="description" content="Manage repositories on GitHub.">
    </head>
    <body>
        <h1>Repositories</h1>
        <h2>Create a repository</h2>
        <h3>Parameters</h3>
    </body>
    </html>
    """
    return _fake_response(
        url="https://docs.github.com/en/rest/repos",
        body=body,
    )


@pytest.fixture
def detail_html_no_meta_response() -> HtmlResponse:
    """An HtmlResponse with no <meta> description or keywords."""
    body = """
    <html>
    <head><title>No Meta</title></head>
    <body>
        <h1>Some\n\tPage</h1>
    </body>
    </html>
    """
    return _fake_response(
        url="https://docs.github.com/en/rest/unknown",
        body=body,
    )


@pytest.fixture
def mock_openai_client() -> MagicMock:
    """Return a MagicMock that behaves like openai.OpenAI().chat.completions.create."""
    mock_client = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.content = "SCM Related"
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    mock_client.chat.completions.create.return_value = mock_response
    return mock_client
