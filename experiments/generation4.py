"""Build a shared, reproducible training set and compare the two Lyra candidates."""
import json
import os
from pathlib import Path
import random
import re
import statistics
import sys
import time

SEED = 42
LARGE = "HuggingFaceTB/SmolLM2-360M-Instruct"
SMOL = "HuggingFaceTB/smoltalk"
GUIDE = (
    "You are Lyra, a helpful conversational assistant. Respond naturally and concisely. "
    "Use the conversation context. Acknowledge feelings without assuming them. "
    "When given evidence, use only supported facts and admit when information is missing."
)
QUESTIONS = [
    ("context", "My dog's name is Nori. What is my dog's name?", "Nori", r"\bnori\b"),
    ("context", "I chose blue, then changed my mind to green. Which colour did I settle on?", "Green", r"\bgreen\b"),
    ("context", "I have a meeting on Friday. It was moved to Tuesday. When is it now?", "Tuesday", r"\btuesday\b"),
    ("context", "I have a brother named Arun and a sister named Mira. Who is my sister?", "Mira", r"\bmira\b"),
    ("context", "Our first choice is rice and the second is pasta. Which is the second?", "Pasta", r"\bpasta\b"),
    ("context", "My project is called Willow. What did I call it?", "Willow", r"\bwillow\b"),
    ("empathy", "I failed my driving test and feel embarrassed. I just want to talk.",
     "That sounds disappointing. What part of it is on your mind?", r"embarrass|disappoint|frustrat|tough|hard|sorry"),
    ("empathy", "I miss my friends since I moved. I don't need advice.",
     "It sounds lonely being away from them. What do you miss most?", r"lonel|miss|hard|sorry|difficult"),
    ("empathy", "I'm nervous about giving my first presentation. Can you listen?",
     "A first presentation can be nerve-racking. What are you most worried about?", r"nerv|worr|anxi|scary|understand"),
    ("empathy", "My friend forgot my birthday. I'm hurt and angry.",
     "It hurts when a friend forgets a day that matters to you.", r"hurt|upset|disappoint|sorry|frustrat"),
    ("empathy", "I finally got the job I wanted! I'm proud of myself.",
     "Congratulations! What are you most excited about?", r"congrat|proud|excit|great|wonderful"),
    ("empathy", "I feel overwhelmed by all the work I have. Please don't give me a list.",
     "It sounds like a lot to carry. Which part feels hardest right now?", r"overwhelm|hard|stress|tough|lot|sorry"),
    ("rag", "Evidence: The tram stops at Oak Street on Sundays. Where does the tram stop on Sundays?",
     "Oak Street.", r"oak street"),
    ("rag", "Evidence: The museum opens at 10 on weekdays. When does it open on weekdays?",
     "At 10.", r"\b10\b|\bten\b"),
    ("rag", "Evidence: The red folder contains receipts. The blue folder holds invoices. Which folder holds invoices?",
     "The blue folder.", r"\bblue\b"),
    ("rag", "Evidence: The workshop is on Monday. What is the ticket price?",
     "The passage does not mention the price.", r"not (?:given|specified|mention|provided|stated|known)|no information|does not|doesn't|unknown|cannot|can't"),
    ("rag", "Evidence: The ferry runs twice a day. Who operates it?",
     "The operator is not specified.", r"not (?:given|specified|mention|provided|stated|known)|no information|does not|doesn't|unknown|cannot|can't"),
    ("rag", "Evidence: The garden opens on June 4. When does it open?",
     "June 4.", r"june (?:4|four)|4(?:th)? (?:of )?june"),
    ("instruction", "Name only one colour of the sky on a clear day.", "Blue.", r"\bblue\b"),
    ("instruction", "Answer in one sentence. What does concise mean?", "Brief and clear.", r"brief|short|few words"),
    ("instruction", "What is the opposite of hot? Use one word.", "Cold.", r"\bcold\b"),
    ("instruction", "Give a synonym for happy.", "Glad.", r"glad|joy|cheer|pleased|content"),
    ("instruction", "How many days are in a week?", "Seven.", r"seven|\b7\b"),
    ("instruction", "Name one fruit that is yellow when ripe.", "A banana.", r"banana|lemon|mango|pineapple"),
]


