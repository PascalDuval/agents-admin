"""Fixtures partagées des tests d'ingestion."""

from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "xml"


@pytest.fixture
def xml_bytes():
    """Renvoie une fonction qui lit les octets d'une fixture XML."""

    def _read(name: str) -> bytes:
        return (FIXTURES / name).read_bytes()

    return _read
