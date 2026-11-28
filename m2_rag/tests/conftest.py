"""Fixtures de M2. Los tests no llaman a ninguna API ni escriben en el data/metrics.jsonl ni en la caché reales."""
import pytest

from common import metrics


@pytest.fixture(autouse=True)
def metricas_temporales(tmp_path, monkeypatch):
    ruta = tmp_path / "metrics.jsonl"
    monkeypatch.setattr(metrics, "METRICS_PATH", ruta)
    return ruta


@pytest.fixture(autouse=True)
def cache_temporal(tmp_path, monkeypatch):
    """Cada test usa una caché vacía en una carpeta temporal (y encendida, aunque el .env la apague)."""
    monkeypatch.setenv("CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("CACHE_ENABLED", "true")
