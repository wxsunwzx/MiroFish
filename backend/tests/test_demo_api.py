from app import create_app


class TestConfig:
    TESTING = True
    DEBUG = True


def create_client():
    app = create_app(TestConfig)
    return app.test_client()


def test_demo_cases_endpoint_returns_default_case():
    client = create_client()

    response = client.get("/api/demo/cases")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["count"] >= 1
    assert payload["data"][0]["id"] == "agent_company_evolution"


def test_demo_case_detail_endpoint_returns_metadata():
    client = create_client()

    response = client.get("/api/demo/cases/agent_company_evolution")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["id"] == "agent_company_evolution"
    assert "stages" in payload["data"]


def test_demo_case_start_endpoint_returns_demo_project_context():
    client = create_client()

    response = client.post("/api/demo/cases/agent_company_evolution/start")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["demo_mode"] is True
    assert payload["data"]["case_id"] == "agent_company_evolution"
    assert payload["data"]["project_id"] == "demo_agent_company_evolution"
    assert payload["data"]["entry_path"] == "/process/demo_agent_company_evolution"


def test_demo_stage_endpoint_returns_stage_payload():
    client = create_client()

    response = client.get("/api/demo/cases/agent_company_evolution/stage/simulation")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["case_id"] == "agent_company_evolution"
    assert len(payload["data"]["timeline"]) >= 3


def test_demo_stage_endpoint_reports_unknown_stage():
    client = create_client()

    response = client.get("/api/demo/cases/agent_company_evolution/stage/not_a_stage")

    assert response.status_code == 400
    payload = response.get_json()
    assert payload["success"] is False
    assert "Unknown demo stage" in payload["error"]
