import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fplstocks import clean, mock  # noqa: E402


@pytest.fixture(scope="session")
def raw():
    return mock.generate(current_gw=17, seed=11)


@pytest.fixture(scope="session")
def tables(raw):
    return clean.tables(raw)
