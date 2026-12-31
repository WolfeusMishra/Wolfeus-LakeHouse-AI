"""One bounded comparison against the saved Lyra checkpoint."""
import json
import os
from pathlib import Path
import random
import re

import pyarrow.parquet as pq
import torch
from huggingface_hub import HfApi, hf_hub_download

from arithmetic import calculate
from chat import generate
from lyra import Lyra
from train import conversations, encode_chat
from vocabulary import WORDS, define


SOURCES = {
    "OpenAssistant/oasst1": "data/train-",
    "HuggingFaceTB/smoltalk": "data/smol-constraints/train-",
    "glaiveai/RAG-v1": "glaive_rag_v1.json",
}
RNG = random.Random(42)


def rows(dataset, prefix):
    info = HfApi().dataset_info(dataset)
    if prefix.endswith(".json"):
        path = hf_hub_download(dataset, prefix, repo_type="dataset", revision=info.sha)
        with open(path, encoding="utf-8") as source:
            for index, row in enumerate(json.load(source)):
                yield row, {"source": dataset, "revision": info.sha, "file": prefix, "row": index}
        return
    paths = sorted(item.rfilename for item in info.siblings
                   if item.rfilename.startswith(prefix) and item.rfilename.endswith(".parquet"))
    if not paths:
        raise ValueError(f"No matching training files in {dataset}")
    for path in paths:
        file = hf_hub_download(dataset, path, repo_type="dataset", revision=info.sha)
        index = 0
        for batch in pq.ParquetFile(file).iter_batches(batch_size=256):
            for row in batch.to_pylist():
                yield row, {"source": dataset, "revision": info.sha, "file": path, "row": index}
                index += 1


def pairs(dataset, prefix):
    prompts = {}
    for row, meta in rows(dataset, prefix):
        if dataset.startswith("OpenAssistant"):
            if row["lang"] != "en" or row.get("deleted") or not row.get("review_result"):
                continue
            if row["role"] == "prompter" and not row["parent_id"]:
                prompts[row["message_id"]] = row["text"]
            if row["role"] != "assistant" or row.get("rank") != 0:
                continue
            question = prompts.get(row["parent_id"])
            if not question:
                continue
            meta["id"] = row["message_id"]
            answer = row["text"]
        elif dataset.startswith("HuggingFaceTB"):
            messages = row["messages"]
            if [m["role"] for m in messages] != ["user", "assistant"]:
                continue
            question, answer = (m["content"] for m in messages)
        else:
            if row["answer_mode"].lower() != "grounded":
                continue
            match = re.fullmatch(r"Cited Documents: *0\s+Answer:\s*(.*)", row["answer"], re.S)
            if not match or re.search(r"<co:(?!0>)", match[1]):
                continue
            answer = re.sub(r"</?co:0>", "", match[1])
            evidence = row["documents"].split("Document:1")[0].strip()
            if len(evidence) > 1000 or not evidence:
                continue
            question = "Use only this passage to answer. " + evidence + "\n" + row["question"]
        if not question or not answer:
            continue
        question, answer = question.strip(), answer.strip()
        if len(question) > 1300 or not 12 <= len(answer) <= 380 or answer[-1] not in ".!?":
            continue
        if re.search(r"https?://|<\||\b(?:openassistant|chatgpt|openai|lyra)\b", question + answer, re.I):
            continue
        yield question, answer, meta


def examples(tokenizer, held_out):
    selected = []
    seen = {h[-1]["content"].casefold() for h, _ in held_out}
    for dataset, prefix in SOURCES.items():
        count = 0
        for question, answer, meta in pairs(dataset, prefix):
            if question.casefold() in seen or len(tokenizer.encode(answer)) > 110:
                continue
            selected.append((question, answer, meta))
            seen.add(question.casefold())
            count += 1
            if count == 24:
                break
        print(dataset, count, flush=True)
        if count != 24:
            raise ValueError(f"Only {count} suitable examples from {dataset}")
    for i, word in enumerate(list(WORDS)[:24]):
        question = f"What does {word} mean?"
        selected.append((question, define(question), {"source": "vocabulary", "id": word}))
    for i in range(24):
        a, b = i + 12, i % 7 + 3
        question = [f"What is {a} times {b}?", f"What is {a} plus {b}?",
                    f"What is {a} minus {b}?", f"What is {a*b} divided by {b}?"][i % 4]
        selected.append((question, calculate(question), {"source": "arithmetic", "id": i}))
    assert len(selected) == 120
    return selected


def cases():
    tests = list(conversations("eval"))
    def add(question, answer):
        tests.append(([{"role": "user", "content": question}], answer))
    for q in ("What is ten times ten?", "How much is 17 times 8?", "What is 25 percent of 80?",
              "What is 6 plus 3 times 5?"):
        add(q, calculate(q))
    for word in list(WORDS)[24:]:
        q = f"What does {word} mean?"
        add(q, define(q))
    first = "What are the steps involved in development of a software?"
    steps = "Gather requirements, design the solution, implement it, test it, deploy it and maintain it."
    add(first, steps)
    tests.append(([{"role": "user", "content": first}, {"role": "assistant", "content": steps},
                   {"role": "user", "content": "i want to understand the steps involved in development of an AI model"}],
                  "Define the objective, prepare and split data, select a model, train and tune it, evaluate on held-out data, deploy and monitor. Retrain when performance declines."))
    add("Use only this passage. The library opens at nine on weekdays. When does it open?", "It opens at nine on weekdays.")
    return tests


@torch.inference_mode()
def evaluate(model, tests):
    model.model.eval()
    results = []
    for history, expected in tests:
        actual = generate(model, history)
        loss = model.model(**encode_chat(model.tokenizer, history, expected)).loss.item()
        results.append({"question": history[-1]["content"], "expected": expected,
                        "answer": actual, "loss": loss,
                        "complete": actual.endswith((".", "!", "?")),
                        "repeats": len(actual.splitlines()) != len(set(actual.splitlines()))})
        print(history[-1]["content"], "|", actual, flush=True)
    return {"mean_loss": sum(item["loss"] for item in results) / len(results), "results": results}


def main():
    torch.manual_seed(42)
    model = Lyra("baseline/model")
    tests = cases()
    training = examples(model.tokenizer, tests)
    report = {"baseline_run": os.environ["BASELINE_RUN"], "examples": [x[2] for x in training],
              "before": evaluate(model, tests)}
    RNG.shuffle(training)
    model.model.train()
    optimizer = torch.optim.AdamW(model.model.parameters(), lr=1e-5)
    for i, (question, answer, _) in enumerate(training):
        optimizer.zero_grad(set_to_none=True)
        batch = encode_chat(model.tokenizer, [{"role": "user", "content": question}], answer)
        loss = model.model(**batch).loss
        if not torch.isfinite(loss):
            raise ValueError("Invalid training loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.model.parameters(), 1.0)
        optimizer.step()
        if (i + 1) % 20 == 0:
            print("Trained", i + 1, flush=True)
    del optimizer
    report["after"] = evaluate(model, tests)
    for name in ("before", "after"):
        print(name, "mean loss", report[name]["mean_loss"], flush=True)
    output = Path("candidate")
    model.model.save_pretrained(output / "model")
    model.tokenizer.save_pretrained(output / "model")
    (output / "comparison.json").write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