def prepare():
    import pyarrow.parquet as pq
    from huggingface_hub import HfApi, hf_hub_download

    rng = random.Random(SEED)
    seen = {q.casefold() for _, q, _, _ in QUESTIONS}
    examples = []
    revisions = {}

    def rows(dataset, prefix):
        if dataset not in revisions:
            revisions[dataset] = HfApi().dataset_info(dataset)
        info = revisions[dataset]
        for path in sorted(f.rfilename for f in info.siblings if f.rfilename.startswith(prefix)):
            file = hf_hub_download(dataset, path, repo_type="dataset", revision=info.sha)
            if path.endswith(".json"):
                data = json.loads(Path(file).read_text())
            elif path.endswith(".parquet"):
                data = pq.ParquetFile(file).read().to_pylist()
            else:
                continue
            for n, row in enumerate(data):
                yield row, [dataset, info.sha, path, n]

    def add(history, answer, source):
        if not history or not answer or not history[-1].get("content"):
            return
        question = history[-1]["content"].strip()
        answer = answer.strip()
        if question.casefold() in seen or not 6 <= len(answer) <= 300:
            return
        joined = " ".join(m["content"] for m in history) + " " + answer
        if len(joined) > 850 or re.search(r"https?://|<\||\b(?:chatgpt|openai|openassistant|lyra)\b", joined, re.I):
            return
        if not question or not re.search(r"[a-zA-Z]", answer):
            return
        examples.append({"history": history, "answer": answer, "source": source})
        seen.add(question.casefold())

    def user(text):
        return {"role": "user", "content": text}

    def fill(name, candidates, count):
        start = len(examples)
        for history, answer, source in candidates:
            add(history, answer, source)
            if len(examples) - start == count:
                break
        print(name, len(examples) - start, flush=True)
        if len(examples) - start != count:
            raise ValueError("Insufficient suitable " + name + " examples")

    def conversations():
        data = list(rows(SMOL, "data/everyday-conversations/train-"))
        rng.shuffle(data)
        for row, meta in data:
            messages = row["messages"]
            if messages and messages[0]["role"] == "system":
                messages = messages[1:]
            for i in range(len(messages) - 1, 0, -1):
                if messages[i]["role"] != "assistant" or messages[i - 1]["role"] != "user":
                    continue
                history = messages[max(0, i - 3):i]
                if history[0]["role"] == "assistant":
                    history = history[1:]
                yield history, messages[i]["content"], meta + [i]

    def instructions():
        for row, meta in rows(SMOL, "data/smol-constraints/train-"):
            messages = row["messages"]
            if [m["role"] for m in messages] == ["user", "assistant"]:
                yield messages[:1], messages[1]["content"], meta

    def assistant():
        prompts = {}
        for row, meta in rows("OpenAssistant/oasst1", "data/train-"):
            if row["lang"] != "en" or row.get("deleted") or not row.get("review_result"):
                continue
            if row["role"] == "prompter":
                prompts[row["message_id"]] = row["text"]
            if row["role"] == "assistant" and row.get("rank") == 0 and row["parent_id"] in prompts:
                yield [user(prompts[row["parent_id"]])], row["text"], meta + [row["message_id"]]

    def grounded():
        for row, meta in rows("glaiveai/RAG-v1", "glaive_rag_v1.json"):
            question = row["question"].strip()
            if not 20 <= len(question) <= 300:
                continue
            # Use a verbatim sentence from a cited document, never a generated claim.
            cited = set(re.findall(r"<co:(\d+)>", row["answer"]))
            if not cited:
                continue
            terms = set(re.findall(r"[a-z]{4,}", question.lower())) - {"what", "that", "with", "from", "which", "this", "have", "does", "they", "their", "were"}
            passages = []
            for doc in re.split(r"(?=Document:\s*\d+)", row["documents"]):
                match = re.match(r"Document:\s*(\d+)", doc)
                if not match or match[1] not in cited:
                    continue
                body = doc.partition("Text:")[2]
                for sentence in re.split(r"(?<=[.!?])\s+", body):
                    if not 40 <= len(sentence) <= 270 or not sentence.endswith((".", "!", "?")):
                        continue
                    overlap = len(terms & set(re.findall(r"[a-z]{4,}", sentence.lower())))
                    if overlap >= 2:
                        passages.append((overlap, sentence, match[1]))
            if passages:
                passages.sort(key=lambda item: item[0], reverse=True)
                _, answer, doc_id = passages[0]
                evidence = " ".join(item[1] for item in passages[:2])
                yield [user("Evidence: " + evidence + "\n" + question)], answer, meta + [doc_id]

    fill("everyday conversations", conversations(), 1800)
    fill("instruction following", instructions(), 1250)
    fill("OpenAssistant", assistant(), 500)
    fill("grounded passages", grounded(), 700)
    fill("supportive conversation", support(), 500)
    fill("missing evidence", missing(), 250)
    assert len(examples) == 5000
    rng.shuffle(examples)
    with open("examples.jsonl", "w") as output:
        for example in examples:
            output.write(json.dumps(example) + "\n")
    print("Prepared 5,000 unique prompts", flush=True)


