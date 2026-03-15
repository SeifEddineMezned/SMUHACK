import json
import sys
import os
import re

from llm_engine import init_llm, generate_text
from tts_engine import init_tts
from pdf_generator import generate_pdf
from podcast_generator import generate_podcast
from video_generator import generate_video


def extract_json(text):
    """Utility to extract JSON if LLM wraps it in markdown blocks."""
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        text = text.split("```")[1].split("```")[0]
    return text.strip()


def split_into_sentences(text):
    """Split text into sentences using punctuation boundaries."""
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    return [s.strip() for s in sentences if s.strip()]


def parse_input(data):
    """
    Flexibly parse both the new rich pedagogical JSON and the older simple JSON format.
    Returns: (topic, details, audience, outlines)
    """
    outlines = {}

    # --- New pedagogical schema ---
    if "generation_metadata" in data:
        meta = data.get("generation_metadata", {})
        strat = data.get("pedagogical_strategy", {})
        ctx = data.get("grounding_context", {})
        asset = data.get("asset_outlines", {})
        snap = data.get("student_state_snapshot", {})

        topic = meta.get("concept_name", meta.get("concept_id", "Unknown Concept"))
        audience = f"{snap.get('student_level', 'student').capitalize()} students (risk: {snap.get('risk_label', 'N/A')})"
        details = (
            strat.get("learning_goal", "") + " " +
            strat.get("remediation_goal", "") + " " +
            ctx.get("course_grounding_summary", "")
        ).strip()

        outlines = {
            "slide_outline": asset.get("slide_outline", []),
            "video_outline": asset.get("video_outline", []),
            "podcast_outline": asset.get("podcast_outline", []),
            "narration_script": asset.get("narration_script", ""),
        }
    # --- Legacy simple schema ---
    else:
        topic = data.get("topic", "General Topic")
        details = data.get("details", "")
        audience = data.get("target_audience", "General Audience")

    return topic, details, audience, outlines


