"""Helpers for loading pre-saved demo case data."""

import json
from pathlib import Path
from typing import Any


class DemoCaseError(Exception):
    """Raised when demo case data is missing or invalid."""


class DemoCaseManager:
    """Loads demo case metadata and stage payloads from disk."""

    DEFAULT_BASE_DIR = Path(__file__).resolve().parents[2] / "uploads" / "demo_cases"

    def __init__(self, base_dir: str | Path | None = None):
        self.base_dir = Path(base_dir) if base_dir is not None else self.DEFAULT_BASE_DIR

    def list_cases(self) -> list[dict[str, Any]]:
        """Return metadata for all demo cases that contain case.json."""
        if not self.base_dir.exists():
            return []

        cases = []
        for case_file in sorted(self.base_dir.glob("*/case.json")):
            cases.append(self._read_json(case_file, "demo case metadata"))
        return cases

    def get_case(self, case_id: str) -> dict[str, Any]:
        """Return metadata for one demo case."""
        case_file = self._case_dir(case_id) / "case.json"
        if not case_file.exists():
            raise DemoCaseError(f"Missing demo case metadata: {case_file}")
        return self._read_json(case_file, "demo case metadata")

    def get_source(self, case_id: str) -> str:
        """Return the markdown source document for one demo case."""
        case = self.get_case(case_id)
        source_file = case.get("source_file", "source.md")
        source_path = self._case_dir(case_id) / source_file
        if not source_path.exists():
            raise DemoCaseError(f"Missing demo source file: {source_path}")
        return source_path.read_text(encoding="utf-8")

    def get_stage_data(self, case_id: str, stage_name: str) -> dict[str, Any]:
        """Return a stage JSON payload for one demo case."""
        case = self.get_case(case_id)
        stages = case.get("stages", {})
        if stage_name not in stages:
            raise DemoCaseError(f"Unknown demo stage '{stage_name}' for case '{case_id}'")

        stage_path = self._case_dir(case_id) / stages[stage_name]
        if not stage_path.exists():
            raise DemoCaseError(f"Missing demo stage file: {stage_path}")
        return self._read_json(stage_path, f"demo stage '{stage_name}'")

    def _case_dir(self, case_id: str) -> Path:
        if not case_id or "/" in case_id or ".." in case_id:
            raise DemoCaseError(f"Invalid demo case id: {case_id}")
        return self.base_dir / case_id

    @staticmethod
    def _read_json(path: Path, label: str) -> dict[str, Any]:
        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)
        except json.JSONDecodeError as error:
            raise DemoCaseError(f"Invalid {label} JSON at {path}: {error}") from error
        except OSError as error:
            raise DemoCaseError(f"Unable to read {label} at {path}: {error}") from error

        if not isinstance(data, dict):
            raise DemoCaseError(f"Invalid {label} JSON at {path}: expected object")
        return data