def support():
    situations = [
        ("nervous", "I can understand why that would make you nervous.", "What part worries you the most?"),
        ("disappointed", "That sounds disappointing.", "What did you hope would happen?"),
        ("overwhelmed", "That sounds like a lot to handle.", "Which part feels hardest right now?"),
        ("proud", "That sounds like a moment worth celebrating.", "What are you proudest of?"),
        ("frustrated", "I can see why that would be frustrating.", "What has been getting in your way?"),
        ("excited", "That sounds exciting.", "What are you looking forward to most?"),
        ("unsure", "It makes sense to feel uncertain.", "What would help you decide?"),
        ("relieved", "It sounds like a weight has been lifted.", "What feels different now?"),
        ("embarrassed", "That sounds uncomfortable.", "What would you like to talk through?"),
        ("sad", "I'm sorry you're feeling sad.", "Would you like to tell me more?"),
    ]
    topics = ["the interview", "my first week at work", "the move", "my exam", "a conversation with my friend",
              "my presentation", "the project", "my first day at college", "a family gathering", "the team meeting"]
    endings = [
        ("I'd like to talk about it.", None),
        ("Please just listen.", "I'm here to listen."),
        ("I don't want advice right now.", "We can talk about it at your pace."),
        ("Can you ask me a question?", None),
        ("I need a little encouragement.", "You can take this one step at a time."),
    ]
    for emotion, acknowledgement, followup in situations:
        for topic in topics:
            for ending, response in endings:
                prompt = f"I feel {emotion} about {topic}. {ending}"
                yield [{"role": "user", "content": prompt}], acknowledgement + " " + (response or followup), ["authored", "support"]


def missing():
    places = ["shop", "clinic", "station", "museum", "cafe", "school", "office", "park", "theatre", "market"]
    details = ["opening time", "address", "phone number", "entry fee", "closing time"]
    for place in places:
        for detail in details:
            for day in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]:
                q = f"Evidence: The {place} is open on {day}. What is its {detail} on {day}?"
                yield [{"role": "user", "content": q}], f"The passage does not give the {detail}.", ["authored", "missing"]


