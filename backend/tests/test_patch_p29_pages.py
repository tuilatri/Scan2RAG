import importlib.util
import pathlib

import pytest

_SCRIPT = (
    pathlib.Path(__file__).resolve().parents[2]
    / "scripts"
    / "patch_p29_vl_appendix.py"
)
_spec = importlib.util.spec_from_file_location("patch_p29_vl_appendix", _SCRIPT)
_patch = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_patch)


def test_parse_pages_default_is_full_range():
    assert _patch.parse_pages(None) == list(range(23, 50))
    assert _patch.parse_pages(" ") == list(range(23, 50))


def test_parse_pages_subset_sorted_unique():
    assert _patch.parse_pages("38,37") == [37, 38]
    assert _patch.parse_pages("37, 37,38") == [37, 38]


def test_parse_pages_rejects_out_of_range():
    with pytest.raises(ValueError):
        _patch.parse_pages("50")
    with pytest.raises(ValueError):
        _patch.parse_pages("22,37")
