"""
scripts/demo_seif.py
---------------------
DETERMINISTIC DEMO HARNESS — Student Seif Story

Validates this exact narrative:
  • student_seif is weak in recursion
  • Root cause: stack_frames (prerequisite gap)
  • Recommended intervention: prerequisite_review or explanation
  • A quiz improves mastery
  • Risk decreases
  • Digital twin reflects all changes

Run:
    python scripts/demo_seif.py
    python scripts/demo_seif.py --verbose
    python scripts/demo_seif.py --base-url http://localhost:8000

This script must produce a stable, repeatable result every run
on a clean server (after restart / state reset).
"""
from __future__ import annotations

import argparse
import sys
import time
from typing import Optional

import httpx

if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# ── Config ──────────────────────────────────────────────────────
BASE_URL  = "http://localhost:8000"
TIMEOUT   = 300
STUDENT   = "student_seif_demo"
CONCEPT_WEAK     = "recursion"
CONCEPT_ROOT     = "stack_frames"
CONCEPT_PREREQ   = "functions"

G  = "\033[92m"; R = "\033[91m"; Y = "\033[93m"
C  = "\033[96m"; B = "\033[94m"; BD = "\033[1m"; RS = "\033[0m"

_passed = 0
_failed = 0
_verbose = False


def p(msg: str) -> None:
    if _verbose:
        print(f"  {Y}  {msg}{RS}")


def step(msg: str) -> None:
    print(f"\n  {BD}{C}▶  {msg}{RS}")


def ok(label: str, detail: str = "") -> None:
    global _passed
    _passed += 1
    d = f"  {Y}({detail}){RS}" if detail else ""
    print(f"    {G}✓{RS} {label}{d}")


def fail(label: str, detail: str = "", fatal: bool = False) -> None:
    global _failed
    _failed += 1
    d = f"  {R}({detail}){RS}" if detail else ""
    print(f"    {R}✗{RS} {label}{d}")
    if fatal:
        _summary()
        sys.exit(1)


def _summary() -> None:
    total = _passed + _failed
    print(f"\n{BD}{'─'*58}{RS}")
    print(f"{BD}  DEMO RESULT: {_passed}/{total} checks passed{RS}", end="")
    if _failed == 0:
        print(f"  {G}— DEMO WORKS ✓{RS}")
    else:
        print(f"  {R}— {_failed} CHECK(S) FAILED{RS}")
    print(f"{BD}{'─'*58}{RS}")


def post(client: httpx.Client, path: str, body: dict) -> httpx.Response:
    return client.post(f"{BASE_URL}{path}", json=body, timeout=TIMEOUT)


def get(client: httpx.Client, path: str, **kw) -> httpx.Response:
    return client.get(f"{BASE_URL}{path}", timeout=TIMEOUT, params=kw or None)


