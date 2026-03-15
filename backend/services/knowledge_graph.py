"""
services/knowledge_graph.py
-----------------------------
Neo4j Knowledge Graph service.

Graph Schema
────────────
(:Concept {id, name, description, difficulty})
  -[:PREREQUISITE_OF]->  (:Concept)   # directed prerequisite edge
  -[:BELONGS_TO]->       (:Topic)

Queries are parameterised (no string interpolation) — injection-safe.
Connection pool is managed by the official neo4j driver.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional
from dataclasses import dataclass

from neo4j import AsyncGraphDatabase, AsyncDriver
from neo4j.exceptions import ServiceUnavailable

from core.config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)
_cfg = get_settings()


@dataclass
class ConceptNode:
    concept_id: str
    name: str
    description: str
    difficulty: float
    prerequisites: List[str]


class KnowledgeGraphService:
    """
    Async wrapper around the Neo4j driver.
    All queries are parameterised and executed inside async sessions.
    """

    def __init__(self) -> None:
        self._driver: Optional[AsyncDriver] = None

    async def connect(self) -> None:
        self._driver = AsyncGraphDatabase.driver(
            _cfg.NEO4J_URI,
            auth=(_cfg.NEO4J_USER, _cfg.NEO4J_PASSWORD),
        )
        try:
            await self._driver.verify_connectivity()
            logger.info("neo4j_connected", uri=_cfg.NEO4J_URI)
        except ServiceUnavailable as exc:
            logger.warning("neo4j_unavailable", error=str(exc))

    async def close(self) -> None:
        if self._driver:
            await self._driver.close()

    # ── Schema Initialisation ────────────────────────────────────

    async def create_schema(self) -> None:
        """Create uniqueness constraints & indexes on first run."""
        async with self._driver.session() as s:
            await s.run(
                "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Concept) REQUIRE c.id IS UNIQUE"
            )
            await s.run(
                "CREATE INDEX IF NOT EXISTS FOR (c:Concept) ON (c.name)"
            )
        logger.info("neo4j_schema_ready")

    # ── Seed Data ────────────────────────────────────────────────

    async def upsert_concept(
        self,
        concept_id: str,
        name: str,
        description: str,
        difficulty: float = 0.5,
    ) -> None:
        async with self._driver.session() as s:
            await s.run(
                """
                MERGE (c:Concept {id: $id})
                SET c.name        = $name,
                    c.description = $description,
                    c.difficulty  = $difficulty
                """,
                id=concept_id,
                name=name,
                description=description,
                difficulty=difficulty,
            )

    async def add_prerequisite(
        self,
        prerequisite_id: str,
        concept_id: str,
    ) -> None:
        """prerequisite_id -[PREREQUISITE_OF]-> concept_id"""
        async with self._driver.session() as s:
            await s.run(
                """
                MATCH (pre:Concept {id: $pre_id})
                MATCH (con:Concept {id: $con_id})
                MERGE (pre)-[:PREREQUISITE_OF]->(con)
                """,
                pre_id=prerequisite_id,
                con_id=concept_id,
            )

    # ── Query API ────────────────────────────────────────────────

    async def get_concept_with_prerequisites(
        self,
        concept_id: str,
    ) -> Optional[ConceptNode]:
        """
        Fetch a concept and all its direct prerequisites.
        O(degree(concept)) — bounded by graph structure.
        """
        async with self._driver.session() as s:
            result = await s.run(
                """
                MATCH (c:Concept {id: $id})
                OPTIONAL MATCH (pre:Concept)-[:PREREQUISITE_OF]->(c)
                RETURN c.id          AS id,
                       c.name        AS name,
                       c.description AS description,
                       c.difficulty  AS difficulty,
                       collect(pre.id) AS prerequisites
                """,
                id=concept_id,
            )
            record = await result.single()
            if not record:
                return None
            return ConceptNode(
                concept_id=record["id"],
                name=record["name"],
                description=record["description"],
                difficulty=record["difficulty"] or 0.5,
                prerequisites=record["prerequisites"] or [],
            )

    async def get_prerequisite_chain(
        self,
        concept_id: str,
        max_depth: int = 3,
    ) -> List[ConceptNode]:
        """
        Traverse the prerequisite DAG up to max_depth levels.
        Returns concepts in topological order (leaves first).

        Note: Neo4j does NOT allow parameters in relationship length
        specifiers (*min..max). max_depth is always an internal integer
        from trusted code (never user input), so we format it directly
        into the Cypher string as a literal — this is safe.
        """
        # Clamp to a sane range to prevent accidental full-graph traversal
        depth = max(1, min(int(max_depth), 10))

        async with self._driver.session() as s:
            result = await s.run(
                f"""
                MATCH path = (pre:Concept)-[:PREREQUISITE_OF*1..{depth}]->(c:Concept)
                WHERE c.id = $id
                WITH pre, length(path) AS dist
                ORDER BY dist DESC
                WITH DISTINCT pre
                OPTIONAL MATCH (p2:Concept)-[:PREREQUISITE_OF]->(pre)
                RETURN pre.id          AS id,
                       pre.name        AS name,
                       pre.description AS description,
                       pre.difficulty  AS difficulty,
                       collect(p2.id)  AS prerequisites
                """,
                id=concept_id,
            )
            nodes = []
            async for record in result:
                nodes.append(
                    ConceptNode(
                        concept_id=record["id"],
                        name=record["name"],
                        description=record["description"],
                        difficulty=record["difficulty"] or 0.5,
                        prerequisites=record["prerequisites"] or [],
                    )
                )
            return nodes

    async def search_concepts_by_name(
        self,
        query: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Full-text concept search using CONTAINS (upgrade to Lucene index in prod).
        Note: 'query' is a reserved kwarg of AsyncSession.run() — we use
        '$search_term' in Cypher and pass it as search_term=... to avoid collision.
        """
        async with self._driver.session() as s:
            result = await s.run(
                """
                MATCH (c:Concept)
                WHERE toLower(c.name) CONTAINS toLower($search_term)
                   OR toLower(c.description) CONTAINS toLower($search_term)
                RETURN c.id AS id, c.name AS name, c.description AS description
                LIMIT $limit
                """,
                search_term=query,
                limit=limit,
            )
            return [dict(r) async for r in result]

    async def get_weak_prerequisite_chain(
        self,
        student_gaps: List[str],
        concept_id: str,
    ) -> List[ConceptNode]:
        """
        Given a list of gap concept IDs and a target concept,
        find which prerequisites of the target are in the gap set.
        """
        chain = await self.get_prerequisite_chain(concept_id)
        return [n for n in chain if n.concept_id in student_gaps]
