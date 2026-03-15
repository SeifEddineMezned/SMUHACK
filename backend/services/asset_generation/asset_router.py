from typing import Dict, Any

class AssetRouter:
    @staticmethod
    def derive_personalization_params(
        mastery: float,
        theta: float,
        risk_label: str,
        root_cause_chain: list[str],
        prerequisite_focus: str,
        target_concept: str,
        recommended_modality: str
    ) -> Dict[str, Any]:
        
        is_prereq_gap = bool(prerequisite_focus and prerequisite_focus != target_concept)
        
        # Default Params
        params = {
            "tone": "analytical and balanced",
            "pacing": "moderate",
            "complexity": "medium",
            "visual_support_level": "medium",
            "prerequisite_weight": "moderate",
            "misconception_emphasis": "medium",
            "recommended_modality": recommended_modality
        }
        
        if mastery < 0.5 or is_prereq_gap or risk_label in ["At-Risk", "High-Risk"]:
            params["tone"] = "patient, highly concrete, and foundational"
            params["pacing"] = "slow and step-by-step"
            params["complexity"] = "low, focusing on visual analogies"
            params["visual_support_level"] = "high"
            params["prerequisite_weight"] = "heavy (60%+ focus on prerequisite)"
            params["misconception_emphasis"] = "high"
        
        elif mastery >= 0.8 and theta > 0.5:
            params["tone"] = "fast-paced and academic"
            params["pacing"] = "fast, synthesis-oriented"
            params["complexity"] = "high, introducing formal notation"
            params["visual_support_level"] = "low"
            params["prerequisite_weight"] = "minimal"
            params["misconception_emphasis"] = "low"
            
        return params
