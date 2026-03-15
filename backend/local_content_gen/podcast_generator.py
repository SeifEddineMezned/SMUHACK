import sys
import os
from tts_engine import generate_audio

def generate_podcast(script_text, output_path="podcast.wav"):
    """
    Takes a generated podcast script and converts it into a continuous audio file.
    """
    print(f"Generating podcast audio at {output_path}...")
    try:
        final_path = generate_audio(script_text, output_path)
        print(f"Podcast successfully saved to {final_path}")
        return final_path
    except Exception as e:
        print(f"Error generating podcast: {e}")
        return None

if __name__ == "__main__":
    sample_script = "Welcome to our podcast! Today we are discussing the fascinating world of offline Artificial Intelligence. It is amazing what small language models can accomplish on consumer hardware without an API key."
    generate_podcast(sample_script, "test_podcast.wav")
