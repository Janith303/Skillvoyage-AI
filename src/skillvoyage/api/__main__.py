"""Run the API on http://127.0.0.1:8000: ``python -m skillvoyage.api``."""

import uvicorn

from skillvoyage.api.app import create_app


def main() -> None:
    """Start the server. Live model if a provider key is set in ``.env``, otherwise the stub."""
    uvicorn.run(create_app(), host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
