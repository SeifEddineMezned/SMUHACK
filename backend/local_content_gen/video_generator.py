import os
import json
import subprocess
import soundfile as sf
import shutil

def get_audio_duration(audio_path):
    """Returns the duration of the audio file in seconds, or a default if missing."""
    if not os.path.exists(audio_path):
        return 10.0 # Default if audio is somehow missing
    info = sf.info(audio_path)
    return info.frames / info.samplerate

def generate_video(storyboard, audio_path, output_dir, theme, layout):
    """
    Triggers the Remotion React app to compile the video.
    storyboard: [ {"title": "...", "text": "...", "durationInFrames": 150} ]
    """
    video_output_path = os.path.join(output_dir, "output_video.mp4")
    print(f"Generating video with Remotion at {video_output_path}...")
    
    # 1. We must calculate exact frames for the whole composition
    # The JSON from the LLM might just have generic ratios, let's normalize them 
    # to fit perfectly with the generated audio length
    total_audio_sec = get_audio_duration(audio_path)
    fps = layout.get("fps", 30)
    total_frames = int(total_audio_sec * fps)
    
    # If the LLM didn't give duration frames, divide equally
    if not storyboard:
         storyboard = [{"title": "Error", "text": "No slides generated"}]
         
    frames_per_slide = total_frames // len(storyboard)
    for slide in storyboard:
        if "durationInFrames" not in slide:
             slide["durationInFrames"] = frames_per_slide
             
    # Adjust last slide to soak up rounding errors
    current_total = sum(s["durationInFrames"] for s in storyboard)
    diff = total_frames - current_total
    if diff != 0 and len(storyboard) > 0:
         storyboard[-1]["durationInFrames"] += diff
         
    # Remotion requires assets in the public folder for staticFile() to work
    remotion_dir = os.path.abspath("remotion_app")
    public_dir = os.path.join(remotion_dir, "public")
    os.makedirs(public_dir, exist_ok=True)
    
    # Copy audio to the public folder
    import uuid
    safe_audio_name = f"audio_{uuid.uuid4().hex[:8]}.wav"
    safe_audio_path = os.path.join(public_dir, safe_audio_name)
    shutil.copy(audio_path, safe_audio_path)

    props = {
        "audioPath": safe_audio_name,
        "storyboard": storyboard,
        "theme": theme
    }
    
    # Write props to a temp file in the remotion folder
    props_path = os.path.join(remotion_dir, "props.json")
    with open(props_path, "w", encoding="utf-8") as f:
        json.dump(props, f)
        
    width, height = layout.get("resolution", "1920x1080").split("x")
    
    print(f"Total Video Frames: {total_frames} at {fps} FPS")
    
    # Ensure node is accessible
    cmd = [
        "npx", "remotion", "render", 
        "src/index.ts", "Main", 
        os.path.abspath(video_output_path),
        "--props=props.json",
        "--log=info"
    ]
    
    try:
        # Run inside the remotion app directory, shell=True is needed for npx on Windows
        result = subprocess.run(cmd, cwd=remotion_dir, check=True, capture_output=True, text=True, shell=True, encoding="utf-8")
        print(f"Video successfully compiled via Remotion!")
        return video_output_path
    except subprocess.CalledProcessError as e:
        print("Remotion compilation failed!")
        print("STDOUT:", e.stdout)
        print("STDERR:", e.stderr)
        return None
