import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.fixture
def fake_model(monkeypatch):
    from fake_llm import fake_chat
    import specialists.common as common
    monkeypatch.setattr(common, "chat", fake_chat)
    return fake_chat


@pytest.fixture
def data():
    return ROOT / "data" / "sample"
