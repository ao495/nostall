from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _read_text_utf8(path: Path) -> str:
    try:
        return path.read_text(encoding='utf-8')
    except (UnicodeDecodeError, UnicodeEncodeError):
        try:
            return path.read_text(encoding='utf-8-sig')
        except (UnicodeDecodeError, UnicodeEncodeError) as exc:
            pytest.fail(f'Failed to decode {path.name} as UTF-8: {exc}')
    except OSError as exc:  # pragma: no cover - surface filesystem errors clearly
        pytest.fail(f'Unable to read {path}: {exc}')


def test_readme_contains_expected_sections() -> None:
    readme_path = ROOT / 'README.md'
    assert readme_path.exists(), 'README.md is missing from repository root'

    content = _read_text_utf8(readme_path)
    lowered = content.lower()

    required_sections = ('overview', 'quick start', 'license endpoints')
    missing = [section for section in required_sections if section not in lowered]
    assert not missing, (
        'README.md is missing required section(s): ' + ', '.join(missing)
    )


def test_version_json_metadata() -> None:
    version_path = ROOT / 'version.json'
    assert version_path.exists(), 'version.json is missing from repository root'

    raw = _read_text_utf8(version_path)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        pytest.fail(f'version.json is not valid JSON: {exc}')

    assert isinstance(data, dict), 'version.json should contain a JSON object'
    assert (
        data.get('version') == '1.0.0-enterprise'
    ), 'version.json must declare version "1.0.0-enterprise"'
