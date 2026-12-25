"""The real model: LangChain ChatOpenAI pointed at OpenRouter.

Every LLM step in the graph only needs one thing: "give me an answer in THIS
Pydantic shape". So the whole app talks to the model through one method,
`structured(schema, messages)`. The demo model (demo_llm.py) and the test
fakes have the same method, so they can be swapped in without touching nodes.
"""
import logging

from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.config import Settings

log = logging.getLogger(__name__)
OPENROUTER_URL = "https://openrouter.ai/api/v1"


class OpenRouterLLM:
    def __init__(self, settings: Settings):
        if not settings.api_key:
            raise RuntimeError("OPENROUTER_API_KEY is empty. Set it in .env or run with DEMO_MODE=1.")
        self.name = settings.model
        self.models = [self._chat(settings.model, settings), self._chat(settings.fallback_model, settings)]
        self.calls = 0  # how many requests we sent; the free tier is small

    @staticmethod
    def _chat(model: str, settings: Settings) -> ChatOpenAI:
        # timeout: free models can hang; max_retries=1: one retry, then the fallback model.
        return ChatOpenAI(
            model=model, base_url=OPENROUTER_URL, api_key=settings.api_key,
            temperature=0, timeout=90, max_retries=1,
        )

    def structured(self, schema: type[BaseModel], messages: list) -> BaseModel:
        last_error = None
        for chat in self.models:
            try:
                self.calls += 1
                # function_calling = the model answers by "calling a tool" whose
                # arguments are our schema; LangChain turns that into a Pydantic object.
                result = chat.with_structured_output(schema, method="function_calling").invoke(messages)
                if result is None:
                    raise ValueError("model returned no structured answer")
                return result
            except Exception as exc:  # network, rate limit, bad JSON: try the next model
                log.warning("model %s failed: %s", chat.model_name, type(exc).__name__)
                last_error = exc
        raise RuntimeError(f"all models failed: {last_error}")


def build_llm(settings: Settings):
    if settings.demo_mode:
        from app.demo_llm import DemoLLM
        return DemoLLM()
    return OpenRouterLLM(settings)
