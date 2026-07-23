"""VizMind ASGI application entry point."""

from app.core.bootstrap import create_application

app = create_application()
