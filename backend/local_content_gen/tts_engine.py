import torch
import torchaudio
import os

class TTSEngine:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(TTSEngine, cls).__new__(cls)
            cls._instance.model = None
            cls._instance.device = "cuda" if torch.cuda.is_available() else "cpu"
            cls._instance.sample_rate = 24000
            cls._instance.speaker = 'en_2' # Default English speaker
        return cls._instance

    def init_tts(self):
        """Initializes the Silero TTS model."""
        if self.model is not None:
            return
            
        print(f"Loading Silero TTS on {self.device}...")
        
        # We download and load the v4 model from PyTorch Hub
        local_file = 'model.pt'
        if not os.path.isfile(local_file):
            torch.hub.download_url_to_file('https://models.silero.ai/models/tts/en/v3_en.pt', local_file)  

        self.model = torch.package.PackageImporter(local_file).load_pickle("tts_models", "model")
        self.model.to(self.device)
        print("TTS Initialized Successfully.")

    def generate_audio(self, text, output_path="output.wav"):
        """Generates audio from text and saves it to output_path."""
        if self.model is None:
            raise RuntimeError("TTS not initialized. Call init_tts() first.")
            
        print(f"Generating audio for text (length {len(text)})...")
        # Split text into chunks if it's too long (Silero has a ~1000 char limit per chunk typically)
        # Using a simple sentence splitter for demonstration
        import re
        sentences = re.split(r'(?<=[.!?]) +', text.replace('\n', ' '))
        
        audio_tensors = []
        for sentence in sentences:
            if not sentence.strip():
                continue
            # Chunking to avoid memory issues and limits
            try:
                audio = self.model.apply_tts(text=sentence,
                                             speaker=self.speaker,
                                             sample_rate=self.sample_rate)
                audio_tensors.append(audio)
            except Exception as e:
                print(f"Error generating TTS for sentence: '{sentence}'. Skipping. Error: {e}")
                
        if not audio_tensors:
            raise ValueError("No audio generated.")
            
        merged_audio = torch.cat(audio_tensors)
        
        # Save audio using soundfile to avoid TorchCodec errors
        import soundfile as sf
        # soundfile expects [frames, channels], torch outputs [channels, frames]
        merged_audio_np = merged_audio.cpu().numpy().T
        sf.write(output_path, merged_audio_np, self.sample_rate)
        print(f"Audio saved to {output_path}")
        return output_path

# Global singleton
engine = TTSEngine()

def init_tts():
    engine.init_tts()

def generate_audio(text, output_path):
    return engine.generate_audio(text, output_path)

if __name__ == "__main__":
    init_tts()
    generate_audio("Hello, this is a test of the fully offline local text to speech engine.", "test_audio.wav")
