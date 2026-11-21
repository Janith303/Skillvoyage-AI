"""HTTP API for the React frontend. Start it with ``python -m skillvoyage.api``."""

from skillvoyage.api.app import create_app

__all__ = ["create_app"]
