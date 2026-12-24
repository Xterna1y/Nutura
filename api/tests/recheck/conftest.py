from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a recheck test tried to use the network")

    monkeypatch.setattr("socket.socket.connect", refuse)


@pytest.fixture
def saved():
    return lambda name: (Path(__file__).parent / "pages" / f"{name}.html").read_text(encoding="utf-8")
