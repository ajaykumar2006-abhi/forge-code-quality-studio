"""Shared application context for FORGE screens."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..core.config import AppPaths, SettingsManager
from ..services.api_lab import ApiService
from ..services.controller import ProjectController
from ..services.history_store import HistoryStore


@dataclass
class ForgeContext:
    settings: SettingsManager
    paths: AppPaths
    store: HistoryStore
    controller: ProjectController
    api: ApiService
    notify: Callable[[str, str], None]
    navigate: Callable[[str], None]
