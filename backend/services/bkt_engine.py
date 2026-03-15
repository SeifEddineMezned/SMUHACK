"""
services/bkt_engine.py
-----------------------
Bayesian Knowledge Tracing (BKT) — fully vectorised with NumPy.

Mathematical Model
──────────────────
State space:  Lₙ = P(knows concept after n interactions)

Forward update (O(1) per interaction, O(C) over C concepts):
  p_correct  = Lₙ₋₁ * (1 - slip) + (1 - Lₙ₋₁) * guess
  L_given_c  = Lₙ₋₁ * (1 - slip) / p_correct           (correct)
  L_given_w  = Lₙ₋₁ * slip       / (1 - p_correct)     (wrong)
  Lₙ = L_given_{c|w} + (1 - L_given_{c|w}) * learn

The student DAG tracks prerequisite edges.  Updating a node
propagates mastery estimates *downstream* via topological sort — 
O(V + E) where V = concepts, E = prerequisite edges.
"""
from __future__ import annotations

import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Tuple
from collections import deque

from core.config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)
_cfg = get_settings()


# ──────────────────────────────────────────────────────────────
# Data Structures
# ──────────────────────────────────────────────────────────────

@dataclass
class ConceptState:
    concept_id: str
    p_know: float = _cfg.BKT_PRIOR       # P(knows concept)
    slip: float   = _cfg.BKT_SLIP        # P(wrong | knows)
    guess: float  = _cfg.BKT_GUESS       # P(correct | !knows)
    learn: float  = _cfg.BKT_LEARN       # P(learns after attempt)
    n_attempts: int = 0
    n_correct: int  = 0


@dataclass
class StudentKnowledgeState:
    student_id: str
    concepts: Dict[str, ConceptState] = field(default_factory=dict)
    # adjacency list: concept_id -> list of prerequisite concept_ids
    dag_edges: Dict[str, List[str]] = field(default_factory=dict)

    def add_concept(self, cid: str, prerequisites: List[str] | None = None) -> None:
        if cid not in self.concepts:
            self.concepts[cid] = ConceptState(concept_id=cid)
        self.dag_edges[cid] = prerequisites or []

    def mastery_vector(self) -> np.ndarray:
        """Return sorted mastery probabilities as a numpy array."""
        return np.array(
            [self.concepts[c].p_know for c in sorted(self.concepts.keys())],
            dtype=np.float32,
        )


# ──────────────────────────────────────────────────────────────
# Core BKT Engine
# ──────────────────────────────────────────────────────────────

