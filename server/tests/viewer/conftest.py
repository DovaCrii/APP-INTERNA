"""Pruebas de SOFOS Viewer (ADR 0054). Solo corren con sus ajustes: `pixi run test-viewer`."""

from __future__ import annotations

import pytest
from django.conf import settings

if not getattr(settings, "SOFOS_VIEWER", False):  # con los ajustes de la plataforma no aplican
    collect_ignore_glob = ["test_*.py"]


@pytest.fixture(autouse=True)
def _on_commit_inmediato(monkeypatch):
    from django.db import transaction

    monkeypatch.setattr(transaction, "on_commit", lambda func, using=None, robust=False: func())
