"""Verify immutable archive pins without network access."""

import importlib.util
import sys
from pathlib import Path

import pytest

path = Path(__file__).resolve().parents[2] / "scripts/fetch_external.py"
spec = importlib.util.spec_from_file_location("fetch_external_test", path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)


def test_archive_hash_detects_corruption(tmp_path):
    archive = tmp_path / "sample.rar"
    archive.write_bytes(b"abc")
    known = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert module.verify_archive(archive, known) == known
    archive.write_bytes(b"abd")
    with pytest.raises(RuntimeError, match="hash"):
        module.verify_archive(archive, known)
