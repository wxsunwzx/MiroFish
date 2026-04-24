"""Demo mode API routes."""

from . import ApiResponse, demo_bp
from ..services.demo_case_manager import DemoCaseError, DemoCaseManager


demo_case_manager = DemoCaseManager()


@demo_bp.route('/cases', methods=['GET'])
def list_demo_cases():
    """List available demo cases."""
    cases = demo_case_manager.list_cases()
    return ApiResponse.success(cases, count=len(cases))


@demo_bp.route('/cases/<case_id>', methods=['GET'])
def get_demo_case(case_id: str):
    """Return metadata for one demo case."""
    try:
        case = demo_case_manager.get_case(case_id)
    except DemoCaseError as error:
        return _demo_error_response(error)
    return ApiResponse.success(case)


@demo_bp.route('/cases/<case_id>/start', methods=['POST'])
def start_demo_case(case_id: str):
    """Create a lightweight frontend context for a demo project."""
    try:
        case = demo_case_manager.get_case(case_id)
    except DemoCaseError as error:
        return _demo_error_response(error)

    project_id = f"demo_{case_id}"
    return ApiResponse.success(
        {
            "demo_mode": True,
            "case_id": case_id,
            "case_title": case.get("title"),
            "project_id": project_id,
            "entry_path": f"/process/{project_id}",
            "stages": case.get("stages", {}),
            "demo_notice": case.get("demo_notice"),
        }
    )


@demo_bp.route('/cases/<case_id>/stage/<stage_name>', methods=['GET'])
def get_demo_stage(case_id: str, stage_name: str):
    """Return pre-saved mock data for one demo stage."""
    try:
        stage_data = demo_case_manager.get_stage_data(case_id, stage_name)
    except DemoCaseError as error:
        return _demo_error_response(error)
    return ApiResponse.success(stage_data)


def _demo_error_response(error: DemoCaseError):
    message = str(error)
    if message.startswith("Missing demo case metadata"):
        return ApiResponse.not_found(message)
    if message.startswith("Unknown demo stage") or message.startswith("Invalid demo case id"):
        return ApiResponse.bad_request(message)
    return ApiResponse.error(message)
