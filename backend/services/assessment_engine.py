"""
services/assessment_engine.py
-------------------------------
Adaptive Reassessment Quiz Generator.

Uses IRT item parameters to select items at the information-maximising
difficulty for a student (maximum Fisher information at θ).

3PL Fisher Information:
  I(θ, item) = (a² / (1-c)) * P(θ) * (P(θ) - c)² / P(θ)²

where P(θ) = c + (1-c) / (1 + exp(-a(θ - b)))

Items are selected greedily: highest I(θ) among unasked items.

Each question is templated and filled by the LLM (or heuristic fallback)
at generation time. Assessment results feed directly into:
  - BKT engine (per-concept interaction update)
  - IRT engine (theta re-estimation)
  - PostInterventionUpdate (effectiveness scoring)
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from services.irt_engine import IrtEngine, ItemParameters
from core.logger import get_logger

logger = get_logger(__name__)

ITEMS_PER_QUIZ  = 5
MAX_HINT_SHOWN  = 2


@dataclass
class QuizItem:
    item_id: str
    concept_id: str
    question: str
    options: List[str]               # [A, B, C, D]  — MCQ
    correct_index: int               # 0-based index of correct option
    explanation: str
    difficulty_b: float              # IRT b parameter
    discrimination_a: float          # IRT a parameter
    irt_information: float           # Fisher info at current theta
    hint: Optional[str] = None


@dataclass
class Quiz:
    quiz_id: str
    student_id: str
    concept_id: str
    theta_at_generation: float
    items: List[QuizItem]


@dataclass
class QuizAttempt:
    quiz_id: str
    student_id: str
    concept_id: str
    responses: Dict[str, int]         # item_id → chosen option index (0-based)
    hints_used: Dict[str, int]        # item_id → number of hints revealed
    time_taken_seconds: Optional[float] = None


@dataclass
class QuizResult:
    quiz_id: str
    student_id: str
    concept_id: str
    n_correct: int
    n_total: int
    score: float                      # n_correct / n_total
    per_item: List[Dict[str, Any]]    # per-item correctness + explanation
    hint_dependency_ratio: float      # hints_used / n_items


class AssessmentEngine:
    """
    Generates IRT-adaptive quizzes and scores student attempts.
    """

    def __init__(self, irt_engine: IrtEngine) -> None:
        self._irt = irt_engine
        # Item bank: concept_id → [QuizItem templates]
        # In production, load from DB. Here we use generated stubs
        # that the LLM will fill at runtime.
        self._item_bank: Dict[str, List[QuizItem]] = {}

    # ── Item Bank ────────────────────────────────────────────────

    def seed_item_bank(self, items: List[QuizItem]) -> None:
        """Load items into the in-memory bank."""
        for item in items:
            self._item_bank.setdefault(item.concept_id, []).append(item)
        logger.info("item_bank_seeded", total_items=sum(len(v) for v in self._item_bank.values()))

    def add_item(self, item: QuizItem) -> None:
        self._item_bank.setdefault(item.concept_id, []).append(item)

    # ── Quiz Generation ──────────────────────────────────────────

    def generate_quiz(
        self,
        student_id: str,
        concept_id: str,
        n_items: int = ITEMS_PER_QUIZ,
    ) -> Quiz:
        """
        Generate an adaptive quiz for a student on a concept.

        If the item bank has enough items, select via max Fisher information.
        If bank is empty / short, generate stub items (LLM fills content later).
        """
        theta = self._irt.get_student_theta(student_id)
        bank  = self._item_bank.get(concept_id, [])

        if len(bank) >= n_items:
            selected = self._select_by_information(bank, theta, n_items)
        else:
            # Generate stub items at target difficulty levels
            selected = self._generate_stub_items(concept_id, theta, n_items)

        quiz = Quiz(
            quiz_id=str(uuid.uuid4()),
            student_id=student_id,
            concept_id=concept_id,
            theta_at_generation=round(theta, 4),
            items=selected,
        )
        logger.info("quiz_generated", student=student_id, concept=concept_id,
                    n_items=len(selected), theta=theta)
        return quiz

    # ── Quiz Scoring ─────────────────────────────────────────────

    def score_attempt(self, quiz: Quiz, attempt: QuizAttempt) -> QuizResult:
        """
        Score a quiz attempt.
        Returns QuizResult with per-item breakdown.
        """
        n_correct   = 0
        per_item    = []
        total_hints = sum(attempt.hints_used.values())

        for item in quiz.items:
            chosen = attempt.responses.get(item.item_id, -1)
            correct = chosen == item.correct_index
            if correct:
                n_correct += 1
            per_item.append({
                "item_id":       item.item_id,
                "question":      item.question,
                "chosen":        chosen,
                "correct_index": item.correct_index,
                "is_correct":    correct,
                "explanation":   item.explanation,
                "difficulty_b":  item.difficulty_b,
            })

        n_total = len(quiz.items)
        score   = n_correct / max(n_total, 1)
        hint_dr = total_hints / max(n_total * MAX_HINT_SHOWN, 1)

        result = QuizResult(
            quiz_id=quiz.quiz_id,
            student_id=attempt.student_id,
            concept_id=quiz.concept_id,
            n_correct=n_correct,
            n_total=n_total,
            score=round(score, 4),
            per_item=per_item,
            hint_dependency_ratio=round(hint_dr, 4),
        )
        logger.info("quiz_scored", student=attempt.student_id,
                    concept=quiz.concept_id, score=score, n_correct=n_correct)
        return result

    # ── IRT item selection ────────────────────────────────────────

    def _select_by_information(
        self, bank: List[QuizItem], theta: float, n: int
    ) -> List[QuizItem]:
        """Greedy max-information item selection without replacement."""
        remaining = list(bank)
        selected  = []
        for _ in range(min(n, len(remaining))):
            best_idx  = max(range(len(remaining)),
                            key=lambda i: self._fisher_info(remaining[i], theta))
            item = remaining.pop(best_idx)
            item.irt_information = round(self._fisher_info(item, theta), 5)
            selected.append(item)
        return selected

    @staticmethod
    def _fisher_info(item: QuizItem, theta: float) -> float:
        """3PL Fisher Information at theta."""
        a, b, c = item.discrimination_a, item.difficulty_b, 0.25
        p = c + (1 - c) / (1 + math.exp(-a * (theta - b)))
        p = min(max(p, 1e-9), 1 - 1e-9)
        info = (a**2 / (1 - c)) * ((p - c)**2) / (p * (1 - p) + 1e-9)
        return float(info)

    @staticmethod
    def _generate_stub_items(
        concept_id: str, theta: float, n: int
    ) -> List[QuizItem]:
        """
        Generate stub quiz items distributed around student ability.
        The LLM content_spec_generator will overwrite question/options/explanation.
        Difficulties are spread ±1.5 around theta.
        """
        difficulties = np.linspace(theta - 1.5, theta + 1.5, n)
        items = []
        for i, b in enumerate(difficulties):
            items.append(QuizItem(
                item_id=f"stub_{concept_id}_{i}",
                concept_id=concept_id,
                question=f"[STUB] Question {i+1} about {concept_id} (difficulty={b:.2f})",
                options=["Option A", "Option B", "Option C", "Option D"],
                correct_index=0,
                explanation=f"[STUB] Explanation for question {i+1}",
                difficulty_b=round(float(b), 3),
                discrimination_a=1.0,
                irt_information=0.0,
            ))
        return items
