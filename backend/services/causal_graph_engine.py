"""
services/causal_graph_engine.py
--------------------------------
Root-Cause Diagnosis via Weighted DAG Traversal.

Algorithm
─────────
Given a set of weak concepts (p_know < threshold), we walk UPSTREAM
through the prerequisite DAG to find the deepest unmastered nodes —
the true root causes, not just the surface symptoms.

Root Cause Score formula
─────────────────────────
For each candidate ancestor node a:
  RootCauseScore(a) = mastery_deficit(a) × (1 / (depth + 1)) × fan_out_weight(a)

Where:
  mastery_deficit(a) = 1 - p_know(a)
  depth              = hops from the weak concept to the ancestor
  fan_out_weight(a)  = number of downstream concepts affected by a

The ancestor with the highest RootCauseScore is the primary root cause.

Complexity: O(V + E) per weak concept — BFS upstream traversal.
"""
from __future__ import annotations

import numpy as np
from collections import deque, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from core.logger import get_logger

logger = get_logger(__name__)


@dataclass
class RootCauseNode:
    concept_id: str
    name: str
    mastery: float
    depth: int                    # hops from the diagnosed weak concept
    downstream_affected: int      # fan-out: how many concepts depend on this
    root_cause_score: float
    causal_chain: List[str]       # ordered path from root → weak concept


@dataclass
class DiagnosisResult:
    weak_concept_id: str
    weak_concept_name: str
    weak_concept_mastery: float
    root_causes: List[RootCauseNode]          # ranked, highest score first
    causal_chain_display: List[str]           # top-1 chain, nice for UI


