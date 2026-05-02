from __future__ import annotations

import importlib.util
from pathlib import Path

RFC_DIR = Path(__file__).resolve().parents[1]
MODULE_PATH = RFC_DIR / 'validate_rfc.py'
SPEC = importlib.util.spec_from_file_location('axiom_rfc_validate', MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f'Unable to load validator module from {MODULE_PATH}')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
validate_rfc = MODULE.validate_rfc


def test_process_rfc_validates_cleanly():
    errors = validate_rfc(RFC_DIR / '0001-rfc-process.md')
    assert errors == []


def test_template_has_required_shape():
    errors = validate_rfc(RFC_DIR / '0000-template.md')
    assert errors == []
