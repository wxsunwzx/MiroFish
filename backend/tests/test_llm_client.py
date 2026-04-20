from types import SimpleNamespace

import pytest

from app.utils.llm_client import LLMClient


class FakeMessage:
    def __init__(self, content, reasoning_content=None, refusal=None):
        self.content = content
        self.reasoning_content = reasoning_content
        self.refusal = refusal

    def model_dump(self):
        return {
            "content": self.content,
            "reasoning_content": self.reasoning_content,
            "refusal": self.refusal,
            "provider_specific_fields": {
                "reasoning_content": self.reasoning_content,
                "refusal": self.refusal,
            },
        }


class FakeCompletions:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self._responses.pop(0)


def make_response(content, finish_reason="stop", reasoning_content=None):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=FakeMessage(content=content, reasoning_content=reasoning_content),
                finish_reason=finish_reason,
            )
        ]
    )


def make_client(responses):
    completions = FakeCompletions(responses)
    client = LLMClient.__new__(LLMClient)
    client.api_key = "test-key"
    client.base_url = "http://test.local/v1"
    client.model = "test-model"
    client.client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return client, completions


def test_chat_retries_when_reasoning_uses_all_tokens():
    client, completions = make_client([
        make_response(
            content=None,
            finish_reason="length",
            reasoning_content="long reasoning without final answer",
        ),
        make_response(content='{"ok": true}', finish_reason="stop"),
    ])

    result = client.chat(
        messages=[{"role": "user", "content": "hello"}],
        temperature=0.3,
        max_tokens=4096,
        response_format={"type": "json_object"},
    )

    assert result == '{"ok": true}'
    assert len(completions.calls) == 2
    assert completions.calls[0]["max_tokens"] == 4096
    assert completions.calls[1]["max_tokens"] == 8192


def test_chat_raises_clear_error_when_content_missing_without_retry_path():
    client, _ = make_client([
        make_response(content=None, finish_reason="stop", reasoning_content="reasoning only"),
    ])

    with pytest.raises(ValueError, match="LLM returned no assistant content"):
        client.chat(messages=[{"role": "user", "content": "hello"}], max_tokens=512)
