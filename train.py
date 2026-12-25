import csv
import json
import os
import random
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from lyra import BASE, Lyra, prompt
from chat import SYSTEM, generate


def read_examples(split):
    with open(f"data/{split}.tsv", encoding="utf-8") as source:
        return list(csv.reader(source, delimiter="\t"))


def encode(tokenizer, row):
    issue, summary, step = row
    prefix = tokenizer.encode(prompt(tokenizer, issue), add_special_tokens=False)
    answer = tokenizer.encode(f"Summary: {summary}\nNext step: {step}",
                              add_special_tokens=False)
    return labeled_tokens(tokenizer, prefix, answer)


def labeled_tokens(tokenizer, prefix, answer):
    tokens = prefix + answer + [tokenizer.eos_token_id]
    inputs = torch.tensor([tokens])
    labels = inputs.clone()
    labels[:, :len(prefix)] = -100
    return {"input_ids": inputs, "labels": labels}


@torch.inference_mode()
def evaluate(assistant, examples):
    assistant.model.eval()
    results = []
    for row in examples:
        loss = assistant.model(**encode(assistant.tokenizer, row)).loss.item()
        response = assistant.summarize(row[0])
        lines = response.splitlines()
        formatted = (len(lines) == 2 and lines[0].startswith("Summary: ")
                     and lines[1].startswith("Next step: "))
        results.append({"issue": row[0], "reference": row[1:], "response": response,
                        "loss": loss, "format_ok": formatted})
    return {
        "mean_loss": sum(item["loss"] for item in results) / len(results),
        "formatted": sum(item["format_ok"] for item in results),
        "examples": results,
    }


def conversations(split):
    with open(f"data/context-{split}.txt", encoding="utf-8") as source:
        for line in source:
            first, reply, followup, expected = line.strip().split("|")
            history = [
                {"role": "user", "content": first},
                {"role": "assistant", "content": reply},
                {"role": "user", "content": followup},
            ]
            yield history, expected


def encode_chat(tokenizer, history, expected):
    prefix = tokenizer.apply_chat_template(
        [{"role": "system", "content": SYSTEM}, *history], add_generation_prompt=True
    )
    answer = tokenizer.encode(expected, add_special_tokens=False)
    return labeled_tokens(tokenizer, prefix, answer)


@torch.inference_mode()
def evaluate_chat(assistant, cases):
    assistant.model.eval()
    results = []
    for history, expected in cases:
        actual = generate(assistant, history)
        loss = assistant.model(**encode_chat(assistant.tokenizer, history, expected)).loss.item()
        results.append({"history": history, "expected": expected, "actual": actual, "loss": loss})
        print(f"Context check: {history[-1]['content']} | {actual}", flush=True)
    return {"mean_loss": sum(item["loss"] for item in results) / len(results), "examples": results}


def main():
    torch.manual_seed(42)
    rng = random.Random(42)
    output = Path("output")
    output.mkdir(exist_ok=True)
    model_path = output / "model"
    tokenizer = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForCausalLM.from_pretrained(
        BASE, use_safetensors=True, revision=tokenizer.init_kwargs.get("_commit_hash"))
    examples = read_examples("train")
    held_out = read_examples("eval")
    if {row[0] for row in examples} & {row[0] for row in held_out}:
        raise ValueError("Training and evaluation issues overlap")
    assistant = Lyra.from_components(model, tokenizer)
    baseline = evaluate(assistant, held_out)
    del assistant
    model.train()
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)
    for epoch in range(3):
        rng.shuffle(examples)
        for row in examples:
            optimizer.zero_grad(set_to_none=True)
            loss = model(**encode(tokenizer, row)).loss
            if not torch.isfinite(loss):
                raise ValueError("Non-finite training loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        print(f"Finished epoch {epoch + 1}", flush=True)
    cases = list(conversations("eval"))
    dialogue = list(conversations("train"))
    assistant = Lyra.from_components(model, tokenizer)
    before = evaluate_chat(assistant, cases)
    model.train()
    for epoch in range(2):
        rng.shuffle(dialogue)
        for history, expected in dialogue:
            optimizer.zero_grad(set_to_none=True)
            loss = model(**encode_chat(tokenizer, history, expected)).loss
            if not torch.isfinite(loss):
                raise ValueError("Non-finite dialogue loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        print(f"Finished dialogue epoch {epoch + 1}", flush=True)
    del assistant
    revision = model.config._commit_hash
    model.save_pretrained(model_path)
    tokenizer.save_pretrained(model_path)
    del optimizer, model
    lyra = Lyra(model_path)
    trained = evaluate(lyra, held_out)
    report = {"base": BASE, "revision": revision, "training_examples": len(examples),
              "baseline": baseline, "lyra": trained}
    after = evaluate_chat(lyra, cases)
    report["context"] = {"before": before, "after": after, "training_examples": len(dialogue)}
    issue = os.environ.get("ISSUE", "").strip()
    if issue:
        report["custom_response"] = lyra.summarize(issue)
    (output / "evaluation.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    summary = f"""## Lyra v1

| Model | Mean held-out loss | Correct format |
| --- | ---: | ---: |
| Base | {baseline['mean_loss']:.3f} | {baseline['formatted']}/{len(held_out)} |
| Lyra | {trained['mean_loss']:.3f} | {trained['formatted']}/{len(held_out)} |

## Follow-up questions

Mean loss on {len(cases)} unseen conversations changed from {before['mean_loss']:.3f} to {after['mean_loss']:.3f} after dialogue training.

Lower loss indicates a better fit to the reference answers. Review the generated text in evaluation.json for accuracy.
"""
    print(summary)
    print(json.dumps({"baseline": baseline, "lyra": trained}, ensure_ascii=False))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as target:
            target.write(summary)


if __name__ == "__main__":
    main()
