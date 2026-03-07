"""Plugin registry with versioning, config, and lazy init (task-02 to task-06)."""

import logging
import threading
from typing import Any, Type

from mlflow.plugins.base import BasePlugin
from mlflow.plugins.versioning import parse_version, version_gt

logger = logging.getLogger(__name__)


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, list[tuple[str, type[BasePlugin]]]] = {}
        self._instances: dict[str, BasePlugin] = {}
        self._versions: dict[str, str] = {}
        self._configs: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def register(
        self,
        name: str,
        plugin_class: Type[BasePlugin],
        version: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        v = version or "0.0.0"
        parse_version(v)
        schema = {}
        try:
            inst = plugin_class()
            schema = getattr(inst, "get_config_schema", lambda: {})()
        except Exception:
            pass
        config = config or {}
        for key, expected_type in schema.items():
            if key not in config:
                raise ValueError(f"Missing required config key: {key!r}")
            if not isinstance(config[key], expected_type):
                raise TypeError(f"Config key {key!r} expected {expected_type}, got {type(config[key])}")
        if name not in self._plugins:
            self._plugins[name] = []
        if any(ver == v for ver, _ in self._plugins[name]):
            raise ValueError(f"Plugin already registered: {name}")
        self._plugins[name].append((v, plugin_class))
        self._configs[name] = config
        if name not in self._versions or version_gt(v, self._versions[name]):
            self._versions[name] = v

    def get(self, name: str, version: str | None = None) -> BasePlugin:
        if name not in self._plugins:
            raise KeyError(f"Plugin not registered: {name}")
        if version is not None:
            parse_version(version)
            key = (name, version)
            with self._lock:
                if key not in self._instances:
                    for v, cls in self._plugins[name]:
                        if v == version:
                            self._instances[key] = cls()
                            self._instances[key].initialize()
                            break
                    else:
                        raise KeyError(f"Plugin {name} version {version} not found")
                return self._instances[key]
        with self._lock:
            if name not in self._instances:
                best_version = self._versions.get(name)
                for v, cls in self._plugins[name]:
                    if v == best_version:
                        self._instances[name] = cls()
                        self._instances[name].initialize()
                        break
            return self._instances[name]

    def list(self) -> list[str]:
        return list(self._plugins.keys())

    def has(self, name: str) -> bool:
        return name in self._plugins

    def discover(self, group: str = "mlflow.plugins") -> None:
        from importlib.metadata import entry_points
        try:
            eps = entry_points(group=group)
        except TypeError:
            eps = entry_points().get(group, [])
        for ep in eps:
            try:
                plugin_class = ep.load()
                if not self.has(ep.name):
                    self.register(ep.name, plugin_class, version="0.0.1")
            except Exception as e:
                logger.warning("Failed to load entry point %s: %s", ep.name, e)
