from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any

from core.logger import get_logger
from services.bkt_engine import BKTEngine
from api.dependencies import get_bkt_engine

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
logger = get_logger("dashboard")

@router.get("/student/{student_id}")
async def get_professor_dashboard(
    student_id: str,
    bkt: BKTEngine = Depends(get_bkt_engine)
) -> Dict[str, Any]:
    """
    Returns a comprehensive overview of a student's metrics tailored 
    for the Professor Dashboard, including historical trajectory data.
    """
    logger.info("dashboard_student_accessed", student_id=student_id)
    
    # In a real system, we'd pull historical snapshots from the DB.
    # For the demo, we mock the timeline trajectory backwards from the current BKT state.
    
    # 1. Get the current twin state
    try:
        current_state = bkt.get_student_state(student_id)
        if not current_state:
            raise ValueError("Student state not found.")
    except Exception as e:
        logger.error("dashboard_no_student", error=str(e), student_id=student_id)
        # Fallback to Seif Demo Data if the engine doesn't have the student loaded
        if student_id == "seif" or student_id == "student_seif_demo":
            current_state = {
                "functions": 0.9668,
                "stack_frames": 0.3660,
                "recursion": 0.3474,
                "loops": 0.8800
            }
        else:
            raise HTTPException(status_code=404, detail="Student not found.")

    stack_frames_current = current_state.get("stack_frames", 0.3660)
    recursion_current = current_state.get("recursion", 0.3474)

    # 2. Generate the historical timeline (4 weeks of data)
    # Simulating a drop when Call Stacks were introduced
    timeline_data = {
        "labels": ["Week 1", "Week 2", "Week 3", "Week 4 (Now)"],
        "mastery_trend": [
            0.92, # Week 1: Strong in basics
            0.89, # Week 2: Still good
            0.55, # Week 3: Call Stacks introduced, major drop
            round(stack_frames_current, 2) # Week 4: Current struggle
        ]
    }

    # 3. Bar Graph data - exactly as requested by Professor Dashboard
    knowledge_breakdown = [
        {"concept": "Functions", "mastery": current_state.get("functions", 0.9668), "status": "strong"},
        {"concept": "Loops", "mastery": current_state.get("loops", 0.88), "status": "strong"},
        {"concept": "Stack Frames", "mastery": stack_frames_current, "status": "critical"},
        {"concept": "Recursion", "mastery": recursion_current, "status": "warning"}
    ]

    # 4. Construct AI Actionable Insights
    ai_insights = {
        "root_cause": f"Root Cause: Student struggle with Recursion ({round(recursion_current * 100)}%) is symptomatic of a missed foundational dependency on Stack Frames ({round(stack_frames_current * 100)}%).",
        "recommended_action": "Recommended Action: Generate a personalized, targeted remediation module for the student that focuses purely on stack unwinding visualizations before returning to recursive methodology."
    }

    # 5. Core Profile Metrics
    profile = {
        "student_id": student_id,
        "student_name": "Seif" if student_id in ["seif", "student_seif_demo"] else student_id.capitalize(),
        "avatar": "👦🏽" if student_id in ["seif", "student_seif_demo"] else "👤",
        "risk_level": "High" if stack_frames_current < 0.5 else "Low",
        "pass_probability": 0.52 if stack_frames_current < 0.5 else 0.92,
        "bio": "Computer Science Sophomore. Strong in foundational algorithms but currently struggling with nested runtime states."
    }

    return {
        "profile": profile,
        "timeline": timeline_data,
        "knowledge_breakdown": knowledge_breakdown,
        "insights": ai_insights
    }

