"""Punkt wejścia `adk web`: udostępnia `root_agent` złożony tak samo jak w aplikacji."""

from app.bootstrap import Services
from app.settings import Settings

root_agent = Services.from_settings(Settings()).create_agent()
