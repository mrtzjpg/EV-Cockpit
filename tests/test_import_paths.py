"""Unit tests for import_paths allowlist validation."""
from __future__ import annotations

from pathlib import Path

from logic.import_paths import resolve_allowed_import_path


def test_empty_path() -> None:
    resolved, status = resolve_allowed_import_path("", "/config", lambda _: True)
    assert resolved is None
    assert status == "empty"


def test_disallowed_absolute_path_rejected(tmp_path: Path) -> None:
    secret = tmp_path / "secret.json"
    secret.write_text("[]", encoding="utf-8")
    cfg_dir = tmp_path / "ha_config"
    cfg_dir.mkdir()

    resolved, status = resolve_allowed_import_path(
        str(secret),
        str(cfg_dir),
        lambda p: str(Path(p)).startswith(str(cfg_dir.resolve())),
    )
    assert resolved is None
    assert status == "disallowed"


def test_traversal_relative_path_rejected(tmp_path: Path) -> None:
    outside = tmp_path / "secrets.json"
    outside.write_text("[]", encoding="utf-8")
    cfg_dir = tmp_path / "ha_config"
    www_dir = cfg_dir / "www"
    www_dir.mkdir(parents=True)

    # All candidate fallbacks resolve outside allowlist if allowlist is restricted to www_dir/imports
    allowed_dir = (www_dir / "imports").resolve()
    allowed_dir.mkdir()

    resolved, status = resolve_allowed_import_path(
        "../../secrets.json",
        str(cfg_dir),
        lambda p: Path(p).is_relative_to(allowed_dir),
    )
    assert resolved is None
    assert status == "disallowed"


def test_local_relative_path_allowed_and_found(tmp_path: Path) -> None:
    cfg_dir = tmp_path / "ha_config"
    www_dir = cfg_dir / "www"
    www_dir.mkdir(parents=True)
    trips_file = www_dir / "trips.json"
    trips_file.write_text("[]", encoding="utf-8")

    resolved, status = resolve_allowed_import_path(
        "local/trips.json",
        str(cfg_dir),
        lambda p: Path(p).is_relative_to(cfg_dir.resolve()),
    )
    assert status == "ok"
    assert resolved == trips_file.resolve()


def test_allowed_but_missing_returns_not_found(tmp_path: Path) -> None:
    cfg_dir = tmp_path / "ha_config"
    (cfg_dir / "www").mkdir(parents=True)

    resolved, status = resolve_allowed_import_path(
        "missing.json",
        str(cfg_dir),
        lambda p: Path(p).is_relative_to(cfg_dir.resolve()),
    )
    assert resolved is None
    assert status == "not_found"