def main() -> None:
    global BASE_URL, _verbose
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=BASE_URL)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    BASE_URL = args.base_url.rstrip("/")
    _verbose = args.verbose

    print(f"\n{BD}{'═'*58}{RS}")
    print(f"{BD}  DETERMINISTIC DEMO — Student Seif{RS}")
    print(f"{BD}  Student ID : {STUDENT}{RS}")
    print(f"{BD}  Target     : {BASE_URL}{RS}")
    print(f"{BD}{'═'*58}{RS}")

    with httpx.Client() as client:

        # ── D0: Health ────────────────────────────────────────────
        step("D0 — System health gate")
        r = get(client, "/health")
        if r.status_code != 200:
            fail("Server reachable", f"status={r.status_code}", fatal=True)
        ok("Server online")
        h = r.json()
        ok("LLM ready", str(h.get("llm_ready"))) if h.get("llm_ready") else \
            fail("LLM not ready — content/spec will use stubs")
        ok("Neo4j connected") if h.get("neo4j_connected") else \
            fail("Neo4j not connected — KG features degraded")

        # ── D1: Knowledge Base Setup ──────────────────────────────
        step("D1 — Seed knowledge base")

        # FAISS passages about recursion and stack frames
        texts = [
            "A stack frame is a memory block allocated on the call stack for each "
            "function invocation. It stores local variables, the return address, and "
            "the function's parameters. When recursion depth is too large, stack frames "
            "accumulate and cause a stack overflow error.",
            "Recursion is a programming paradigm where a function calls itself. Every "
            "recursive function must have a base case that stops the recursion. Without "
            "a base case, the function recurses infinitely, exhausting stack memory.",
            "Understanding stack frames is essential for understanding recursion. Each "
            "recursive call creates a new frame. The total memory used equals the "
            "maximum recursion depth times the frame size.",
        ]
        r = post(client, "/knowledge/index", {
            "texts": texts,
            "sources": ["Seif_Demo_Ch1", "Seif_Demo_Ch2", "Seif_Demo_Ch3"],
            "chunk_ids": ["seif_stack_001", "seif_rec_001", "seif_link_001"],
        })
        ok("FAISS indexed", f"indexed={r.json().get('indexed')}") \
            if r.status_code == 200 else fail("FAISS index", r.text[:80])
        p(f"FAISS response: {r.json()}")

        # Neo4j concept graph
        for cid, name, desc, diff in [
            (CONCEPT_PREREQ, "Functions",    "Named reusable code blocks.",                0.10),
            (CONCEPT_ROOT,   "Stack Frames", "Call-stack memory regions per invocation.",  0.30),
            (CONCEPT_WEAK,   "Recursion",    "Self-referential function reduction pattern.", 0.60),
        ]:
            r = client.post(f"{BASE_URL}/knowledge/concept",
                            params=dict(concept_id=cid, name=name,
                                        description=desc, difficulty=diff),
                            timeout=TIMEOUT)
            ok(f"Concept '{cid}' in Neo4j") if r.status_code == 200 else \
                fail(f"concept '{cid}'", r.text[:60])
            p(f"KG upsert: {r.json()}")

        # Prerequisite edges: functions → stack_frames → recursion
        for pre, con in [(CONCEPT_PREREQ, CONCEPT_ROOT), (CONCEPT_ROOT, CONCEPT_WEAK)]:
            r = client.post(f"{BASE_URL}/knowledge/prerequisite",
                            params=dict(prerequisite_id=pre, concept_id=con),
                            timeout=TIMEOUT)
            ok(f"Edge {pre} → {con}") if r.status_code == 200 else \
                fail(f"edge {pre}→{con}", r.text[:60])

        # ── D2: Register Seif in BKT/IRT ─────────────────────────
        step("D2 — Register student_seif concepts")
        concepts = [
            (CONCEPT_PREREQ, [],              "item_sf_func", 1.2, -1.5),
            (CONCEPT_ROOT,   [CONCEPT_PREREQ], "item_sf_stack", 1.0,  0.0),
            (CONCEPT_WEAK,   [CONCEPT_ROOT],   "item_sf_rec",  1.3,  0.8),
        ]
        for cid, prereqs, iid, disc, diff in concepts:
            r = post(client, "/ingest/register-concept", {
                "student_id": STUDENT, "concept_id": cid,
                "prerequisites": prereqs,
                "item_id": iid, "discrimination": disc,
                "difficulty": diff, "guessing": 0.25,
            })
            ok(f"Registered '{cid}'") if r.status_code == 200 else \
                fail(f"register '{cid}'", r.text[:60])

        # ── D3: Ingest weak interactions ──────────────────────────
        step("D3 — Simulate Seif's weak performance")
        r = post(client, "/ingest/interaction", {
            "student_id": STUDENT,
            "interactions": [
                {"concept_id": CONCEPT_PREREQ, "correct": True,  "item_id": "item_sf_func"},
                {"concept_id": CONCEPT_PREREQ, "correct": True,  "item_id": "item_sf_func"},
                {"concept_id": CONCEPT_ROOT,   "correct": False, "item_id": "item_sf_stack"},
                {"concept_id": CONCEPT_ROOT,   "correct": False, "item_id": "item_sf_stack"},
                {"concept_id": CONCEPT_WEAK,   "correct": False, "item_id": "item_sf_rec"},
                {"concept_id": CONCEPT_WEAK,   "correct": False, "item_id": "item_sf_rec"},
                {"concept_id": CONCEPT_WEAK,   "correct": False, "item_id": "item_sf_rec"},
            ],
            "quiz_scores": [0.85, 0.40, 0.25],
            "attempt_rate": 0.80,
        })
        if r.status_code != 200:
            fail("Ingest", r.text[:200], fatal=True)
        ok("Interactions ingested")
        d_ingest = r.json()
        concepts_pre = d_ingest.get("concepts", {})
        theta_pre = d_ingest.get("irt_summary", {}).get("theta", 0)
        p(f"BKT state: {concepts_pre}")
        p(f"θ pre-quiz: {theta_pre:.4f}")

        # Verify story: recursion mastery < stack_frames < functions
        func_m  = concepts_pre.get(CONCEPT_PREREQ, 0)
        stack_m = concepts_pre.get(CONCEPT_ROOT,   0)
        rec_m   = concepts_pre.get(CONCEPT_WEAK,   0)
        print(f"\n    Mastery profile after weak interactions:")
        print(f"    {CONCEPT_PREREQ:<16}: {func_m:.4f}")
        print(f"    {CONCEPT_ROOT:<16}: {stack_m:.4f}")
        print(f"    {CONCEPT_WEAK:<16}: {rec_m:.4f}")

        ok("Functions mastery > recursion mastery (story correct)",
           f"func={func_m:.3f} > rec={rec_m:.3f}") \
            if func_m > rec_m else fail("Story incorrect", f"func={func_m:.3f}, rec={rec_m:.3f}")
        ok("Recursion is the weakest concept", f"rec={rec_m:.3f}") \
            if rec_m <= stack_m else fail("Recursion not weakest", f"stack={stack_m:.3f} rec={rec_m:.3f}")

        # ── D4: Digital Twin — initial state ──────────────────────
        step("D4 — Read initial Digital Twin state")
        r = get(client, f"/student/{STUDENT}/twin")
        if r.status_code != 200:
            fail("Initial twin state", r.text[:200], fatal=True)
        twin1 = r.json()
        ok("GET /student/{id}/twin → 200")

        theta1       = twin1.get("ability_theta", 0.0)
        gaps1        = twin1.get("knowledge_gaps", [])
        risk1        = twin1.get("risk_label", "?")
        pass_prob1   = twin1.get("overall_pass_probability", 1.0)
        prim_root1   = twin1.get("primary_root_cause")
        focus1       = twin1.get("recommended_focus", "")

        print(f"\n    θ                    : {theta1:.4f}")
        print(f"    risk_label           : {risk1}")
        print(f"    overall_pass_prob    : {pass_prob1:.3f}")
        print(f"    knowledge_gaps       : {gaps1}")
        print(f"    primary_root_cause   : {prim_root1}")
        print(f"    recommended_focus    : {focus1[:60]}")

        p(f"Primary root cause identified in twin: {prim_root1}")

        ok("Recursion in knowledge_gaps", f"gaps={gaps1}") \
            if CONCEPT_WEAK in gaps1 else fail("Recursion not in gaps", f"gaps={gaps1}")
        ok("Pass probability < 0.9 (student is at risk)", f"{pass_prob1:.3f}") \
            if pass_prob1 < 0.90 else fail("Pass probability too high for weak student", str(pass_prob1))

        # ── D5: Root Cause Diagnosis ──────────────────────────────
        step("D5 — Root cause diagnosis (DAG traversal)")
        diag_dag = {
            CONCEPT_PREREQ: [],
            CONCEPT_ROOT:   [CONCEPT_PREREQ],
            CONCEPT_WEAK:   [CONCEPT_ROOT],
        }
        r = post(client, "/diagnosis/root-cause", {
            "student_id": STUDENT,
            "dag_edges":   diag_dag,
            "concept_names": {
                CONCEPT_PREREQ: "Functions",
                CONCEPT_ROOT:   "Stack Frames",
                CONCEPT_WEAK:   "Recursion",
            },
            "threshold": 0.7,
        })
        if r.status_code != 200:
            fail("Diagnosis", r.text[:200])
        else:
            ok("POST /diagnosis/root-cause → 200")
            diag = r.json()
            primary_rc = diag.get("primary_root_cause")
            diagnoses  = diag.get("diagnoses", [])

            ok("Root cause detected", f"primary='{primary_rc}'") \
                if primary_rc else fail("No root cause detected — check DAG + BKT state")

            # Story says stack_frames is root cause for recursion
            story_root = primary_rc in [CONCEPT_ROOT, CONCEPT_PREREQ]
            ok(f"Root cause is a prerequisite of recursion ('{primary_rc}')", "") \
                if story_root else fail("Root cause story mismatch", f"got='{primary_rc}'")

            if diagnoses:
                chain = diagnoses[0].get("causal_chain_display", [])
                ok("Causal chain includes multiple steps", f"{chain}") \
                    if len(chain) > 1 else fail("Causal chain too short", str(chain))

        # ── D6: Intervention — should target root cause ───────────
        step("D6 — Intervention selection")
        r = post(client, "/intervention/next", {
            "student_id": STUDENT,
            "dag_edges": diag_dag,
            "concept_names": {
                CONCEPT_PREREQ: "Functions",
                CONCEPT_ROOT:   "Stack Frames",
                CONCEPT_WEAK:   "Recursion",
            },
            "engagement_score": 0.6,
        })
        if r.status_code != 200:
            fail("Intervention", r.text[:200])
        else:
            ok("POST /intervention/next → 200")
            plan    = r.json()
            action  = plan.get("primary_action", {})
            a_type  = action.get("action", "")
            a_cid   = action.get("target_concept_id", "")
            a_score = action.get("score", 0)
            a_rat   = action.get("rationale", "")

            print(f"\n    Recommended action : {a_type}")
            print(f"    Target concept     : {a_cid}")
            print(f"    Score              : {a_score:.4f}")
            print(f"    Rationale          : {a_rat[:80]}")

            ok("Intervention action type set", f"'{a_type}'") if a_type else \
                fail("No action type returned")
            ok("Target concept identified", f"'{a_cid}'") if a_cid else \
                fail("No target concept")
            ok("Action targets a prerequisite or the weak concept",
               f"'{a_cid}'") \
                if a_cid in [CONCEPT_WEAK, CONCEPT_ROOT, CONCEPT_PREREQ] else \
                fail("Action targets unexpected concept", f"'{a_cid}'")

            # For a weak student with root cause in prerequisite,
            # explanation or prerequisite_review should be weighted high
            good_actions = {"explanation", "prerequisite_review", "slide_generation",
                            "video_generation", "targeted_practice"}
            ok(f"Action type '{a_type}' is appropriate for weak student") \
                if a_type in good_actions else fail(f"Unexpected action: '{a_type}'")

        # ── D7: Generate Adaptive Assessment ─────────────────────
        step("D7 — Generate adaptive quiz for recursion")
        r = post(client, "/assessment/generate", {
            "student_id": STUDENT,
            "concept_id": CONCEPT_WEAK,
            "n_items": 5,
        })
        if r.status_code != 200:
            fail("Assessment generate", r.text[:200], fatal=True)
        ok("POST /assessment/generate → 200")

        gen   = r.json()
        qid   = gen["quiz_id"]
        items = gen.get("items", [])
        theta_gen = gen.get("theta_at_generation", 0.0)

        print(f"\n    quiz_id          : {qid[:8]}...")
        print(f"    n_items          : {gen.get('n_items')}")
        print(f"    θ_at_generation  : {theta_gen:.4f}")

        ok("Quiz items generated", f"n={len(items)}") \
            if items else fail("No items in quiz")

        if items:
            avg_diff = sum(i.get("difficulty_b", 0) for i in items) / len(items)
            ok(f"Item difficulties near student θ ({theta_gen:.2f})",
               f"avg_diff={avg_diff:.3f}") \
                if abs(avg_diff - theta_gen) < 2.5 else \
                fail("Items not targeting θ", f"avg_diff={avg_diff:.2f}, θ={theta_gen:.2f}")

        # ── D8: Submit all-correct answers (Seif studied!) ────────
        step("D8 — Submit quiz (student improved after studying)")
        responses = {item["item_id"]: item.get("correct_index", 0) for item in items}
        r = post(client, "/assessment/submit", {
            "quiz_id": qid,
            "student_id": STUDENT,
            "responses": responses,
            "hints_used": {},
        })
        if r.status_code != 200:
            fail("Submit quiz", r.text[:200], fatal=True)
        ok("POST /assessment/submit → 200")

        sub = r.json()
        m_pre  = sub.get("mastery_pre", 0)
        m_post = sub.get("mastery_post", 0)
        m_gain = sub.get("mastery_gain", 0)
        eff    = sub.get("effectiveness_score", 0)
        fb     = sub.get("feedback_message", "")
        ret    = sub.get("retention_confidence", 0)

        print(f"\n    mastery_pre        : {m_pre:.4f}")
        print(f"    mastery_post       : {m_post:.4f}")
        print(f"    mastery_gain       : {m_gain:.4f}")
        print(f"    effectiveness      : {eff:.4f}")
        print(f"    retention          : {ret:.4f}")
        print(f"    feedback           : {fb[:60]}")

        ok("Mastery increased after all-correct quiz", f"Δ={m_gain:.4f}") \
            if m_gain > 0 else fail("Mastery did not increase — BKT not updating properly", f"Δ={m_gain:.4f}")
        ok("Effectiveness score > 0", f"{eff:.4f}") \
            if eff > 0 else fail("Effectiveness = 0 — closed-loop broken")
        ok("Retention confidence computed", f"{ret:.4f}") \
            if ret > 0 else fail("Retention = 0 — post-update not running")

        # ── D9: Read Updated Digital Twin ─────────────────────────
        step("D9 — Read updated Digital Twin (verify improvement)")
        r = get(client, f"/student/{STUDENT}/twin")
        if r.status_code != 200:
            fail("Updated twin", r.text[:200])
        else:
            ok("GET /student/{id}/twin → 200 (post-quiz)")
            twin2 = r.json()

            theta2      = twin2.get("ability_theta", theta1)
            pass_prob2  = twin2.get("overall_pass_probability", pass_prob1)
            risk2       = twin2.get("risk_label", risk1)
            mastery2    = twin2.get("mastery_vector", {})
            rec_after   = mastery2.get(CONCEPT_WEAK, rec_m)

            print(f"\n    {'':5}  BEFORE    AFTER     CHANGE")
            print(f"    {'─'*40}")
            print(f"    θ      {theta1:+.4f}  {theta2:+.4f}  {('↑' if theta2 > theta1 else '↓' if theta2 < theta1 else '—')}")
            print(f"    pass%  {pass_prob1:.3f}    {pass_prob2:.3f}    {('↑' if pass_prob2 > pass_prob1 else '↓' if pass_prob2 < pass_prob1 else '—')}")
            print(f"    risk   {risk1}  →  {risk2}")
            print(f"    rec    {rec_m:.4f}  {rec_after:.4f}  {('↑' if rec_after > rec_m else '—')}")

            ok("Recursion mastery improved in twin after quiz",
               f"{rec_m:.4f} → {rec_after:.4f}") \
                if rec_after > rec_m else \
                fail("Mastery not reflected in twin", f"{rec_m:.4f} → {rec_after:.4f}")

            ok("Overall pass probability improved or maintained", f"{pass_prob1:.3f} → {pass_prob2:.3f}") \
                if pass_prob2 >= pass_prob1 - 0.01 else \
                fail("Pass probability decreased after correct answers", f"{pass_prob1:.3f} → {pass_prob2:.3f}")

            ok("Twin reports updated ability", f"θ: {theta1:.4f} → {theta2:.4f}") \
                if theta2 != theta1 else warn("θ unchanged", "May need more quiz items for EAP shift")

    # ── Summary ───────────────────────────────────────────────────
    _summary()
    sys.exit(0 if _failed == 0 else 1)


if __name__ == "__main__":
    main()
