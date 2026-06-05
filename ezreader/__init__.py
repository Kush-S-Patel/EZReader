"""EZReader: an agentic pipeline that recreates the Mahabharata as a faithful,
modern, audience-aware retelling backed by a knowledge graph.

Pipeline (see ``ezreader.pipeline.graph``)::

    Normalized JSON
        -> Chunking Agent
        -> Entity Extraction Agent
        -> Entity Resolution Agent
        -> Knowledge Graph Agent (relationships)
        -> Concept Agent
        -> Context Builder Agent
        -> Translation Agent (literal)
        -> Narrative Rewrite Agent (audience + style aware)
        -> Context Validation Agent
        -> Compiler -> modern book
"""

__version__ = "0.1.0"
