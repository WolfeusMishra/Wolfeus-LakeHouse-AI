import argparse
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = "HuggingFaceTB/SmolLM2-135M-Instruct"


def prompt(tokenizer, issue):
    if not issue.strip():
        raise ValueError("Issue text is required")
    messages = [
        {"role": "system", "content": (
            "You are Lyra. Summarize the issue and suggest one concrete next step. "
            "Use exactly two lines: Summary: ... and Next step: ..."
        )},
        {"role": "user", "content": issue.strip()},
    ]
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


class Lyra:
    def __init__(self, model_dir):
        path = Path(model_dir)
        if not path.is_dir():
            raise FileNotFoundError(path)
        self.tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        self.model = AutoModelForCausalLM.from_pretrained(path, local_files_only=True).eval()

    @classmethod
    def from_components(cls, model, tokenizer):
        instance = cls.__new__(cls)
        instance.model = model.eval()
        instance.tokenizer = tokenizer
        return instance

    @torch.inference_mode()
    def summarize(self, issue):
        inputs = self.tokenizer(prompt(self.tokenizer, issue), return_tensors="pt",
                                add_special_tokens=False)
        length = inputs.input_ids.shape[1]
        if length + 80 > self.model.config.max_position_embeddings:
            raise ValueError("Issue exceeds the model context window")
        output = self.model.generate(**inputs, max_new_tokens=80, do_sample=False,
                                     pad_token_id=self.tokenizer.eos_token_id)
        return self.tokenizer.decode(output[0, length:], skip_special_tokens=True).strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model_dir")
    parser.add_argument("issue")
    args = parser.parse_args()
    print(Lyra(args.model_dir).summarize(args.issue))


if __name__ == "__main__":
    main()
