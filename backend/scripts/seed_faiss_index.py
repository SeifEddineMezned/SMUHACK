"""
scripts/seed_faiss_index.py
----------------------------
One-shot script to index course material passages into FAISS.
Replace the PASSAGES list with real textbook/lecture content.

Run once after the index directory is created:
  python scripts/seed_faiss_index.py
"""
from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services.rag_pipeline import FAISSIndexManager

# ── Sample Knowledge Base Passages ───────────────────────────
# In production: load from PDFs, markdown, or a database.
PASSAGES = [
    {
        "text": (
            "Bayesian Knowledge Tracing (BKT) models the probability that a student "
            "has mastered a skill based on their interaction history. The model uses "
            "four parameters: P(L0) the prior probability of mastery, P(T) the "
            "probability of transitioning from unmastered to mastered after a practice "
            "opportunity, P(G) the probability of guessing correctly, and P(S) the "
            "probability of slipping (answering incorrectly despite mastery)."
        ),
        "source": "BKT Textbook Ch.3",
        "id": "bkt_001",
    },
    {
        "text": (
            "Item Response Theory (IRT) models the relationship between a student's "
            "latent ability (θ) and their performance on test items. The 3-parameter "
            "logistic model (3PL) expresses the probability of a correct response as: "
            "P = c + (1-c) / (1 + exp(-a(θ-b))), where a is discrimination, "
            "b is difficulty, and c is the pseudo-guessing parameter."
        ),
        "source": "IRT Textbook Ch.1",
        "id": "irt_001",
    },
    {
        "text": (
            "Recursion is a programming technique where a function calls itself to "
            "solve smaller subproblems. Every recursive function must have a base case "
            "that terminates the recursion and a recursive case that reduces the problem "
            "toward the base case. Common examples include factorial (n! = n * (n-1)!) "
            "and Fibonacci sequence calculation."
        ),
        "source": "DSA Lecture Notes - Week 4",
        "id": "recursion_001",
    },
    {
        "text": (
            "A binary search tree (BST) is a tree data structure where each node has "
            "at most two children, and for any node: all values in the left subtree are "
            "less than the node's value, and all values in the right subtree are greater. "
            "Search, insertion, and deletion are O(log n) on average (O(n) worst case "
            "for unbalanced trees)."
        ),
        "source": "DSA Textbook Ch.7",
        "id": "bst_001",
    },
    {
        "text": (
            "Dynamic programming (DP) solves complex problems by breaking them into "
            "overlapping subproblems and storing results (memoisation or tabulation). "
            "Key conditions for DP: optimal substructure (optimal solution contains "
            "optimal subproblem solutions) and overlapping subproblems. Classic examples: "
            "Fibonacci, 0/1 Knapsack, Longest Common Subsequence."
        ),
        "source": "Algorithms Textbook Ch.15",
        "id": "dp_001",
    },
    {
        "text": (
            "Graph traversal algorithms explore all nodes in a graph. Breadth-First "
            "Search (BFS) uses a queue and explores level by level — O(V+E). "
            "Depth-First Search (DFS) uses a stack (or recursion) and explores as "
            "deep as possible — O(V+E). BFS finds shortest paths in unweighted graphs; "
            "DFS is used for topological sorting and cycle detection."
        ),
        "source": "DSA Textbook Ch.22",
        "id": "graph_traversal_001",
    },
    {
        "text": (
            "Hash tables store key-value pairs using a hash function to compute an "
            "index into an array. Average case: O(1) for insert, lookup, delete. "
            "Collisions (two keys hashing to same index) are resolved through chaining "
            "(linked lists at each bucket) or open addressing (probing). Load factor "
            "= n/m (items divided by buckets); rehash when load factor exceeds 0.75."
        ),
        "source": "DSA Textbook Ch.11",
        "id": "hash_001",
    },
    {
        "text": (
            "Neural networks are composed of layers of artificial neurons. Each neuron "
            "computes a weighted sum of inputs, applies an activation function, and "
            "passes the result forward. Training uses backpropagation to compute "
            "gradients and gradient descent to minimise the loss function. "
            "Common activation functions: ReLU (max(0,x)), Sigmoid, Tanh."
        ),
        "source": "ML Textbook Ch.6",
        "id": "nn_001",
    },
]


def main() -> None:
    manager = FAISSIndexManager()
    manager.load_model()
    manager.load_or_create_index()

    texts     = [p["text"] for p in PASSAGES]
    sources   = [p["source"] for p in PASSAGES]
    chunk_ids = [p["id"] for p in PASSAGES]

    print(f"Indexing {len(texts)} passages...")
    manager.add_texts(texts, sources, chunk_ids)
    print(f"✅ FAISS index now contains {manager._index.ntotal} vectors.")
    print(f"   Index saved to: {manager._index}")


if __name__ == "__main__":
    main()
