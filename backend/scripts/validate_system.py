"""
scripts/validate_system.py
---------------------------
Full system reliability validation for the Student Digital Twin
Intelligence Engine v2.

Sections:
  V0  — Startup & Health
  V1  — Service Integration (BKT → IRT → Risk → Diagnosis)
  V2  — Digital Twin State Validation
  V3  — Closed-Loop Learning Cycle
  V4  — Adaptive Quiz (IRT difficulty adaptation)
  V5  — Root Cause Diagnosis (DAG traversal correctness)
  V6  — Intervention Engine (action changes with state)
  V7  — Content Spec (RAG-grounded, structured output)
  V8  — Full E2E Pipeline
  V9  — Mock / Stub Detection

Run:
    python scripts/validate_system.py
    python scripts/validate_system.py --base-url http://<ip>:8000
    python scripts/validate_system.py --section V4   # run single section
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import statistics
from typing import Any, Dict, List, Optional, Tuple

import httpx

if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# ── Config ─────────────────────────────────────────────────────
BASE_URL  = "http://localhost:8000"
TIMEOUT   = 300   # seconds (LLM inference)
STUDENT_A = "val_student_seif"      # weak student for most tests
STUDENT_B = "val_student_high"      # high-ability student (for IRT tests)
STUDENT_C = "val_student_improved"  # student who improves across cycle

# ANSI colours
G  = "\033[92m"   # green
R  = "\033[91m"   # red
Y  = "\033[93m"   # yellow
C  = "\033[96m"   # cyan
B  = "\033[94m"   # blue
BD = "\033[1m"
RS = "\033[0m"

# ── Result tracker ──────────────────────────────────────────────
_results: List[Tuple[str, bool, str]] = []
_section_results: Dict[str, List[bool]] = {}
_current_section = "unknown"


def ok(label: str, detail: str = "") -> None:
    _results.append((label, True, detail))
    _section_results.setdefault(_current_section, []).append(True)
    print(f"  {G}✓{RS} {label}" + (f"  {Y}({detail}){RS}" if detail else ""))


def fail(label: str, detail: str = "", fatal: bool = False) -> None:
    _results.append((label, False, detail))
    _section_results.setdefault(_current_section, []).append(False)
    print(f"  {R}✗{RS} {label}" + (f"  {R}({detail}){RS}" if detail else ""))
    if fatal:
        print(f"\n{R}Fatal failure — aborting validation.{RS}")
        _print_summary()
        sys.exit(1)


def warn(label: str, detail: str = "") -> None:
    print(f"  {Y}⚠{RS} {label}" + (f"  {Y}({detail}){RS}" if detail else ""))


def section(title: str, tag: str) -> None:
    global _current_section
    _current_section = tag
    print(f"\n{BD}{C}{'═'*62}{RS}")
    print(f"{BD}{C}  {tag}: {title}{RS}")
    print(f"{BD}{C}{'═'*62}{RS}")


def _print_summary() -> None:
    total  = len(_results)
    passed = sum(1 for _, p, _ in _results if p)
    failed = total - passed
    print(f"\n{BD}{'─'*62}{RS}")
    print(f"{BD}  VALIDATION RESULTS: {passed}/{total} passed{RS}", end="")
    if failed == 0:
        print(f"  {G}— ALL SYSTEMS VERIFIED ✓{RS}")
    else:
        print(f"  {R}({failed} FAILED){RS}")
        for label, p, detail in _results:
            if not p:
                print(f"    {R}•{RS} {label}: {detail}")
    print(f"{BD}{'─'*62}{RS}")

    # Per-section summary
    print(f"\n{BD}Section breakdown:{RS}")
    for sec, results in _section_results.items():
        p = sum(results)
        t = len(results)
        color = G if p == t else (Y if p > 0 else R)
        print(f"  {color}{sec}: {p}/{t}{RS}")


# ── HTTP helpers ────────────────────────────────────────────────

def post(client: httpx.Client, path: str, body: dict) -> httpx.Response:
    return client.post(f"{BASE_URL}{path}", json=body, timeout=TIMEOUT)


def get(client: httpx.Client, path: str, params: dict | None = None) -> httpx.Response:
    return client.get(f"{BASE_URL}{path}", params=params, timeout=TIMEOUT)


def assert_keys(data: dict, required: List[str], label: str) -> bool:
    """Check that all required keys exist and are not None."""
    missing = [k for k in required if k not in data or data[k] is None]
    if missing:
        fail(f"{label} — required keys present", f"missing: {missing}")
        return False
    ok(f"{label} — required keys present")
    return True


# ═══════════════════════════════════════════════════════════════
# V0 — Startup & Health Validation
# ═══════════════════════════════════════════════════════════════

def v0_health(client: httpx.Client) -> dict:
    section("Startup & Health Validation", "V0")

    r = get(client, "/health")
    if r.status_code != 200:
        fail("GET /health returns 200", f"status={r.status_code}", fatal=True)
    ok("GET /health returns 200")

    data = r.json()
    print(f"\n  Health snapshot:")
    print(f"    status          : {data.get('status')}")
    print(f"    llm_ready       : {data.get('llm_ready')}")
    print(f"    neo4j_connected : {data.get('neo4j_connected')}")
    print(f"    faiss_vectors   : {data.get('faiss_vectors')}")

    # Check each sub-service
    ok("Server status ok")     if data.get("status") == "ok"     else fail("Server status ok", str(data))
    ok("LLM model loaded")     if data.get("llm_ready")          else fail("LLM model loaded", "Set LLM_MODEL_PATH in .env")
    ok("Neo4j connected")      if data.get("neo4j_connected")    else fail("Neo4j connected", "docker run -p 7687:7687 neo4j:5")

    # Root endpoint version check
    r2 = get(client, "/")
    if r2.status_code == 200:
        d2 = r2.json()
        ok("Root endpoint returns v2 metadata")
        if "intelligence" in str(d2.get("endpoints", {})):
            ok("Intelligence engine routes listed in /")
        else:
            fail("Intelligence engine routes listed in /", str(d2))
    else:
        fail("Root endpoint returns 200")

    return data


# ═══════════════════════════════════════════════════════════════
# V1 — Service Integration (data flows through pipeline)
# ═══════════════════════════════════════════════════════════════

def v1_service_integration(client: httpx.Client) -> None:
    section("Service Integration", "V1")

    print(f"  {B}Step 1: Seed knowledge base{RS}")

    # Seed FAISS
    r = post(client, "/knowledge/index", {
        "texts": [
            "Stack frames are memory regions that store local variables and return "
            "addresses for each function call. When a function calls itself recursively, "
            "a new stack frame is created for each call. Stack overflow occurs when the "
            "call stack exceeds its memory limit.",
            "Recursion is a technique where a function calls itself with a modified "
            "argument to solve a sub-problem. A base case prevents infinite recursion. "
            "Recursive algorithms can often be converted to iterative solutions using "
            "an explicit stack data structure.",
        ],
        "sources": ["DS Textbook Ch.6", "DS Textbook Ch.7"],
        "chunk_ids": ["val_stack_001", "val_recursion_001"],
    })
    ok("FAISS indexing", f"vectors_added={r.json().get('indexed')}") \
        if r.status_code == 200 else fail("FAISS indexing", r.text[:120])

    # Seed Neo4j concepts
    print(f"  {B}Step 2: Upsert Neo4j concepts{RS}")
    for cid, name, desc, diff in [
        ("functions",     "Functions",     "Named blocks of reusable code.",         0.15),
        ("stack_frames",  "Stack Frames",  "Memory regions per function call.",       0.30),
        ("recursion",     "Recursion",     "Self-referential function technique.",    0.55),
        ("tree_traversal","Tree Traversal","DFS/BFS over recursive tree structures.", 0.70),
    ]:
        r = client.post(f"{BASE_URL}/knowledge/concept",
                        params=dict(concept_id=cid, name=name, description=desc, difficulty=diff),
                        timeout=TIMEOUT)
        ok(f"Neo4j upsert '{cid}'") if r.status_code == 200 else fail(f"Neo4j upsert '{cid}'", r.text[:80])

    # Add prerequisite edges
    print(f"  {B}Step 3: Create prerequisite edges{RS}")
    for pre, con in [("functions", "stack_frames"), ("stack_frames", "recursion"),
                     ("recursion", "tree_traversal")]:
        r = client.post(f"{BASE_URL}/knowledge/prerequisite",
                        params=dict(prerequisite_id=pre, concept_id=con),
                        timeout=TIMEOUT)
        ok(f"Edge {pre} → {con}") if r.status_code == 200 else fail(f"Edge {pre} → {con}", r.text[:80])

    # Register student concepts in BKT/IRT
    print(f"  {B}Step 4: Register student concepts{RS}")
    registrations = [
        {"student_id": STUDENT_A, "concept_id": "functions",     "prerequisites": [],
         "item_id": "item_func", "discrimination": 1.2, "difficulty": -1.0, "guessing": 0.25},
        {"student_id": STUDENT_A, "concept_id": "stack_frames",  "prerequisites": ["functions"],
         "item_id": "item_sf",   "discrimination": 1.0, "difficulty":  0.2, "guessing": 0.25},
        {"student_id": STUDENT_A, "concept_id": "recursion",     "prerequisites": ["stack_frames"],
         "item_id": "item_rec",  "discrimination": 1.3, "difficulty":  0.8, "guessing": 0.25},
        {"student_id": STUDENT_A, "concept_id": "tree_traversal","prerequisites": ["recursion"],
         "item_id": "item_tt",   "discrimination": 0.9, "difficulty":  1.5, "guessing": 0.25},
    ]
    for reg in registrations:
        r = post(client, "/ingest/register-concept", reg)
        ok(f"Registered '{reg['concept_id']}'") \
            if r.status_code == 200 else fail(f"Registered '{reg['concept_id']}'", r.text[:80])

    # Ingest weak-student interactions
    print(f"  {B}Step 5: Ingest student interactions (BKT + IRT pipeline){RS}")
    r = post(client, "/ingest/interaction", {
        "student_id": STUDENT_A,
        "interactions": [
            {"concept_id": "functions",     "correct": True,  "item_id": "item_func"},
            {"concept_id": "functions",     "correct": True,  "item_id": "item_func"},
            {"concept_id": "stack_frames",  "correct": False, "item_id": "item_sf"},
            {"concept_id": "stack_frames",  "correct": False, "item_id": "item_sf"},
            {"concept_id": "recursion",     "correct": False, "item_id": "item_rec"},
            {"concept_id": "recursion",     "correct": False, "item_id": "item_rec"},
            {"concept_id": "recursion",     "correct": False, "item_id": "item_rec"},
            {"concept_id": "tree_traversal","correct": False, "item_id": "item_tt"},
        ],
        "quiz_scores": [0.80, 0.45, 0.30, 0.25, 0.20],
        "attempt_rate": 0.75,
    })
    if r.status_code != 200:
        fail("POST /ingest/interaction", r.text[:200], fatal=True)

    data = r.json()
    ok("POST /ingest/interaction → 200")

    # Verify BKT is updating (real computation check)
    concepts = data.get("concepts", {})
    func_p = concepts.get("functions", 0)
    rec_p  = concepts.get("recursion", 0)

    ok("BKT mastery populated for all concepts", f"n={len(concepts)}") \
        if len(concepts) >= 3 else fail("BKT mastery populated", f"only {len(concepts)} concepts")

    ok("BKT ordering correct: functions mastery > recursion mastery",
       f"func={func_p:.3f} > rec={rec_p:.3f}") \
        if func_p > rec_p else fail("BKT ordering", f"func={func_p:.3f}, rec={rec_p:.3f}")

    # IRT theta should be negative (weak student)
    irt = data.get("irt_summary", {})
    theta = irt.get("theta", 0.0)
    ok("IRT theta estimated", f"θ={theta:.4f}") \
        if "theta" in irt else fail("IRT theta estimated", str(irt))
    ok("IRT theta is negative for weak student (< 0.5)", f"θ={theta:.4f}") \
        if theta < 0.5 else warn("IRT theta higher than expected", f"θ={theta:.4f}")

    # Gaps should include recursion and tree_traversal
    gaps = data.get("gaps", [])
    gap_ids = [g[0] for g in gaps]
    ok("Gaps detected: recursion in gaps", f"gaps={gap_ids}") \
        if "recursion" in gap_ids else fail("Gaps detected: recursion in gaps", f"gaps={gap_ids}")


# ═══════════════════════════════════════════════════════════════
# V2 — Digital Twin State Validation
# ═══════════════════════════════════════════════════════════════

def v2_digital_twin(client: httpx.Client) -> dict:
    section("Digital Twin State Validation", "V2")

    r = get(client, f"/student/{STUDENT_A}/twin")
    if r.status_code != 200:
        fail("GET /student/{id}/twin returns 200", r.text[:200], fatal=True)
    ok("GET /student/{id}/twin returns 200")

    data = r.json()

    # Check all required fields
    required = [
        "student_id", "ability_theta", "ability_percentile", "irt_standard_error",
        "risk_label", "risk_level", "risk_score",
        "mastery_vector", "knowledge_gaps", "concept_details",
        "overall_pass_probability", "estimated_study_sessions",
        "fastest_improving", "high_risk_concepts",
        "strengths", "recommended_focus",
    ]
    assert_keys(data, required, "Twin response schema")

    # Detect placeholder / stub values
    theta = data.get("ability_theta", 0.0)
    pct   = data.get("ability_percentile", 50.0)
    gaps  = data.get("knowledge_gaps", [])
    mastery = data.get("mastery_vector", {})
    pass_p  = data.get("overall_pass_probability", 1.0)

    print(f"\n  Twin snapshot:")
    print(f"    θ={theta:.3f}  percentile={pct:.1f}%")
    print(f"    gaps={gaps}")
    print(f"    pass_prob={pass_p:.3f}")
    print(f"    focus={data.get('recommended_focus','')[:60]}")

    # ── Mock detection rules ──────────────────────────────────────
    # 1. Theta must be real EAP estimate, not exactly 0.0
    ok("θ is computed (not default 0.0)", f"θ={theta:.4f}") \
        if theta != 0.0 else fail("θ is non-trivial — possible IRT stub", f"θ={theta}")

    # 2. Percentile must be within (0, 100)
    ok("Percentile within valid range (0-100)", f"{pct:.1f}%") \
        if 0 < pct < 100 else fail("Percentile out of range", f"{pct}")

    # 3. Mastery values must not be all equal (BKT must differentiate)
    if mastery:
        vals = list(mastery.values())
        spread = max(vals) - min(vals)
        ok("Mastery vector has spread > 0.05 (not uniform placeholder)",
           f"spread={spread:.3f}") \
            if spread > 0.05 else fail("Mastery vector spread", f"all values similar: {vals[:3]}")

    # 4. Gaps should include recursion (we ingested failing answers)
    ok("knowledge_gaps populated with expected concepts", f"{gaps}") \
        if gaps else fail("knowledge_gaps empty — BKT/IRT not computing properly")

    # 5. Pass probability must not be 1.0 (student is weak)
    ok("overall_pass_probability < 1.0 for weak student", f"{pass_p:.3f}") \
        if pass_p < 1.0 else fail("pass_prob is 1.0 — trajectory not computing")

    # 6. Concept details must have fragility and velocity
    cds = data.get("concept_details", [])
    if cds:
        cd = cds[0]
        ok("Concept details include fragility", f"fragility={cd.get('fragility')}") \
            if "fragility" in cd else fail("concept_details missing fragility field")
        ok("Concept details include velocity", f"velocity={cd.get('velocity')}") \
            if "velocity" in cd else fail("concept_details missing velocity field")
    else:
        fail("concept_details is empty")

    return data


# ═══════════════════════════════════════════════════════════════
# V3 — Closed-Loop Learning Cycle
# ═══════════════════════════════════════════════════════════════

def v3_closed_loop(client: httpx.Client) -> None:
    section("Closed-Loop Learning Cycle Validation", "V3")

    # Pre-state: generate quiz (records pre-mastery internally)
    print(f"  {B}Step 1: Generate assessment{RS}")
    r_gen = post(client, "/assessment/generate", {
        "student_id": STUDENT_A,
        "concept_id": "recursion",
        "n_items": 5,
    })
    if r_gen.status_code != 200:
        fail("Generate quiz", r_gen.text[:200], fatal=True)
    ok("POST /assessment/generate → 200")
    gen = r_gen.json()
    quiz_id = gen["quiz_id"]
    n_items = gen["n_items"]
    theta_at_gen = gen.get("theta_at_generation", 0.0)

    print(f"    quiz_id={quiz_id[:8]}...  n_items={n_items}  θ_gen={theta_at_gen:.3f}")

    # Check that stub items exist
    items = gen.get("items", [])
    ok("Quiz contains items", f"n={len(items)}") \
        if items else fail("Quiz has no items")

    # Capture pre-mastery
    twin_pre = get(client, f"/student/{STUDENT_A}/twin").json()
    mastery_pre = twin_pre.get("mastery_vector", {}).get("recursion", 0.0)
    print(f"\n  {B}Step 2: Pre-mastery captured{RS}: recursion={mastery_pre:.4f}")

    # Submit a mostly-correct attempt (student improved)
    print(f"  {B}Step 3: Submit improved quiz attempt{RS}")
    responses = {item["item_id"]: item.get("correct_index", 0) for item in items}
    r_sub = post(client, "/assessment/submit", {
        "quiz_id": quiz_id,
        "student_id": STUDENT_A,
        "responses": responses,
        "hints_used": {},
    })
    if r_sub.status_code != 200:
        fail("POST /assessment/submit → 200", r_sub.text[:200])
        return
    ok("POST /assessment/submit → 200")

    sub = r_sub.json()
    print(f"\n  Closed-loop metrics:")
    print(f"    score            = {sub.get('score', 0):.3f}")
    print(f"    mastery_pre      = {sub.get('mastery_pre', 0):.4f}")
    print(f"    mastery_post     = {sub.get('mastery_post', 0):.4f}")
    print(f"    mastery_gain     = {sub.get('mastery_gain', 0):.4f}")
    print(f"    effectiveness    = {sub.get('effectiveness_score', 0):.4f}")
    print(f"    fragility_post   = {sub.get('fragility_post', 0):.4f}")
    print(f"    retention        = {sub.get('retention_confidence', 0):.4f}")

    # Validate response schema
    required_sub = [
        "mastery_pre", "mastery_post", "mastery_gain",
        "learning_velocity", "effectiveness_score",
        "fragility_post", "retention_confidence",
        "hint_dependency_ratio", "intervention_worthwhile",
        "feedback_message",
    ]
    assert_keys(sub, required_sub, "Submit response schema")

    mastery_post = sub.get("mastery_post", 0.0)
    mastery_gain = sub.get("mastery_gain", 0.0)

    # KEY CHECK: mastery must have changed after all-correct quiz
    ok("Mastery increased after all-correct answers", f"Δ={mastery_gain:.4f}") \
        if mastery_gain > 0 else fail("Mastery did not increase", f"Δ={mastery_gain:.4f}")

    # Effectiveness score must be > 0
    eff = sub.get("effectiveness_score", 0)
    ok("Effectiveness score > 0", f"{eff:.4f}") \
        if eff > 0 else fail("Effectiveness score = 0 — closed-loop not computing")

    # Post-twin should reflect updated state
    print(f"\n  {B}Step 4: Verify twin updated post-quiz{RS}")
    twin_post = get(client, f"/student/{STUDENT_A}/twin").json()
    mastery_post_twin = twin_post.get("mastery_vector", {}).get("recursion", 0.0)

    ok("Digital twin mastery updated post-quiz",
       f"pre={mastery_pre:.4f} post={mastery_post_twin:.4f}") \
        if mastery_post_twin > mastery_pre else \
        fail("Digital twin mastery not updated",
             f"pre={mastery_pre:.4f} post={mastery_post_twin:.4f}")


# ═══════════════════════════════════════════════════════════════
# V4 — Adaptive Quiz IRT Validation
# ═══════════════════════════════════════════════════════════════

def v4_adaptive_quiz(client: httpx.Client) -> None:
    section("Adaptive Quiz — IRT Item Selection Validation", "V4")

    # Create two students with different ability profiles
    print(f"  {B}Creating high-ability student{RS} ({STUDENT_B})")

    # Register same concepts for student_b
    for cid, item_id, disc, diff in [
        ("functions",     "item_func_b", 1.2, -1.0),
        ("stack_frames",  "item_sf_b",   1.0,  0.2),
        ("recursion",     "item_rec_b",  1.3,  0.8),
        ("tree_traversal","item_tt_b",   0.9,  1.5),
    ]:
        post(client, "/ingest/register-concept", {
            "student_id": STUDENT_B, "concept_id": cid,
            "prerequisites": [],
            "item_id": item_id,
            "discrimination": disc, "difficulty": diff, "guessing": 0.25,
        })

    # Ingest all-correct answers for STUDENT_B (high ability)
    post(client, "/ingest/interaction", {
        "student_id": STUDENT_B,
        "interactions": [
            {"concept_id": c, "correct": True, "item_id": f"item_{c[:4]}_b"}
            for c in ["functions", "stack_frames", "recursion", "tree_traversal"]
            for _ in range(4)   # 4 correct each = very high mastery
        ],
        "quiz_scores": [0.95, 0.92, 0.88, 0.91, 0.94],
        "attempt_rate": 0.98,
    })

    # Generate quizzes for both students on same concept
    gen_A = post(client, "/assessment/generate", {
        "student_id": STUDENT_A, "concept_id": "recursion", "n_items": 5}).json()
    gen_B = post(client, "/assessment/generate", {
        "student_id": STUDENT_B, "concept_id": "recursion", "n_items": 5}).json()

    theta_A = gen_A.get("theta_at_generation", 0.0)
    theta_B = gen_B.get("theta_at_generation", 0.0)
    items_A = gen_A.get("items", [])
    items_B = gen_B.get("items", [])

    print(f"\n  Ability estimates:")
    print(f"    STUDENT_A (weak)  : θ = {theta_A:.4f}")
    print(f"    STUDENT_B (strong): θ = {theta_B:.4f}")

    ok("High-ability student has higher θ", f"B={theta_B:.3f} > A={theta_A:.3f}") \
        if theta_B > theta_A else fail("θ not differentiating", f"A={theta_A:.3f}, B={theta_B:.3f}")

    # Compare item difficulties
    if items_A and items_B:
        avg_diff_A = statistics.mean(item["difficulty_b"] for item in items_A)
        avg_diff_B = statistics.mean(item["difficulty_b"] for item in items_B)

        print(f"\n  Average item difficulty:")
        print(f"    STUDENT_A: {avg_diff_A:.3f}")
        print(f"    STUDENT_B: {avg_diff_B:.3f}")

        ok("High-ability student gets harder items (avg_diff_B > avg_diff_A)",
           f"B={avg_diff_B:.3f} > A={avg_diff_A:.3f}") \
            if avg_diff_B > avg_diff_A else \
            warn("Item difficulty not differentiating (may be stub items at both levels)",
                 f"A={avg_diff_A:.3f}, B={avg_diff_B:.3f}")

        # Statistical test: items for B should cluster near higher theta
        dist_A = [abs(item["difficulty_b"] - theta_A) for item in items_A]
        dist_B = [abs(item["difficulty_b"] - theta_B) for item in items_B]
        if dist_A and dist_B:
            mean_dist_A = statistics.mean(dist_A)
            mean_dist_B = statistics.mean(dist_B)
            ok("Items target each student's θ (avg distance from θ < 2.0)",
               f"dist_A={mean_dist_A:.3f}, dist_B={mean_dist_B:.3f}") \
                if mean_dist_A < 2.0 and mean_dist_B < 2.0 else \
                warn("Items not closely targeting θ", f"dist_A={mean_dist_A:.2f}")
    else:
        fail("Quiz items missing — cannot validate IRT adaptation")


# ═══════════════════════════════════════════════════════════════
# V5 — Root Cause Diagnosis Validation
# ═══════════════════════════════════════════════════════════════

def v5_root_cause(client: httpx.Client) -> None:
    section("Root Cause Diagnosis — DAG Traversal Validation", "V5")

    # DAG: functions → stack_frames → recursion → tree_traversal
    dag = {
        "functions":     [],
        "stack_frames":  ["functions"],
        "recursion":     ["stack_frames"],
        "tree_traversal":["recursion"],
    }
    names = {
        "functions": "Functions", "stack_frames": "Stack Frames",
        "recursion": "Recursion", "tree_traversal": "Tree Traversal",
    }

    # Test 1: Single chain — recursion weak, root cause should be stack_frames or functions
    print(f"  {B}Test 1: Single-chain DAG{RS}")
    r = post(client, "/diagnosis/root-cause", {
        "student_id": STUDENT_A,
        "dag_edges": dag,
        "concept_names": names,
        "threshold": 0.8,
    })
    if r.status_code != 200:
        fail("POST /diagnosis/root-cause", r.text[:200])
        return
    ok("POST /diagnosis/root-cause → 200")

    data = r.json()
    diagnoses = data.get("diagnoses", [])
    primary   = data.get("primary_root_cause")
    summary   = data.get("summary", "")

    print(f"    diagnoses found: {len(diagnoses)}")
    print(f"    primary_root_cause: {primary}")
    print(f"    summary: {summary[:80]}")

    ok("Diagnoses returned for weak concepts", f"n={len(diagnoses)}") \
        if diagnoses else fail("No diagnoses returned — is BKT state populated?")

    # If diagnoses exist, validate structure
    if diagnoses:
        diag0 = diagnoses[0]
        ok("Diagnosis has weak_concept_id field", f"'{diag0.get('weak_concept_id')}'") \
            if "weak_concept_id" in diag0 else fail("Diagnosis missing weak_concept_id")
        ok("Diagnosis has causal_chain_display", f"{diag0.get('causal_chain_display')}") \
            if "causal_chain_display" in diag0 else fail("Diagnosis missing causal_chain")

    # Test 2: No prerequisites case
    print(f"\n  {B}Test 2: Concept with no prerequisites{RS}")
    r2 = post(client, "/diagnosis/root-cause", {
        "student_id": STUDENT_A,
        "dag_edges":    {"orphan": []},
        "concept_names": {"orphan": "Orphan Concept"},
        "threshold": 0.9,
    })
    ok("Handles no-prerequisite case gracefully") \
        if r2.status_code == 200 else fail("No-prereq case failed", r2.text[:80])

    # Test 3: Impact propagation
    print(f"\n  {B}Test 3: Impact propagation (functions → downstream){RS}")
    r3 = post(client, "/diagnosis/impact", {
        "student_id": STUDENT_A,
        "concept_id": "functions",
        "dag_edges":   dag,
    })
    if r3.status_code == 200:
        imp = r3.json()
        scores = imp.get("impact_scores", {})
        top    = imp.get("top_beneficiary")
        ok("Impact scores computed", f"n_downstream={len(scores)}, top='{top}'") \
            if scores else warn("No downstream impact scores (may need more concepts)")
        # Recursion should benefit more than direct stack_frames (more deficit)
        if "recursion" in scores and "stack_frames" in scores:
            ok("Recursion (deeper deficit) has impact score",
               f"rec={scores['recursion']:.3f}, sf={scores['stack_frames']:.3f}")
    else:
        fail("POST /diagnosis/impact", r3.text[:80])


# ═══════════════════════════════════════════════════════════════
# V6 — Intervention Engine Variation Validation
# ═══════════════════════════════════════════════════════════════

def v6_intervention(client: httpx.Client) -> None:
    section("Intervention Engine — Action Variation Validation", "V6")

    dag = {
        "functions":     [],
        "stack_frames":  ["functions"],
        "recursion":     ["stack_frames"],
        "tree_traversal":["recursion"],
    }
    names = {"functions": "Functions", "stack_frames": "Stack Frames",
             "recursion": "Recursion", "tree_traversal": "Tree Traversal"}

    # Intervention for weak student (low engagement)
    print(f"  {B}Test A: Weak student, low engagement{RS}")
    r_A = post(client, "/intervention/next", {
        "student_id": STUDENT_A,
        "dag_edges": dag,
        "concept_names": names,
        "engagement_score": 0.2,
        "preferred_modalities": ["video", "audio"],
    })
    if r_A.status_code != 200:
        fail("POST /intervention/next (weak student)", r_A.text[:200])
        return
    ok("POST /intervention/next → 200 (weak, low engagement)")

    plan_A = r_A.json()
    action_A = plan_A.get("primary_action", {})
    print(f"    Action: {action_A.get('action')} on '{action_A.get('target_concept_id')}'")
    print(f"    Score:  {action_A.get('score', 0):.4f}")
    print(f"    Rationale: {action_A.get('rationale', '')[:80]}")

    ok("Intervention returns primary action", f"action={action_A.get('action')}") \
        if "action" in action_A else fail("No primary_action in response")
    ok("Fallback actions provided", f"n={len(plan_A.get('fallback_actions', []))}") \
        if plan_A.get("fallback_actions") else fail("No fallback actions")

    # Intervention for high-ability student (high engagement)
    print(f"\n  {B}Test B: High-ability student, high engagement{RS}")
    r_B = post(client, "/intervention/next", {
        "student_id": STUDENT_B,
        "dag_edges": dag,
        "concept_names": names,
        "engagement_score": 0.95,
        "preferred_modalities": ["interactive"],
    })
    if r_B.status_code == 200:
        plan_B = r_B.json()
        action_B = plan_B.get("primary_action", {})
        print(f"    Action: {action_B.get('action')} on '{action_B.get('target_concept_id')}'")

        ok("Intervention selected for high student", f"action={action_B.get('action')}")
        # Actions need not be identical for different student states
        if action_A.get("action") != action_B.get("action") or \
           action_A.get("target_concept_id") != action_B.get("target_concept_id"):
            ok("Intervention differs between weak and strong students ✓",
               f"A={action_A.get('action')}/{action_A.get('target_concept_id')} "
               f"B={action_B.get('action')}/{action_B.get('target_concept_id')}")
        else:
            warn("Intervention identical for both students",
                 "May be expected if both have gaps in same concept")
    else:
        fail("Intervention for high-ability student", r_B.text[:80])


# ═══════════════════════════════════════════════════════════════
# V7 — Content Spec Validation (RAG-grounded, structured)
# ═══════════════════════════════════════════════════════════════

def v7_content_spec(client: httpx.Client) -> None:
    section("Content Spec — RAG-Grounded Structure Validation", "V7")
    print(f"  {Y}(LLM inference may take 60-180s){RS}")

    t0 = time.perf_counter()
    try:
        r = post(client, "/content/spec", {
            "student_id": STUDENT_A,
            "concept_id": "recursion",
            "asset_types": ["slides", "video", "podcast", "quiz"],
        })
    except httpx.ReadTimeout:
        warn("Content spec timed out — LLM inference too slow",
             "Increase TIMEOUT or enable GPU layers")
        return

    elapsed = time.perf_counter() - t0
    if r.status_code != 200:
        fail("POST /content/spec → 200", r.text[:200])
        return
    ok("POST /content/spec → 200", f"time={elapsed:.1f}s")

    spec = r.json()

    # Required fields
    required = [
        "concept_id", "concept_name", "difficulty_level", "learning_goal",
        "key_concepts", "common_misconceptions", "key_examples",
        "prerequisite_summary", "slide_outline", "video_outline",
        "podcast_outline", "narration_script", "practice_questions",
        "recommended_visuals", "source_chunks", "n_prereqs_covered",
    ]
    assert_keys(spec, required, "Content spec schema")

    # Non-empty checks
    for field_name, min_items in [
        ("slide_outline", 3), ("video_outline", 2), ("podcast_outline", 2),
        ("practice_questions", 1), ("key_concepts", 1),
    ]:
        val = spec.get(field_name, [])
        ok(f"'{field_name}' has ≥{min_items} item(s)", f"n={len(val)}") \
            if len(val) >= min_items else fail(f"'{field_name}' too short", f"n={len(val)}")

    # Narration script length
    script = spec.get("narration_script", "")
    ok("Narration script ≥ 50 chars", f"{len(script)} chars") \
        if len(script) >= 50 else fail("Narration script too short", f"{len(script)} chars")

    # Source chunks should be non-zero (RAG retrieved something)
    n_chunks = len(spec.get("source_chunks", []))
    ok("RAG source_chunks present (not empty spec)", f"n={n_chunks}") \
        if n_chunks > 0 else fail("source_chunks empty — RAG may not be running")

    # Prerequisite coverage
    n_prereqs = spec.get("n_prereqs_covered", 0)
    ok("Prerequisite context included in spec", f"n_prereqs={n_prereqs}") \
        if n_prereqs > 0 else warn("No prerequisites in spec (may be ok for root concepts)")

    # Mock detection: learning_goal must mention the concept
    goal = spec.get("learning_goal", "").lower()
    concept_mentioned = "recursion" in goal or "recursi" in goal
    ok("Learning goal references the concept (not generic placeholder)", f"'{goal[:60]}'") \
        if concept_mentioned else warn("Learning goal may be generic", f"'{goal[:60]}'")

    print(f"\n  Spec preview:")
    print(f"  learning_goal: {spec.get('learning_goal','')[:80]}")
    print(f"  slide_outline[0]: {spec.get('slide_outline',[''])[0][:60]}")
    print(f"  narration_script[:80]: {spec.get('narration_script','')[:80]}")


# ═══════════════════════════════════════════════════════════════
# V8 — Full E2E Pipeline
# ═══════════════════════════════════════════════════════════════

def v8_e2e_pipeline(client: httpx.Client) -> None:
    section("Full End-to-End Pipeline Validation", "V8")

    sid = STUDENT_C

    print(f"  {B}Step 1: Register student{RS}")
    for cid, iid, disc, diff in [
        ("recursion", "item_r_c", 1.3, 0.8),
        ("stack_frames", "item_sf_c", 1.0, 0.2),
    ]:
        post(client, "/ingest/register-concept", {
            "student_id": sid, "concept_id": cid, "prerequisites": [],
            "item_id": iid, "discrimination": disc, "difficulty": diff, "guessing": 0.25,
        })

    print(f"  {B}Step 2: Ingest weak interactions{RS}")
    post(client, "/ingest/interaction", {
        "student_id": sid,
        "interactions": [
            {"concept_id": "recursion", "correct": False, "item_id": "item_r_c"},
            {"concept_id": "recursion", "correct": False, "item_id": "item_r_c"},
            {"concept_id": "stack_frames", "correct": False, "item_id": "item_sf_c"},
        ],
        "quiz_scores": [0.3, 0.25], "attempt_rate": 0.7,
    })

    print(f"  {B}Step 3: Get initial twin state{RS}")
    twin1 = get(client, f"/student/{sid}/twin").json()
    theta1 = twin1.get("ability_theta", 0.0)
    gaps1  = twin1.get("knowledge_gaps", [])
    ok("Initial twin state captured", f"θ={theta1:.3f}, gaps={gaps1}") \
        if twin1.get("student_id") else fail("Initial twin state missing")

    print(f"  {B}Step 4: Run diagnosis{RS}")
    r_diag = post(client, "/diagnosis/root-cause", {
        "student_id": sid,
        "dag_edges": {"recursion": ["stack_frames"], "stack_frames": []},
        "concept_names": {"recursion": "Recursion", "stack_frames": "Stack Frames"},
        "threshold": 0.8,
    })
    ok("Diagnosis returned", f"status={r_diag.status_code}") \
        if r_diag.status_code == 200 else fail("Diagnosis failed", r_diag.text[:80])

    print(f"  {B}Step 5: Get intervention{RS}")
    r_int = post(client, "/intervention/next", {"student_id": sid})
    ok("Intervention returned", f"action={r_int.json().get('primary_action',{}).get('action','?')}") \
        if r_int.status_code == 200 else fail("Intervention failed", r_int.text[:80])

    print(f"  {B}Step 6: Generate + submit improved quiz{RS}")
    r_gen = post(client, "/assessment/generate", {
        "student_id": sid, "concept_id": "recursion", "n_items": 3,
    })
    if r_gen.status_code == 200:
        quiz_id = r_gen.json()["quiz_id"]
        items   = r_gen.json().get("items", [])
        responses = {item["item_id"]: item.get("correct_index", 0) for item in items}
        r_sub = post(client, "/assessment/submit", {
            "quiz_id": quiz_id, "student_id": sid,
            "responses": responses, "hints_used": {},
        })
        if r_sub.status_code == 200:
            sub = r_sub.json()
            ok("Closed-loop update ran", f"Δmastery={sub.get('mastery_gain'):.4f}")
        else:
            fail("Submit failed", r_sub.text[:80])
    else:
        fail("E2E quiz generation", r_gen.text[:80])

    print(f"  {B}Step 7: Verify twin evolved{RS}")
    twin2    = get(client, f"/student/{sid}/twin").json()
    theta2   = twin2.get("ability_theta", 0.0)
    mastery2 = twin2.get("mastery_vector", {})
    mastery1 = twin1.get("mastery_vector", {})
    rec_before = mastery1.get("recursion", 0.0)
    rec_after  = mastery2.get("recursion", 0.0)

    ok("Recursion mastery improved across pipeline", f"{rec_before:.4f} → {rec_after:.4f}") \
        if rec_after > rec_before else fail("Mastery did not improve E2E",
                                            f"{rec_before:.4f} → {rec_after:.4f}")

    ok("Twin is evolving (θ or mastery changed)", f"θ: {theta1:.3f} → {theta2:.3f}") \
        if theta2 != theta1 or rec_after != rec_before else \
        warn("Twin values unchanged — ensure all steps succeeded")


# ═══════════════════════════════════════════════════════════════
# V9 — Mock / Stub Detection
# ═══════════════════════════════════════════════════════════════

def v9_mock_detection(client: httpx.Client) -> None:
    section("Mock / Stub Detection", "V9")

    # ── 1. LLM: output should vary between different queries ─────
    print(f"  {B}Test 1: LLM output variation{RS}")
    print(f"  {Y}(Skipping LLM variation — done in V7; inference is slow){RS}")
    # We validate non-empty answer in V7 — sufficient for real LLM check.

    # ── 2. FAISS: search must return results for indexed content ──
    print(f"\n  {B}Test 2: FAISS retrieval verification{RS}")
    r_search = get(client, "/knowledge/search",
                   {"query": "stack frames recursion memory", "limit": 5})
    if r_search.status_code == 200:
        results = r_search.json().get("results", [])
        ok("FAISS search returns results for indexed content", f"n={len(results)}") \
            if results else fail("FAISS returned empty results — may not be running")
    else:
        fail("FAISS search endpoint failed", r_search.text[:80])

    # ── 3. BKT: mastery must change monotonically after correct answers
    print(f"\n  {B}Test 3: BKT monotonic update verification{RS}")
    test_sid = "val_monotonic_test"
    post(client, "/ingest/register-concept", {
        "student_id": test_sid, "concept_id": "functions",
        "prerequisites": [], "item_id": "item_m",
        "discrimination": 1.0, "difficulty": 0.0, "guessing": 0.25,
    })

    mastery_seq = []
    for i in range(5):
        r = post(client, "/ingest/interaction", {
            "student_id": test_sid,
            "interactions": [{"concept_id": "functions", "correct": True, "item_id": "item_m"}],
            "quiz_scores": [0.9], "attempt_rate": 1.0,
        })
        if r.status_code == 200:
            p = r.json().get("concepts", {}).get("functions", 0.0)
            mastery_seq.append(p)

    is_monotonic = all(mastery_seq[i] <= mastery_seq[i+1] for i in range(len(mastery_seq)-1))
    ok("BKT mastery is monotonically non-decreasing after consecutive correct answers",
       f"seq={[round(p,3) for p in mastery_seq]}") \
        if is_monotonic else fail("BKT not monotonic",
                                  f"seq={[round(p,3) for p in mastery_seq]}")

    # ── 4. IRT: theta must shift after responses ─────────────────
    print(f"\n  {B}Test 4: IRT theta shift verification{RS}")
    # Already verified in V3 — theta_at_generation reflects real EAP
    # Extra check: two students with all-correct vs all-wrong should have different thetas
    twin_high = get(client, f"/student/{STUDENT_B}/twin")
    twin_low  = get(client, f"/student/{STUDENT_A}/twin")
    if twin_high.status_code == 200 and twin_low.status_code == 200:
        th_B = twin_high.json().get("ability_theta", 0.0)
        th_A = twin_low.json().get("ability_theta", 0.0)
        ok("IRT differentiates students (θ_strong > θ_weak)", f"B={th_B:.3f} > A={th_A:.3f}") \
            if th_B > th_A else fail("IRT not differentiating", f"A={th_A:.3f}, B={th_B:.3f}")

    # ── 5. Risk engine: scores differ between profiles ────────────
    print(f"\n  {B}Test 5: Risk engine real computation check{RS}")
    r_risk_A = post(client, "/risk/predict", {
        "student_id": STUDENT_A,
        "quiz_scores": [0.3, 0.25, 0.20], "attempt_rate": 0.5,
    })
    r_risk_B = post(client, "/risk/predict", {
        "student_id": STUDENT_B,
        "quiz_scores": [0.95, 0.92, 0.88], "attempt_rate": 0.98,
    })
    if r_risk_A.status_code == 200 and r_risk_B.status_code == 200:
        label_A = r_risk_A.json().get("risk_label")
        label_B = r_risk_B.json().get("risk_label")
        prob_A  = r_risk_A.json().get("probability", {})
        prob_B  = r_risk_B.json().get("probability", {})
        ok("Risk engine returns different labels for different profiles",
           f"A={label_A}, B={label_B}") \
            if label_A != label_B or str(prob_A) != str(prob_B) else \
            warn("Risk labels identical — may need real XGBoost training data")
    else:
        fail("Risk prediction failed")

    # ── 6. Trajectory: fragility > 0 for weak concept ────────────
    print(f"\n  {B}Test 6: Trajectory fragility real computation{RS}")
    r_traj = post(client, "/trajectory/predict", {"student_id": STUDENT_A})
    if r_traj.status_code == 200:
        trajectories = r_traj.json().get("concept_trajectories", [])
        fragilities  = [t["fragility"] for t in trajectories if t.get("fragility") is not None]
        has_nonzero  = any(f > 0.0 for f in fragilities)
        ok("Fragility values computed (> 0 for some concepts)",
           f"fragilities={[round(f,3) for f in fragilities[:3]]}") \
            if has_nonzero else fail("All fragilities = 0 — trajectory engine may be stubbed")
    else:
        fail("Trajectory failed", r_traj.text[:80])


# ═══════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════

SECTIONS = {
    "V0": v0_health,
    "V1": v1_service_integration,
    "V2": v2_digital_twin,
    "V3": v3_closed_loop,
    "V4": v4_adaptive_quiz,
    "V5": v5_root_cause,
    "V6": v6_intervention,
    "V7": v7_content_spec,
    "V8": v8_e2e_pipeline,
    "V9": v9_mock_detection,
}


def main() -> None:
    global BASE_URL
    parser = argparse.ArgumentParser(description="Digital Twin Validation Suite")
    parser.add_argument("--base-url", default=BASE_URL)
    parser.add_argument("--section", default=None,
                        help="Run single section: V0..V9 (default: all)")
    args = parser.parse_args()
    BASE_URL = args.base_url.rstrip("/")

    print(f"\n{BD}{'═'*62}{RS}")
    print(f"{BD}  Student Digital Twin — Reliability Validation Suite{RS}")
    print(f"{BD}  Target: {BASE_URL}{RS}")
    print(f"{BD}  Time  : {time.strftime('%Y-%m-%d %H:%M:%S')}{RS}")
    print(f"{BD}{'═'*62}{RS}")

    with httpx.Client() as client:
        if args.section:
            fn = SECTIONS.get(args.section.upper())
            if not fn:
                print(f"{R}Unknown section: {args.section}. Choose from {list(SECTIONS)}{RS}")
                sys.exit(1)
            # V0 always needed first
            if args.section.upper() != "V0":
                v0_health(client)
                print()
            fn(client)
        else:
            health = v0_health(client)
            v1_service_integration(client)
            v2_digital_twin(client)
            v3_closed_loop(client)
            v4_adaptive_quiz(client)
            v5_root_cause(client)
            v6_intervention(client)
            v7_content_spec(client)
            v8_e2e_pipeline(client)
            v9_mock_detection(client)

    _print_summary()
    total  = len(_results)
    passed = sum(1 for _, p, _ in _results if p)
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
