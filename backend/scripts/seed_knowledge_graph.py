"""
scripts/seed_knowledge_graph.py
--------------------------------
One-shot script to seed the Neo4j Knowledge Graph with
a sample Computer Science / Data Structures curriculum.

Run once after Neo4j is up:
  python scripts/seed_knowledge_graph.py
"""
from __future__ import annotations

import asyncio
import sys
import os

# Allow imports from parent package
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services.knowledge_graph import KnowledgeGraphService
from core.config import get_settings

_cfg = get_settings()

# ── Curriculum Graph ─────────────────────────────────────────
# Format: (concept_id, name, description, difficulty)
CONCEPTS = [
    ("variables",          "Variables & Data Types",    "Fundamental data types: int, float, string, bool.", 0.1),
    ("control_flow",       "Control Flow",              "If/else, loops, and branching logic.", 0.2),
    ("functions",          "Functions & Scope",         "Defining and calling functions, variable scope.", 0.25),
    ("recursion",          "Recursion",                 "Functions calling themselves; base and recursive cases.", 0.5),
    ("arrays",             "Arrays & Lists",            "Contiguous memory collections; indexing and slicing.", 0.2),
    ("linked_lists",       "Linked Lists",              "Pointer-based linear structures; singly and doubly linked.", 0.45),
    ("stacks",             "Stacks",                    "LIFO data structure; push, pop operations.", 0.4),
    ("queues",             "Queues",                    "FIFO data structure; enqueue, dequeue operations.", 0.4),
    ("trees",              "Trees & Binary Trees",       "Hierarchical structures; BST, traversals.", 0.55),
    ("graphs",             "Graphs",                    "Nodes and edges; directed vs undirected.", 0.6),
    ("sorting",            "Sorting Algorithms",         "Bubble, merge, quick sort; time complexity.", 0.5),
    ("searching",          "Searching Algorithms",       "Linear and binary search.", 0.35),
    ("big_o",              "Big-O Notation",            "Asymptotic complexity analysis.", 0.45),
    ("hash_tables",        "Hash Tables",               "Key-value storage using hash functions.", 0.55),
    ("dynamic_programming","Dynamic Programming",        "Memoisation and tabulation for optimal substructure.", 0.7),
    ("probability",        "Probability Fundamentals",   "Events, independence, Bayes theorem.", 0.45),
    ("statistics",         "Descriptive Statistics",     "Mean, variance, standard deviation.", 0.4),
    ("linear_algebra",     "Linear Algebra Basics",      "Vectors, matrices, dot products.", 0.5),
    ("ml_fundamentals",    "ML Fundamentals",            "Supervised vs unsupervised; bias-variance tradeoff.", 0.6),
    ("neural_networks",    "Neural Networks",            "Perceptrons, backpropagation, activation functions.", 0.75),
]

# Format: (prerequisite_id, concept_id)
EDGES = [
    ("variables",       "control_flow"),
    ("variables",       "arrays"),
    ("control_flow",    "functions"),
    ("functions",       "recursion"),
    ("arrays",          "linked_lists"),
    ("arrays",          "sorting"),
    ("arrays",          "searching"),
    ("linked_lists",    "stacks"),
    ("linked_lists",    "queues"),
    ("stacks",          "trees"),
    ("queues",          "trees"),
    ("trees",           "graphs"),
    ("big_o",           "sorting"),
    ("big_o",           "searching"),
    ("sorting",         "dynamic_programming"),
    ("graphs",          "dynamic_programming"),
    ("arrays",          "hash_tables"),
    ("big_o",           "hash_tables"),
    ("probability",     "statistics"),
    ("statistics",      "ml_fundamentals"),
    ("linear_algebra",  "ml_fundamentals"),
    ("ml_fundamentals", "neural_networks"),
]


async def seed() -> None:
    kg = KnowledgeGraphService()
    await kg.connect()
    await kg.create_schema()

    print(f"Seeding {len(CONCEPTS)} concepts...")
    for cid, name, desc, diff in CONCEPTS:
        await kg.upsert_concept(cid, name, desc, diff)
        print(f"  ✓ {name}")

    print(f"\nAdding {len(EDGES)} prerequisite edges...")
    for pre, con in EDGES:
        await kg.add_prerequisite(pre, con)
        print(f"  ✓ {pre} → {con}")

    await kg.close()
    print("\n✅ Knowledge Graph seeded successfully!")


if __name__ == "__main__":
    asyncio.run(seed())
