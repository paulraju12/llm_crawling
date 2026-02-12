"""Tests for the LLM URL extractor module."""

import json
import os
import tempfile
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

# The module under test sits at the repo root of github_docs/.
import llm_url_extractor


# ---------------------------------------------------------------------------
# load_json
# ---------------------------------------------------------------------------

class TestLoadJson:
    """Tests for llm_url_extractor.load_json."""

    def test_load_valid_json(self, sample_json_file: str) -> None:
        data = llm_url_extractor.load_json(sample_json_file)
        assert isinstance(data, list)
        assert len(data) == 4  # including the duplicate
        assert all("url" in d and "title" in d and "description" in d for d in data)

    def test_maps_metadata_to_description(self, sample_json_file: str) -> None:
        """The source JSON uses 'metadata'; load_json should remap it to 'description'."""
        data = llm_url_extractor.load_json(sample_json_file)
        assert data[0]["description"] == "Create, manage, and control access to repositories."

    def test_load_missing_file_raises(self) -> None:
        with pytest.raises(Exception):
            llm_url_extractor.load_json("/nonexistent/path/to/file.json")

    def test_load_invalid_json_raises(self, tmp_output_file: str) -> None:
        with open(tmp_output_file, "w") as f:
            f.write("not valid json {{{")
        with pytest.raises(Exception):
            llm_url_extractor.load_json(tmp_output_file)


# ---------------------------------------------------------------------------
# is_scm_related
# ---------------------------------------------------------------------------

class TestIsScmRelated:
    """Tests for llm_url_extractor.is_scm_related with mocked OpenAI calls."""

    def test_returns_true_when_scm_related(self, mock_openai_client: MagicMock) -> None:
        with patch.object(llm_url_extractor, "client", mock_openai_client):
            result = llm_url_extractor.is_scm_related(
                "Repositories", "Manage repositories on GitHub."
            )
        assert result is True

    def test_returns_false_when_not_scm_related(self, mock_openai_client: MagicMock) -> None:
        mock_openai_client.chat.completions.create.return_value.choices[
            0
        ].message.content = "Not SCM Related"
        with patch.object(llm_url_extractor, "client", mock_openai_client):
            result = llm_url_extractor.is_scm_related(
                "Billing", "View and manage billing settings."
            )
        assert result is False

    def test_raises_on_api_error(self, mock_openai_client: MagicMock) -> None:
        mock_openai_client.chat.completions.create.side_effect = RuntimeError("API error")
        with patch.object(llm_url_extractor, "client", mock_openai_client):
            with pytest.raises(RuntimeError):
                llm_url_extractor.is_scm_related("title", "content")

    def test_sends_correct_model(self, mock_openai_client: MagicMock) -> None:
        with patch.object(llm_url_extractor, "client", mock_openai_client):
            llm_url_extractor.is_scm_related("title", "content")
        call_kwargs = mock_openai_client.chat.completions.create.call_args
        assert call_kwargs.kwargs["model"] == "gpt-4o-mini"


# ---------------------------------------------------------------------------
# save_to_json
# ---------------------------------------------------------------------------

class TestSaveToJson:
    """Tests for llm_url_extractor.save_to_json."""

    def test_saves_valid_json(self, tmp_output_file: str) -> None:
        data = [{"url": "https://example.com"}]
        llm_url_extractor.save_to_json(data, tmp_output_file)
        with open(tmp_output_file, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        assert loaded == data

    def test_saves_empty_list(self, tmp_output_file: str) -> None:
        llm_url_extractor.save_to_json([], tmp_output_file)
        with open(tmp_output_file, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        assert loaded == []

    def test_overwrites_existing_file(self, tmp_output_file: str) -> None:
        llm_url_extractor.save_to_json([{"url": "a"}], tmp_output_file)
        llm_url_extractor.save_to_json([{"url": "b"}], tmp_output_file)
        with open(tmp_output_file, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        assert loaded == [{"url": "b"}]


# ---------------------------------------------------------------------------
# main (integration with mocks)
# ---------------------------------------------------------------------------

class TestMain:
    """End-to-end test of main() with mocked I/O and OpenAI client."""

    def test_main_flow(
        self,
        sample_json_file: str,
        tmp_output_file: str,
        mock_openai_client: MagicMock,
    ) -> None:
        """main() should read input, call LLM for each unique URL, and write output."""

        # Make the mock return True for everything
        with (
            patch.object(llm_url_extractor, "client", mock_openai_client),
            patch.object(llm_url_extractor, "main", wraps=llm_url_extractor.main) as _,
        ):
            # Patch the file paths inside main()
            with (
                patch("llm_url_extractor.load_json") as mock_load,
                patch("llm_url_extractor.save_to_json") as mock_save,
                patch("llm_url_extractor.is_scm_related", return_value=True) as mock_is_scm,
            ):
                mock_load.return_value = [
                    {"url": "https://a.com", "title": "A", "description": "desc a"},
                    {"url": "https://b.com", "title": "B", "description": "desc b"},
                ]
                llm_url_extractor.main()
                # Both URLs should be classified
                assert mock_is_scm.call_count == 2
                # save_to_json should be called once
                mock_save.assert_called_once()
                saved_data = mock_save.call_args[0][0]
                assert len(saved_data) == 2

    def test_main_skips_empty_description(self, mock_openai_client: MagicMock) -> None:
        """URLs with empty description should be skipped entirely."""
        with (
            patch("llm_url_extractor.load_json") as mock_load,
            patch("llm_url_extractor.save_to_json") as mock_save,
            patch("llm_url_extractor.is_scm_related") as mock_is_scm,
        ):
            mock_load.return_value = [
                {"url": "https://a.com", "title": "A", "description": ""},
            ]
            llm_url_extractor.main()
            mock_is_scm.assert_not_called()


class TestDuplicateFiltering:
    """Verify that duplicate URLs are only processed once."""

    def test_duplicate_urls_filtered(self, mock_openai_client: MagicMock) -> None:
        with (
            patch("llm_url_extractor.load_json") as mock_load,
            patch("llm_url_extractor.save_to_json"),
            patch("llm_url_extractor.is_scm_related", return_value=True) as mock_is_scm,
        ):
            mock_load.return_value = [
                {"url": "https://a.com", "title": "A", "description": "desc"},
                {"url": "https://a.com", "title": "A", "description": "desc"},
                {"url": "https://b.com", "title": "B", "description": "desc"},
            ]
            llm_url_extractor.main()
            # Only 2 unique URLs should be checked
            assert mock_is_scm.call_count == 2
