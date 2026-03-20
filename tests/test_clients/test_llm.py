"""Tests for the LLM client."""

from unittest.mock import MagicMock, patch

from carbonshift.core.clients.llm import LLMClient
from carbonshift.core.models import CloudProvider, ScanResult


class TestLLMClient:
    def test_not_configured_without_keys(self):
        client = LLMClient(anthropic_api_key="", openai_api_key="")
        assert not client.is_configured

    def test_configured_with_anthropic_key(self):
        client = LLMClient(anthropic_api_key="test-key")
        assert client.is_configured

    def test_configured_with_openai_key(self):
        client = LLMClient(openai_api_key="test-key")
        assert client.is_configured

    def test_env_var_config(self):
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "ak", "OPENAI_API_KEY": "ok"}):
            client = LLMClient()
            assert client.anthropic_api_key == "ak"
            assert client.openai_api_key == "ok"
            assert client.is_configured

    def test_anthropic_success(self):
        client = LLMClient(anthropic_api_key="test-key")
        result = ScanResult(
            total_carbon_kg_per_month=10.0,
            total_operational_kwh_per_month=50.0,
            resource_count=3,
        )

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "content": [{"text": "Here are 3 recommendations..."}]
        }
        mock_response.raise_for_status = MagicMock()

        with patch("carbonshift.core.clients.llm.httpx") as mock_httpx:
            mock_client = MagicMock()
            mock_client.post.return_value = mock_response
            mock_httpx.Client.return_value.__enter__ = MagicMock(return_value=mock_client)
            mock_httpx.Client.return_value.__exit__ = MagicMock(return_value=False)
            mock_httpx.HTTPError = Exception

            text = client.generate_insights(result, {"total_carbon_kg": 10.0})
            assert "recommendations" in text

    def test_anthropic_failure_falls_back_to_openai(self):
        client = LLMClient(anthropic_api_key="ak", openai_api_key="ok")
        result = ScanResult(
            total_carbon_kg_per_month=10.0,
            total_operational_kwh_per_month=50.0,
            resource_count=3,
        )

        mock_fail = MagicMock(side_effect=Exception("API error"))
        mock_success = MagicMock()
        mock_success.json.return_value = {
            "choices": [{"message": {"content": "OpenAI suggestions..."}}]
        }
        mock_success.raise_for_status = MagicMock()

        call_count = 0

        def mock_post(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("API error")
            return mock_success

        with patch("carbonshift.core.clients.llm.httpx") as mock_httpx:
            mock_client = MagicMock()
            mock_client.post = mock_post
            mock_httpx.Client.return_value.__enter__ = MagicMock(return_value=mock_client)
            mock_httpx.Client.return_value.__exit__ = MagicMock(return_value=False)
            mock_httpx.HTTPError = Exception

            text = client.generate_insights(result, {"total_carbon_kg": 10.0})
            assert "OpenAI" in text

    def test_all_apis_fail_returns_error_message(self):
        client = LLMClient(anthropic_api_key="ak", openai_api_key="ok")
        result = ScanResult(
            total_carbon_kg_per_month=10.0,
            total_operational_kwh_per_month=50.0,
            resource_count=3,
        )

        with patch("carbonshift.core.clients.llm.httpx") as mock_httpx:
            mock_client = MagicMock()
            mock_client.post.side_effect = Exception("fail")
            mock_httpx.Client.return_value.__enter__ = MagicMock(return_value=mock_client)
            mock_httpx.Client.return_value.__exit__ = MagicMock(return_value=False)
            mock_httpx.HTTPError = Exception

            text = client.generate_insights(result, {"total_carbon_kg": 10.0})
            assert "Unable to generate insights" in text