class CausalGraphEngine:
    """
    Traverses the prerequisite DAG upstream from weak concept nodes
    to identify root causes of learning failure.
    """

    def __init__(self) -> None:
        pass

    # ── Public API ───────────────────────────────────────────────

    def diagnose(
        self,
        weak_concept_id: str,
        weak_concept_name: str,
        mastery_map: Dict[str, float],        # concept_id → p_know
        dag_edges: Dict[str, List[str]],      # concept_id → [prerequisite_ids]
        concept_names: Dict[str, str],        # concept_id → display name
        threshold: float = 0.6,
    ) -> DiagnosisResult:
        """
        Find root causes for a single weak concept.

        Returns DiagnosisResult with ranked RootCauseNode list.
        """
        # Build reverse adjacency (prerequisite → list of concepts that need it)
        reverse_dag: Dict[str, List[str]] = defaultdict(list)
        for concept, prereqs in dag_edges.items():
            for prereq in prereqs:
                reverse_dag[prereq].append(concept)

        # BFS upstream from weak_concept_id
        candidates: List[RootCauseNode] = []
        visited = set()
        queue: deque[Tuple[str, int, List[str]]] = deque(
            [(weak_concept_id, 0, [weak_concept_id])]
        )

        while queue:
            current_id, depth, path = queue.popleft()
            if current_id in visited:
                continue
            visited.add(current_id)

            p_know = mastery_map.get(current_id, 0.5)
            deficit = 1.0 - p_know

            # Compute fan-out: how many downstream concepts depend on this node
            fan_out = self._count_downstream(current_id, dag_edges)

            # Root cause score (higher = more causally responsible)
            score = deficit * (1.0 / (depth + 1)) * (1.0 + np.log1p(fan_out))

            if depth > 0 and deficit > (1.0 - threshold):
                # This ancestor is itself weak → genuine root cause candidate
                candidates.append(RootCauseNode(
                    concept_id=current_id,
                    name=concept_names.get(current_id, current_id),
                    mastery=round(p_know, 4),
                    depth=depth,
                    downstream_affected=fan_out,
                    root_cause_score=round(float(score), 4),
                    causal_chain=list(path),
                ))

            # Walk further upstream through prerequisites of current node
            for prereq_id in dag_edges.get(current_id, []):
                if prereq_id not in visited:
                    queue.append((prereq_id, depth + 1, path + [prereq_id]))

        # Rank by root cause score descending
        candidates.sort(key=lambda x: x.root_cause_score, reverse=True)

        # Build display chain for top root cause
        chain_display: List[str] = []
        if candidates:
            top = candidates[0]
            chain_display = [
                concept_names.get(c, c) for c in reversed(top.causal_chain)
            ]

        logger.info(
            "root_cause_diagnosed",
            weak=weak_concept_id,
            n_candidates=len(candidates),
            top_cause=candidates[0].concept_id if candidates else None,
        )

        return DiagnosisResult(
            weak_concept_id=weak_concept_id,
            weak_concept_name=weak_concept_name,
            weak_concept_mastery=round(mastery_map.get(weak_concept_id, 0.5), 4),
            root_causes=candidates[:5],        # top-5 root causes
            causal_chain_display=chain_display,
        )

    def diagnose_all_gaps(
        self,
        mastery_map: Dict[str, float],
        dag_edges: Dict[str, List[str]],
        concept_names: Dict[str, str],
        threshold: float = 0.6,
    ) -> List[DiagnosisResult]:
        """
        Run diagnosis for every concept below mastery threshold.
        Returns results sorted by severity (weakest concept first).
        """
        weak_concepts = [
            (cid, p) for cid, p in mastery_map.items() if p < threshold
        ]
        weak_concepts.sort(key=lambda x: x[1])      # weakest first

        results = []
        for cid, _ in weak_concepts:
            result = self.diagnose(
                weak_concept_id=cid,
                weak_concept_name=concept_names.get(cid, cid),
                mastery_map=mastery_map,
                dag_edges=dag_edges,
                concept_names=concept_names,
                threshold=threshold,
            )
            results.append(result)
        return results

    # ── Knowledge Impact Propagation ─────────────────────────────

    def compute_impact_scores(
        self,
        concept_id: str,
        mastery_map: Dict[str, float],
        dag_edges: Dict[str, List[str]],
        edge_weights: Optional[Dict[Tuple[str, str], float]] = None,
    ) -> Dict[str, float]:
        """
        ImpactScore(j) = Σ edge_weight(concept_id → j) * importance(j) * deficit(j)

        Tells us: "If this concept improves, which downstream concepts gain most?"
        Returns dict of concept_id → impact_score, sorted descending.
        """
        # Build forward adjacency (concept → concepts it unlocks)
        forward: Dict[str, List[str]] = defaultdict(list)
        for cid, prereqs in dag_edges.items():
            for p in prereqs:
                forward[p].append(cid)  # p unlocks cid

        scores: Dict[str, float] = {}
        visited = set()
        queue: deque[Tuple[str, float]] = deque([(concept_id, 1.0)])  # (node, cumulative_weight)

        while queue:
            current, cum_w = queue.popleft()
            if current in visited:
                continue
            visited.add(current)

            for downstream in forward.get(current, []):
                ew  = (edge_weights or {}).get((current, downstream), 1.0)
                # importance = 1 + number of things that depend on downstream concept
                importance = 1.0 + len(forward.get(downstream, []))
                deficit    = 1.0 - mastery_map.get(downstream, 0.5)
                impact     = cum_w * ew * importance * deficit
                scores[downstream] = scores.get(downstream, 0.0) + impact
                queue.append((downstream, cum_w * ew * 0.7))  # decay at each hop

        return dict(sorted(scores.items(), key=lambda x: x[1], reverse=True))

    # ── Private ──────────────────────────────────────────────────

    def _count_downstream(
        self,
        concept_id: str,
        dag_edges: Dict[str, List[str]],
    ) -> int:
        """Count number of concepts downstream of concept_id. O(V+E)."""
        forward: Dict[str, List[str]] = defaultdict(list)
        for cid, prereqs in dag_edges.items():
            for p in prereqs:
                forward[p].append(cid)

        visited = set()
        queue   = deque([concept_id])
        count   = 0
        while queue:
            node = queue.popleft()
            if node in visited:
                continue
            visited.add(node)
            for child in forward.get(node, []):
                count += 1
                queue.append(child)
        return count
