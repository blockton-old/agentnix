import copy
import pytest
from agentnix.config.loader import DEFAULT
from agentnix.state.paths import Paths


@pytest.fixture
def paths(tmp_path):
    return Paths(tmp_path / "home", tmp_path / "config.json", tmp_path / "state")


@pytest.fixture
def config():
    return copy.deepcopy(DEFAULT)
