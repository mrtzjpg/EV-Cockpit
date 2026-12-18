"""Pure path validation helpers for safe JSON import services."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path


def resolve_allowed_import_path(
    raw_path: str,
    config_dir: str,
    is_allowed_path: Callable[[str], bool],
) -> tuple[Path | None, str]:
    """Resolve and validate a user-supplied JSON import path against Home Assistant allowlists.

    Returns ``(resolved_path, status)`` where ``status`` is one of:
    ``"empty"``, ``"disallowed"``, ``"not_found"``, or ``"ok"``.
    """
    raw = str(raw_path or "").strip()
    if not raw:
        return None, "empty"

    p_raw = Path(raw)
    cfg = Path(config_dir)
    candidates: list[Path] = []
    if p_raw.is_absolute():
        candidates.append(p_raw)
    else:
        candidates.append(cfg / raw)
        candidates.append(cfg / "www" / p_raw.name)
        candidates.append(cfg / p_raw.name)
        if raw.startswith("local/"):
            candidates.append(cfg / "www" / raw[6:])

    allowed_candidates: list[Path] = []
    seen: set[Path] = set()
    for cand in candidates:
        try:
            resolved = cand.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if is_allowed_path(str(resolved)):
            allowed_candidates.append(resolved)

    if not allowed_candidates:
        return None, "disallowed"

    for resolved in allowed_candidates:
        if resolved.exists() and resolved.is_file():
            return resolved, "ok"

    return None, "not_found"
