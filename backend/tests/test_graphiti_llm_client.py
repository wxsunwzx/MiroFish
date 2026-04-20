from pydantic import BaseModel

from app.utils.graphiti_llm_client import _coerce_to_model, _fill_missing_fields


class OrganizationAttrs(BaseModel):
    org_name: str
    org_type: str
    description: str


class EdgeDuplicateModel(BaseModel):
    duplicate_fact_id: int
    contradicted_facts: list[int]


def test_fill_missing_fields_uses_summary_for_required_strings():
    filled = _fill_missing_fields(
        {"summary": "智能中台团队，负责中台开发。"},
        OrganizationAttrs,
    )

    assert filled["org_name"] == "智能中台团队，负责中台开发。"
    assert filled["org_type"] == "智能中台团队，负责中台开发。"
    assert filled["description"] == "智能中台团队，负责中台开发。"


def test_coerce_to_model_normalizes_integer_fields():
    coerced = _coerce_to_model(
        {
            "duplicate_fact_id": "18164361-0e7b-4682-bed7-391771a0eb34",
            "contradicted_facts": ["1", "oops", 3],
        },
        EdgeDuplicateModel,
    )

    assert coerced["duplicate_fact_id"] == -1
    assert coerced["contradicted_facts"] == [1, 3]
