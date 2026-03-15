import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

class LLMEngine:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LLMEngine, cls).__new__(cls)
            cls._instance.model = None
            cls._instance.tokenizer = None
            cls._instance.device = "cuda" if torch.cuda.is_available() else "cpu"
        return cls._instance

    def init_llm(self, model_id="Qwen/Qwen2.5-0.5B-Instruct"):
        """Initializes the LLM and Tokenizer."""
        if self.model is not None:
            return

        print(f"Loading LLM {model_id} on {self.device}...")
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        # Using float16 if cuda is available for faster generation & lower memory
        torch_dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id,
            device_map="auto" if self.device == "cuda" else None,
            torch_dtype=torch_dtype,
        )
        if self.device == "cpu":
            self.model.to("cpu")
        print("LLM Initialized Successfully.")

    def generate_text(self, prompt, max_new_tokens=1500, temperature=0.7):
        """Generates text from the initialized LLM."""
        if self.model is None or self.tokenizer is None:
            raise RuntimeError("LLM not initialized. Call init_llm() first.")
        
        messages = [
            {"role": "system", "content": "You are a helpful and concise AI assistant that follows instructions perfectly."},
            {"role": "user", "content": prompt}
        ]
        
        text = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        
        model_inputs = self.tokenizer([text], return_tensors="pt").to(self.device)
        
        generated_ids = self.model.generate(
            **model_inputs,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            do_sample=True,
            pad_token_id=self.tokenizer.eos_token_id
        )
        
        generated_ids = [
            output_ids[len(input_ids):] for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
        ]
        
        response = self.tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]
        return response.strip()

# Global singleton instance
engine = LLMEngine()

def init_llm():
    engine.init_llm()

def generate_text(prompt, max_new_tokens=1500, temperature=0.7):
    return engine.generate_text(prompt, max_new_tokens, temperature)

if __name__ == "__main__":
    init_llm()
    print(generate_text("Explain the significance of the ARPANET in one short paragraph."))
