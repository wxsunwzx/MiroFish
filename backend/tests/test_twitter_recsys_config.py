"""
Twitter recommendation system configuration tests.
"""

import importlib


SCRIPT_MODULES = [
    "scripts.run_parallel_simulation",
    "scripts.run_twitter_simulation",
]


def test_twitter_recsys_can_use_twhin(monkeypatch):
    """Twitter simulation should still support the original twhin recommender."""
    monkeypatch.setenv("OASIS_TWITTER_RECSYS", "twhin-bert")

    for module_name in SCRIPT_MODULES:
        simulation_script = importlib.import_module(module_name)
        assert simulation_script.get_twitter_recsys_type() == "twhin-bert"


def test_twitter_recsys_can_use_random(monkeypatch):
    """Local runs should be able to avoid Hugging Face model downloads."""
    monkeypatch.setenv("OASIS_TWITTER_RECSYS", "random")

    for module_name in SCRIPT_MODULES:
        simulation_script = importlib.import_module(module_name)
        assert simulation_script.get_twitter_recsys_type() == "random"
