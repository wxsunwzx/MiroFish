from unittest.mock import Mock

from app.config import Config
from app.services.ontology_generator import OntologyGenerator


def test_generate_uses_configured_ontology_max_tokens(monkeypatch):
    llm_client = Mock()
    llm_client.chat_json.return_value = {
        "entity_types": [],
        "edge_types": [],
        "analysis_summary": "ok",
    }
    generator = OntologyGenerator(llm_client=llm_client)

    monkeypatch.setattr(Config, "ONTOLOGY_MAX_TOKENS", 12345)

    result = generator.generate(
        document_texts=["文档内容"],
        simulation_requirement="分析舆情结构",
    )

    assert result["analysis_summary"] == "ok"
    assert llm_client.chat_json.call_args.kwargs["max_tokens"] == 12345
