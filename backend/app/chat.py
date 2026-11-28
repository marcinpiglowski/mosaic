"""Rozmowa z agentem: sesje ADK i zamiana zdarzeń agenta na zdarzenia czatu dla frontendu."""

from collections.abc import AsyncIterator
from typing import Literal

from google.adk.agents import LlmAgent

# StreamingMode nie jest publicznie re-eksportowany przez ADK – importujemy z modułu źródłowego.
from google.adk.agents._streaming_mode import StreamingMode
from google.adk.agents.run_config import RunConfig
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, ConfigDict

from app.agent import SAVED_VIEW_STATE_KEY, VIEW_STATE_KEY
from app.models import ViewDefinition

APP_NAME = "mosaic"
USER_ID = "owner"  # POC działa dla jednego użytkownika


class ChatEvent(BaseModel):
    """Zdarzenie wysyłane do frontendu w strumieniu SSE."""

    model_config = ConfigDict(frozen=True)

    type: Literal["text", "tool", "view", "saved", "error", "done"]
    text: str | None = None
    tool: str | None = None
    view: ViewDefinition | None = None
    saved: dict[str, object] | None = None


class ChatService:
    """Przekazuje wiadomości do agenta i strumieniuje jego odpowiedź oraz zmiany widoku."""

    def __init__(self, agent: LlmAgent) -> None:
        self._sessions = InMemorySessionService()
        self._runner = Runner(app_name=APP_NAME, agent=agent, session_service=self._sessions)

    async def send(
        self, session_id: str, message: str, view: ViewDefinition | None
    ) -> AsyncIterator[ChatEvent]:
        """Wysyła wiadomość; `view` to widok, który użytkownik ma teraz na tablicy."""
        await self._ensure_session(session_id)
        # Frontend jest źródłem prawdy o tablicy (widok mógł zostać otwarty z menu),
        # więc przed każdą wiadomością nadpisujemy widok w stanie sesji.
        state_delta: dict[str, object] = {
            VIEW_STATE_KEY: view.model_dump(mode="json") if view else None,
            SAVED_VIEW_STATE_KEY: None,
        }
        content = types.Content(role="user", parts=[types.Part(text=message)])
        run_config = RunConfig(streaming_mode=StreamingMode.SSE)
        streamed_text = False
        async for event in self._runner.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=content,
            state_delta=state_delta,
            run_config=run_config,
        ):
            for chat_event in self._translate(event, streamed_text):
                streamed_text = streamed_text or (chat_event.type == "text" and bool(event.partial))
                yield chat_event
            if not event.partial:
                # Kolejna odpowiedź modelu (po wywołaniu narzędzia) zaczyna nowy fragment tekstu.
                streamed_text = False
        yield ChatEvent(type="done")

    def _translate(self, event: Event, streamed_text: bool) -> list[ChatEvent]:
        if event.error_message:
            return [ChatEvent(type="error", text=event.error_message)]
        # Wywołania narzędzi przychodzą też we fragmentach strumienia – bierzemy pełne zdarzenia.
        calls = [] if event.partial else event.get_function_calls()
        events = [ChatEvent(type="tool", tool=call.name) for call in calls]
        # W trybie strumieniowym tekst przychodzi kawałkami (partial), a na końcu raz jeszcze
        # w całości – całość pomijamy, jeśli kawałki już poszły do frontendu.
        if event.content and event.content.parts and (event.partial or not streamed_text):
            text = "".join(
                part.text for part in event.content.parts if part.text and not part.thought
            )
            if text and event.author != "user":
                events.append(ChatEvent(type="text", text=text))
        delta = event.actions.state_delta if event.actions else {}
        if delta.get(VIEW_STATE_KEY):
            events.append(
                ChatEvent(type="view", view=ViewDefinition.model_validate(delta[VIEW_STATE_KEY]))
            )
        if delta.get(SAVED_VIEW_STATE_KEY):
            events.append(ChatEvent(type="saved", saved=delta[SAVED_VIEW_STATE_KEY]))
        return events

    async def _ensure_session(self, session_id: str) -> None:
        session = await self._sessions.get_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=session_id
        )
        if session is None:
            await self._sessions.create_session(
                app_name=APP_NAME, user_id=USER_ID, session_id=session_id
            )
