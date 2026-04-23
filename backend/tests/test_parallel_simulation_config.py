"""
Parallel simulation configuration tests.
"""

import importlib


def test_parallel_simulation_reads_platform_specific_llm_semaphore(monkeypatch):
    monkeypatch.setenv("OASIS_TWITTER_LLM_CONCURRENCY", "12")
    monkeypatch.setenv("OASIS_REDDIT_LLM_CONCURRENCY", "7")

    simulation_script = importlib.reload(importlib.import_module("scripts.run_parallel_simulation"))

    assert simulation_script.get_platform_llm_concurrency("twitter") == 12
    assert simulation_script.get_platform_llm_concurrency("reddit") == 7


def test_parallel_simulation_warns_when_boost_llm_missing(monkeypatch, capsys):
    monkeypatch.delenv("LLM_BOOST_API_KEY", raising=False)
    monkeypatch.delenv("LLM_BOOST_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_BOOST_MODEL_NAME", raising=False)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("LLM_MODEL_NAME", "test-model")

    simulation_script = importlib.reload(importlib.import_module("scripts.run_parallel_simulation"))

    class FakeFactory:
        @staticmethod
        def create(**kwargs):
            return kwargs

    monkeypatch.setattr(simulation_script, "ModelFactory", FakeFactory)

    simulation_script.create_model({}, use_boost=True)
    output = capsys.readouterr().out

    assert "LLM_BOOST" in output
    assert "回退到通用LLM" in output
