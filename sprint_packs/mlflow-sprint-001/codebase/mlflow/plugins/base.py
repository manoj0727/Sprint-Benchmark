"""Base plugin interface for MLflow plugins."""

from abc import ABC, abstractmethod


class BasePlugin(ABC):
    """Base class for all MLflow plugins.

    Plugins must subclass this and implement the required methods.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the plugin name."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Return the plugin version string (semver)."""

    def initialize(self) -> None:
        """Called when the plugin is first loaded. Override for setup logic."""
        pass

    def cleanup(self) -> None:
        """Called when the plugin is unloaded. Override for teardown logic."""
        pass

    def get_config_schema(self) -> dict:
        """Return a dict describing required configuration.

        Format: {"key_name": type} where type is a Python type (str, int, etc.)
        Return empty dict if no configuration is required.
        """
        return {}
