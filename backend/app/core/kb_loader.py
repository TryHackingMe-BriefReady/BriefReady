"""Knowledge base loader and structural integrity validator."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.config import get_settings
from app.core.dimensions import VALID_DIMENSION_KEYS
from app.schemas import CategoryInfo, KBEntry


class KBCatalogFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    entries: list[KBEntry] = Field(..., min_length=1)


@dataclass(frozen=True)
class LoadedCategoryKB:
    info: CategoryInfo
    entries: tuple[KBEntry, ...]
    by_id: dict[str, KBEntry]


class KBValidationError(ValueError):
    """Raised when a knowledge base JSON file fails schema or graph validation."""


def _detect_cycle(entries_by_id: dict[str, KBEntry]) -> list[str] | None:
    """Return a cycle path if depends_on contains a cycle, else None."""
    visiting: set[str] = set()
    visited: set[str] = set()

    def dfs(node_id: str, path: list[str]) -> list[str] | None:
        visiting.add(node_id)
        for dep_id in entries_by_id[node_id].depends_on:
            if dep_id in visiting:
                return [*path, dep_id]
            if dep_id not in visited:
                cyc = dfs(dep_id, [*path, dep_id])
                if cyc:
                    return cyc
        visiting.remove(node_id)
        visited.add(node_id)
        return None

    for eid in entries_by_id:
        if eid not in visited:
            cyc = dfs(eid, [eid])
            if cyc:
                return cyc
    return None


def validate_catalog(catalog: KBCatalogFile, source_name: str = "<memory>") -> LoadedCategoryKB:
    """Validate IDs, dimension keys, depends_on references, and DAG acyclicity."""
    by_id: dict[str, KBEntry] = {}
    for entry in catalog.entries:
        if entry.id in by_id:
            raise KBValidationError(
                f"{source_name}: duplicate KB entry id '{entry.id}'."
            )
        if entry.dimension not in VALID_DIMENSION_KEYS:
            raise KBValidationError(
                f"{source_name}: entry '{entry.id}' has unknown dimension '{entry.dimension}'."
            )
        by_id[entry.id] = entry

    for entry in catalog.entries:
        for dep_id in entry.depends_on:
            if dep_id == entry.id:
                raise KBValidationError(
                    f"{source_name}: entry '{entry.id}' cannot depend on itself."
                )
            if dep_id not in by_id:
                raise KBValidationError(
                    f"{source_name}: entry '{entry.id}' depends_on unknown id '{dep_id}'."
                )

    cycle = _detect_cycle(by_id)
    if cycle:
        raise KBValidationError(
            f"{source_name}: dependency cycle detected: {' -> '.join(cycle)}"
        )

    return LoadedCategoryKB(
        info=CategoryInfo(
            id=catalog.id,
            name=catalog.name,
            description=catalog.description,
            entry_count=len(catalog.entries),
        ),
        entries=tuple(catalog.entries),
        by_id=by_id,
    )


@lru_cache(maxsize=4)
def load_all_kbs(kb_dir_str: str | None = None) -> dict[str, LoadedCategoryKB]:
    """Load and validate every *.json file in the KB directory."""
    kb_dir = Path(kb_dir_str) if kb_dir_str else get_settings().kb_dir
    if not kb_dir.exists():
        raise KBValidationError(f"KB directory does not exist: {kb_dir}")

    catalogs: dict[str, LoadedCategoryKB] = {}
    for json_path in sorted(kb_dir.glob("*.json")):
        raw = json.loads(json_path.read_text(encoding="utf-8"))
        parsed = KBCatalogFile.model_validate(raw)
        loaded = validate_catalog(parsed, source_name=json_path.name)
        catalogs[loaded.info.id] = loaded

    if "general" not in catalogs:
        raise KBValidationError("Required fallback category 'general.json' not found.")
    return catalogs


def list_categories(kb_dir: Path | None = None) -> list[CategoryInfo]:
    """Return sorted CategoryInfo metadata for all available KB categories."""
    catalogs = load_all_kbs(str(kb_dir) if kb_dir else None)
    ordered = sorted(
        catalogs.values(),
        key=lambda c: (c.info.id == "general", c.info.name.lower()),
    )
    return [c.info for c in ordered]


def get_category_kb(category_id: str, kb_dir: Path | None = None) -> LoadedCategoryKB:
    """Return LoadedCategoryKB for category_id, falling back to 'general'."""
    catalogs = load_all_kbs(str(kb_dir) if kb_dir else None)
    return catalogs.get(category_id) or catalogs["general"]
