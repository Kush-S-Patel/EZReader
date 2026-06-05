"""Shared base for all agents."""

from __future__ import annotations

from ezreader.config import Settings
from ezreader.llm import LLMClient
from ezreader.storage import GraphStore, KnowledgeStore


class BaseAgent:
    name = "base"

    def __init__(self, settings: Settings, llm: LLMClient,
                 store: KnowledgeStore, graph: GraphStore):
        self.settings = settings
        self.llm = llm
        self.store = store
        self.graph = graph

    @property
    def mock(self) -> bool:
        return self.llm.is_mock
