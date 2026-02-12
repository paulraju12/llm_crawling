"""Tests for the GithubSpider Scrapy spider."""

from urllib.parse import urljoin

import pytest
from scrapy.http import HtmlResponse

# The spider lives inside the Scrapy project package.
# We import it by its module path relative to the repo root.
from github_docs.spiders.github_spider import GithubSpider


class TestCleanText:
    """Unit tests for GithubSpider.clean_text."""

    def setup_method(self) -> None:
        self.spider = GithubSpider()

    def test_removes_newlines(self) -> None:
        assert self.spider.clean_text("hello\nworld") == "hello world"

    def test_removes_tabs(self) -> None:
        assert self.spider.clean_text("hello\tworld") == "hello world"

    def test_removes_mixed_whitespace(self) -> None:
        assert self.spider.clean_text("\n\thello\n\tworld\n\t") == "hello   world"

    def test_strips_leading_and_trailing_spaces(self) -> None:
        assert self.spider.clean_text("   hello   ") == "hello"

    def test_empty_string(self) -> None:
        assert self.spider.clean_text("") == ""

    def test_already_clean(self) -> None:
        assert self.spider.clean_text("no special chars") == "no special chars"


class TestParse:
    """Tests for GithubSpider.parse -- ensures correct Request objects are yielded."""

    def setup_method(self) -> None:
        self.spider = GithubSpider()

    def test_yields_requests_for_each_link(self, index_html_response: HtmlResponse) -> None:
        requests = list(self.spider.parse(index_html_response))
        # The fixture has 3 <a> tags
        assert len(requests) == 3

    def test_url_joining_relative(self, index_html_response: HtmlResponse) -> None:
        """Relative hrefs should be resolved against the response URL."""
        requests = list(self.spider.parse(index_html_response))
        urls = [r.url for r in requests]
        expected_repos = urljoin(index_html_response.url, "/en/rest/repos")
        expected_pulls = urljoin(index_html_response.url, "/en/rest/pulls")
        assert expected_repos in urls
        assert expected_pulls in urls

    def test_url_joining_absolute(self, index_html_response: HtmlResponse) -> None:
        """Absolute hrefs should remain unchanged."""
        requests = list(self.spider.parse(index_html_response))
        urls = [r.url for r in requests]
        assert "https://external.example.com/other" in urls


class TestParseLink:
    """Tests for GithubSpider.parse_link -- ensures correct item structure."""

    def setup_method(self) -> None:
        self.spider = GithubSpider()

    def test_yields_correct_keys(self, detail_html_response: HtmlResponse) -> None:
        items = list(self.spider.parse_link(detail_html_response))
        assert len(items) == 1
        item = items[0]
        assert "url" in item
        assert "title" in item
        assert "metadata" in item

    def test_extracts_url(self, detail_html_response: HtmlResponse) -> None:
        item = list(self.spider.parse_link(detail_html_response))[0]
        assert item["url"] == "https://docs.github.com/en/rest/repos"

    def test_extracts_title_from_headings(self, detail_html_response: HtmlResponse) -> None:
        item = list(self.spider.parse_link(detail_html_response))[0]
        assert "Repositories" in item["title"]
        assert "Create a repository" in item["title"]
        assert "Parameters" in item["title"]

    def test_extracts_meta_description(self, detail_html_response: HtmlResponse) -> None:
        item = list(self.spider.parse_link(detail_html_response))[0]
        assert item["metadata"] == "Manage repositories on GitHub."

    def test_fallback_when_no_metadata(self, detail_html_no_meta_response: HtmlResponse) -> None:
        item = list(self.spider.parse_link(detail_html_no_meta_response))[0]
        assert item["metadata"] == "No metadata available for this URL."

    def test_title_cleaned_of_whitespace(self, detail_html_no_meta_response: HtmlResponse) -> None:
        item = list(self.spider.parse_link(detail_html_no_meta_response))[0]
        # The fixture has "Some\n\tPage" in <h1>
        assert "\n" not in item["title"]
        assert "\t" not in item["title"]
