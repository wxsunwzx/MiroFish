from pathlib import Path

import pytest

from app.services.demo_case_manager import DemoCaseError, DemoCaseManager


def test_default_demo_case_metadata_can_be_loaded():
    manager = DemoCaseManager()

    case = manager.get_case("agent_company_evolution")

    assert case["id"] == "agent_company_evolution"
    assert "agent 员工" in case["title"]
    assert case["source_file"] == "source.md"
    assert set(case["stages"]) == {
        "ontology",
        "graph",
        "environment",
        "simulation",
        "report",
        "interaction",
    }


def test_default_demo_case_stage_data_can_be_loaded():
    manager = DemoCaseManager()

    graph = manager.get_stage_data("agent_company_evolution", "graph")
    simulation = manager.get_stage_data("agent_company_evolution", "simulation")

    assert graph["case_id"] == "agent_company_evolution"
    assert len(graph["nodes"]) >= 5
    assert len(graph["edges"]) >= 5
    assert simulation["case_id"] == "agent_company_evolution"
    assert len(simulation["timeline"]) >= 3


def test_missing_stage_file_reports_clear_error(tmp_path):
    case_dir = tmp_path / "demo_cases" / "broken_case"
    case_dir.mkdir(parents=True)
    (case_dir / "case.json").write_text(
        '{"id":"broken_case","title":"Broken","stages":{"graph":"graph.json"}}',
        encoding="utf-8",
    )
    manager = DemoCaseManager(base_dir=tmp_path / "demo_cases")

    with pytest.raises(DemoCaseError, match="Missing demo stage file"):
        manager.get_stage_data("broken_case", "graph")
