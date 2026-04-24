"""Shared pytest fixtures.

`backend/` and `frontend/` are not installed as packages — we put them on
sys.path here so tests can `import backend` and `import frontend` directly.

Importing `backend` runs `_init_db()` at module level, which loads the real
data/cars.csv into in-memory SQLite. Tests assert on query logic rather than
specific rows where possible, so the fixture catalogue staying realistic is
more useful than synthetic.
"""

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "backend"))
sys.path.insert(0, str(_ROOT / "frontend"))


@pytest.fixture(scope="session")
def client():
    """FastAPI TestClient bound to the real backend app."""
    from fastapi.testclient import TestClient

    import backend as backend_module

    return TestClient(backend_module.app)


@pytest.fixture(scope="session")
def backend_module():
    """The imported backend module, for direct access to _build_query etc."""
    import backend as backend_module

    return backend_module


@pytest.fixture(scope="session")
def frontend_module():
    """The imported frontend module, for direct access to helpers.

    Importing this is heavy (Gradio builds the Blocks at module level) — it's
    session-scoped so the cost is paid once.
    """
    import frontend as frontend_module

    return frontend_module