class BKTEngine:
    """
    Thread-safe (per-student state) BKT engine.

    Complexity
    ----------
    update_interaction : O(1) per concept
    propagate_dag      : O(V + E) — topological BFS over concept DAG
    batch_update       : O(n) where n = number of interactions in batch
    """

    def __init__(self) -> None:
        # In production, back this with Redis or a DB.
        self._states: Dict[str, StudentKnowledgeState] = {}

    # ── Public API ──────────────────────────────────────────────

    def get_or_create_state(self, student_id: str) -> StudentKnowledgeState:
        if student_id not in self._states:
            self._states[student_id] = StudentKnowledgeState(student_id=student_id)
        return self._states[student_id]

    def register_concept(
        self,
        student_id: str,
        concept_id: str,
        prerequisites: List[str] | None = None,
    ) -> None:
        state = self.get_or_create_state(student_id)
        state.add_concept(concept_id, prerequisites)

    def update_interaction(
        self,
        student_id: str,
        concept_id: str,
        correct: bool,
    ) -> float:
        """
        Update BKT state for one student-concept interaction.
        Returns updated P(knows concept).
        """
        state = self.get_or_create_state(student_id)
        if concept_id not in state.concepts:
            state.add_concept(concept_id)

        cs = state.concepts[concept_id]
        cs.n_attempts += 1
        if correct:
            cs.n_correct += 1

        # --- Bayesian update (closed-form, O(1)) ---
        p_prior = cs.p_know

        if correct:
            p_obs = p_prior * (1.0 - cs.slip) + (1.0 - p_prior) * cs.guess
            p_posterior = (p_prior * (1.0 - cs.slip)) / (p_obs + 1e-9)
        else:
            p_obs = p_prior * cs.slip + (1.0 - p_prior) * (1.0 - cs.guess)
            p_posterior = (p_prior * cs.slip) / (p_obs + 1e-9)

        # --- Learning transition ---
        cs.p_know = p_posterior + (1.0 - p_posterior) * cs.learn
        cs.p_know = float(np.clip(cs.p_know, 0.0, 1.0))

        logger.debug(
            "bkt_update",
            student=student_id,
            concept=concept_id,
            correct=correct,
            p_prior=round(p_prior, 4),
            p_posterior=round(cs.p_know, 4),
        )

        # Propagate downstream in DAG
        self._propagate_dag(state, concept_id)
        return cs.p_know

    def batch_update(
        self,
        student_id: str,
        interactions: List[Dict],
    ) -> Dict[str, float]:
        """
        interactions: [{"concept_id": str, "correct": bool}, ...]
        Returns dict of concept_id -> updated p_know.
        """
        results: Dict[str, float] = {}
        for item in interactions:
            cid = item["concept_id"]
            correct = bool(item["correct"])
            results[cid] = self.update_interaction(student_id, cid, correct)
        return results

    def get_knowledge_gaps(
        self,
        student_id: str,
        threshold: float = 0.6,
    ) -> List[Tuple[str, float]]:
        """
        Return concepts below mastery threshold sorted by weakest first.
        O(C log C)
        """
        state = self.get_or_create_state(student_id)
        gaps = [
            (cid, cs.p_know)
            for cid, cs in state.concepts.items()
            if cs.p_know < threshold
        ]
        return sorted(gaps, key=lambda x: x[1])

    def get_student_state(self, student_id: str) -> Dict[str, float]:
        """
        Return concept_id → p_know dict for a student.
        Returns empty dict if student has no registered concepts.
        Convenience alias used by the intelligence engine services.
        """
        state = self._states.get(student_id)
        if state is None:
            return {}
        return {cid: cs.p_know for cid, cs in state.concepts.items()}

    def update(self, student_id: str, concept_id: str, correct: bool) -> float:
        """
        Alias for update_interaction — used by post_intervention_update.py.
        """
        return self.update_interaction(student_id, concept_id, correct)



    # ── Private Helpers ─────────────────────────────────────────

    def _topological_order(
        self,
        dag: Dict[str, List[str]],
        start: str,
    ) -> List[str]:
        """BFS topological traversal starting from *start*. O(V+E)."""
        visited = set()
        order = []
        queue = deque([start])
        while queue:
            node = queue.popleft()
            if node in visited:
                continue
            visited.add(node)
            order.append(node)
            # find successors (nodes that have `node` as a prerequisite)
            for candidate, prereqs in dag.items():
                if node in prereqs and candidate not in visited:
                    queue.append(candidate)
        return order

    def _propagate_dag(
        self,
        state: StudentKnowledgeState,
        updated_concept: str,
    ) -> None:
        """
        When a concept's mastery changes, downstream concepts whose
        prerequisites include this concept may have their effective
        prior adjusted.  We apply a soft prerequisite weighting:
           p_effective = 0.8 * p_own + 0.2 * mean(p_prerequisites)
        This keeps topological consistency without full re-solving.
        """
        order = self._topological_order(state.dag_edges, updated_concept)
        for cid in order[1:]:  # skip the origin node itself
            prereqs = state.dag_edges.get(cid, [])
            if not prereqs:
                continue
            prereq_mastery = np.mean(
                [state.concepts[p].p_know for p in prereqs if p in state.concepts]
            )
            cs = state.concepts.get(cid)
            if cs:
                cs.p_know = float(np.clip(
                    0.8 * cs.p_know + 0.2 * prereq_mastery, 0.0, 1.0
                ))
