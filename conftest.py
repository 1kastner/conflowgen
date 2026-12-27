import plotly.graph_objects as go
import pytest


@pytest.fixture(autouse=True)
def suppress_plotly_display(monkeypatch):
    monkeypatch.setattr(go.Figure, "show", lambda self, *args, **kwargs: None)