def main(input_file):
    if not os.path.exists(input_file):
        print(f"Error: {input_file} not found.")
        sys.exit(1)

    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    topic, details, audience, outlines = parse_input(data)
    pre_narration = outlines.get("narration_script", "")
    pre_slides = outlines.get("slide_outline", [])
    pre_video_outline = outlines.get("video_outline", [])
    pre_podcast_outline = outlines.get("podcast_outline", [])

    print(f"--- Starting local content generation for: {topic} ---")

    # 1. Initialize Engines
    print("Step 1: Initializing AI Engines...")
    init_llm()
    init_tts()

    # 2. Generate Content Scripts
    print("\nStep 2: Generating content scripts with LLM...")

    # ─── PDF Slides ───────────────────────────────────────────────────────────
    # If the JSON already has a slide_outline, use it to prime the LLM for richer detail
    slide_context = ""
    if pre_slides:
        slide_context = "Pre-defined slide structure:\n" + "\n".join(
            f"Slide {s.get('slide_number', i+1)}: {s.get('title', '')} — {s.get('content', '')}"
            for i, s in enumerate(pre_slides)
        )

    pdf_prompt = (
        f'You are an expert educational content designer.\n'
        f'Create a detailed presentation on "{topic}" for {audience}.\n'
        f'Educational goal: {details}\n'
        f'{slide_context}\n\n'
        f'Return ONLY a valid JSON array. Each element must have exactly these keys:\n'
        f'"title", "subtitle", "content" (2-3 full sentences), '
        f'"bullets" (array of 4-5 strings), "summary" (1 sentence).\n'
        f'Cover: Introduction, Core Concept, Detailed Explanation, Examples, Common Mistakes, Conclusion.\n'
        f'Output ONLY the JSON array, no markdown, no extra text.'
    )
    pdf_json_str = extract_json(generate_text(pdf_prompt, max_new_tokens=1200))
    print("PDF script generated.")
    try:
        pdf_data = json.loads(pdf_json_str)
    except json.JSONDecodeError:
        print("Failed to parse PDF JSON. Using outline as fallback.")
        if pre_slides:
            pdf_data = [
                {
                    "title": s.get("title", f"Slide {i+1}"),
                    "subtitle": "",
                    "content": s.get("content", ""),
                    "bullets": [],
                    "summary": ""
                }
                for i, s in enumerate(pre_slides)
            ]
        else:
            pdf_data = [{"title": topic, "subtitle": "Overview", "content": details[:400], "bullets": [], "summary": ""}]

    # ─── Podcast Script ───────────────────────────────────────────────────────
    podcast_context = ""
    if pre_podcast_outline:
        podcast_context = "Follow this structure:\n" + "\n".join(f"- {p}" for p in pre_podcast_outline)
    if pre_narration:
        podcast_context += f"\nSeed idea to expand on: {pre_narration}"

    podcast_prompt = (
        f'You are an expert educational narrator, similar to NotebookLM audio overviews.\n'
        f'Write a rich, conversational 90-second educational monologue about "{topic}" for {audience}.\n'
        f'Educational goal: {details}\n'
        f'{podcast_context}\n\n'
        f'IMPORTANT STYLE RULES:\n'
        f'- Start with a compelling hook or surprising fact that grabs attention\n'
        f'- Use natural, flowing conversational language — NOT bullet points read aloud\n'
        f'- Include at least one clear analogy or real-world comparison\n'
        f'- Explain the WHY behind concepts, not just the WHAT\n'
        f'- Use phrases like "Think of it this way...", "Here\'s what makes this interesting...", "The key insight is..."\n'
        f'- Build understanding step by step — simple → complex\n'
        f'- End with a memorable takeaway or call to reflection\n'
        f'- Write ONLY the spoken words. No stage directions, no speaker labels.\n'
        f'Target length: approximately 200-250 words of spoken narration.'
    )
    podcast_script = generate_text(podcast_prompt, max_new_tokens=1000)
    print("Podcast script generated.")

    # ─── Video Storyboard (one scene per spoken sentence, with visuals) ─────────
    video_context = ""
    if pre_video_outline:
        video_context = "Content to cover:\n" + "\n".join(f"- {v}" for v in pre_video_outline)
    if pre_narration:
        video_context += f"\nNarration to visualize: {pre_narration}"

    video_prompt = (
        f'You are an educational video director. Create a storyboard for a video about "{topic}" for {audience}.\n'
        f'Educational goal: {details}\n'
        f'{video_context}\n\n'
        f'Generate ONE scene per key point. Aim for 6-8 scenes total.\n'
        f'Each scene corresponds to ONE spoken sentence the narrator says.\n\n'
        f'Each scene MUST have these exact keys:\n'
        f'- "sentence": The exact spoken sentence shown on screen as a heading (15-25 words, educational, clear)\n'
        f'- "explanation": 1-2 sentences of deeper elaboration shown as body text below the heading (25-40 words)\n'
        f'- "visual": An object with:\n'
        f'    - "type": one of "code", "stack", "list", "stat", "quote"\n'
        f'    - For "code": add "language" (e.g. "python") and "code" (short code snippet, max 5 lines)\n'
        f'    - For "stack": add "label" (string) and "items" (array of 3-5 strings, last = top of stack)\n'
        f'    - For "list": add "title" (string) and "items" (array of 3-4 short strings)\n'
        f'    - For "stat": add "value" (a number or short string) and "label" (description)\n'
        f'    - For "quote": add "text" (the quote) and optional "source"\n\n'
        f'Choose the visual type that best matches the sentence content:\n'
        f'- Use "code" for programming examples\n'
        f'- Use "stack" for call/memory stack concepts\n'
        f'- Use "list" for multiple points or comparisons\n'
        f'- Use "stat" for key numbers, definitions, or formulas\n'
        f'- Use "quote" for analogies or memorable sayings\n\n'
        f'Output ONLY valid JSON array — no markdown, no extra text:\n'
        f'[{{"sentence":"Each recursive call pushes a new frame onto the call stack in memory.",'
        f'"explanation":"This frame holds the local variables and return address for that specific invocation of the function.",'
        f'"visual":{{"type":"stack","label":"Call Stack","items":["factorial(1) — base case","factorial(2)","factorial(3)","factorial(4) — first call"]}}}},...]'
    )
    video_json_str = extract_json(generate_text(video_prompt, max_new_tokens=1500))
    print("Video storyboard generated.")
    try:
        video_data = json.loads(video_json_str)
        # Normalize: handle both new format and legacy formats
        normalized = []
        for scene in video_data:
            if "sentence" in scene:
                # New per-sentence format — use as-is
                normalized.append(scene)
            elif "sentences" in scene or "narration" in scene or "text" in scene:
                # Legacy multi-sentence format — explode into individual scenes
                sentences = scene.get("sentences") or split_into_sentences(scene.get("narration") or scene.get("text", ""))
                for s in sentences:
                    normalized.append({
                        "sentence": s,
                        "explanation": "",
                        "visual": {"type": "list", "title": scene.get("title", topic), "items": [s[:90]] if s else [topic]},
                    })
        video_data = normalized if normalized else video_data
    except json.JSONDecodeError:
        print("Failed to parse Video JSON. Building scenes from podcast sentences.")
        all_sentences = split_into_sentences(podcast_script)
        video_data = [
            {
                "sentence": s,
                "explanation": "",
                "visual": {"type": "list", "title": topic, "items": [s[:90]] if s else [topic]},
            }
            for s in all_sentences if s.strip()
        ]

    # 3. Render Artifacts
    import time
    timestamp = int(time.time())
    output_dir = os.path.abspath(f"outputs/{timestamp}")
    os.makedirs(output_dir, exist_ok=True)

    print(f"\nStep 3: Rendering Artifacts to {output_dir}...")

    pdf_path = os.path.join(output_dir, "output_presentation.pdf")
    try:
        generate_pdf(pdf_data, pdf_path)
    except Exception as e:
        print(f"PDF Gen failed: {e}")

    wav_path = os.path.join(output_dir, "output_podcast.wav")
    try:
        generate_podcast(podcast_script, wav_path)
    except Exception as e:
        print(f"Podcast Gen failed: {e}")

    # Extract theming (support old simple schema or use defaults)
    theme = data.get("theme", {
        "background_color": "#0f172a",
        "text_color": "#f1f5f9",
        "accent_color": "#38bdf8",
        "font_family": "Arial",
        "animation_style": "fade"
    })
    layout = data.get("layout", {"resolution": "1920x1080", "fps": 30})
    accent = theme.get("accent_color", "#38bdf8")

    # ── Generate images for each scene and copy to remotion public dir ────────
    remotion_public = os.path.abspath(os.path.join("remotion_app", "public"))
    os.makedirs(remotion_public, exist_ok=True)

    from image_generator import generate_scene_image
    import shutil

    print(f"Generating scene images...")
    for i, scene in enumerate(video_data):
        visual_data = scene.get("visual")

        # If LLM failed to produce a visual, create a default list visual
        # using the sentence as the title and topic as fallback content
        if not visual_data or not visual_data.get("type"):
            sentence = scene.get("sentence", topic)
            visual_data = {
                "type": "list",
                "title": topic,
                "items": [sentence[:80]] if sentence else [topic]
            }
            scene["visual"] = visual_data

        img_filename = generate_scene_image(visual_data, remotion_public, accent)
        scene["image_path"] = img_filename  # None if generation failed
        print(f"  Scene {i+1}/{len(video_data)}: image={'✓ ' + img_filename if img_filename else '✗ failed'}")

    try:
        generate_video(video_data, wav_path, output_dir, theme, layout)
    except Exception as e:
        print(f"Video Gen failed: {e}")
        import traceback
        traceback.print_exc()

    print(f"\n--- ALL TASKS COMPLETED SUCCESSFULLY ---")
    print(f"Artifacts generated inside '{output_dir}'")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python main.py <input.json>")
    else:
        main(sys.argv[1])