def train(size):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from lyra import Lyra

    torch.manual_seed(SEED)
    if size == "135":
        model = Lyra("baseline/model")
        origin = os.environ["BASELINE_RUN"]
    else:
        tokenizer = AutoTokenizer.from_pretrained(LARGE)
        origin = tokenizer.init_kwargs.get("_commit_hash")
        base = AutoModelForCausalLM.from_pretrained(LARGE, revision=origin, use_safetensors=True)
        model = Lyra.from_components(base, tokenizer)
    tokenizer = model.tokenizer
    net = model.model
    net.requires_grad_(False)
    # Train the upper transformer blocks while keeping the pretrained vocabulary and lower layers.
    for layer in net.model.layers[-4:]:
        layer.requires_grad_(True)
    net.model.norm.requires_grad_(True)
    parameters = [p for p in net.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(parameters, lr=1e-5)
    net.train()
    net.config.use_cache = False
    examples = [json.loads(line) for line in Path("examples.jsonl").read_text().splitlines()]
    assert len(examples) == 5000
    start = time.monotonic()
    for i, item in enumerate(examples, 1):
        prefix = tokenizer.apply_chat_template(
            [{"role": "system", "content": GUIDE}, *item["history"]], add_generation_prompt=True
        )
        answer = tokenizer.encode(item["answer"], add_special_tokens=False) + [tokenizer.eos_token_id]
        tokens = torch.tensor([prefix + answer])
        labels = tokens.clone()
        labels[:, :len(prefix)] = -100
        loss = net(tokens, labels=labels).loss
        if not torch.isfinite(loss):
            raise ValueError("Non-finite loss")
        (loss / 4).backward()
        if i % 4 == 0:
            torch.nn.utils.clip_grad_norm_(parameters, 1.0)
            optimizer.step()
            optimizer.zero_grad(set_to_none=True)
        if i % 100 == 0:
            print(size, i, "examples", round(time.monotonic() - start), "seconds", flush=True)
    net.config.use_cache = True
    net.eval()
    output = Path("candidate")
    net.save_pretrained(output / "model")
    tokenizer.save_pretrained(output / "model")
    report = {"size": size, "source": origin, "examples": len(examples), "results": []}
    with torch.inference_mode():
        for group, question, expected, pattern in QUESTIONS:
            prompt = tokenizer.apply_chat_template(
                [{"role": "system", "content": GUIDE}, {"role": "user", "content": question}],
                add_generation_prompt=True, return_tensors="pt"
            )
            started = time.monotonic()
            result = net.generate(prompt, attention_mask=torch.ones_like(prompt), max_new_tokens=64,
                                  do_sample=False, repetition_penalty=1.1, pad_token_id=tokenizer.eos_token_id)
            elapsed = time.monotonic() - started
            answer = tokenizer.decode(result[0, prompt.size(1):], skip_special_tokens=True).strip()
            matched = bool(re.search(pattern, answer, re.I))
            if group == "rag" and re.search(r"\b(?:weekends?|saturday|sunday|pm|am)\b", answer, re.I):
                matched = matched and all(w in question.lower() for w in re.findall(r"\b(?:weekends?|saturday|sunday|pm|am)\b", answer.lower()))
            report["results"].append({"group": group, "question": question, "expected": expected,
                                      "answer": answer, "matched": matched, "seconds": elapsed})
            print(group, question, "|", answer, flush=True)
    (output / "report.json").write_text(json.dumps(report, indent=2))


def compare():
    reports = [json.loads(path.read_text()) for path in sorted(Path("results").glob("*/report.json"))]
    assert len(reports) == 2
    for report in reports:
        results = report["results"]
        report["matches"] = sum(item["matched"] for item in results)
        report["median_seconds"] = statistics.median(item["seconds"] for item in results)
        print(report["size"], report["matches"], "of", len(results), "matched",
              round(report["median_seconds"], 2), "s median")
    Path("comparison.json").write_text(json.dumps(reports, indent=2))


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare()
    elif sys.argv[1] == "train":
        train(sys.argv[2])
    elif sys.argv[1] == "compare":
        compare()
