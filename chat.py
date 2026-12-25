"""Private Lyra chat server for GitHub Codespaces."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import torch

from lyra import Lyra

PAGE = Path(__file__).with_name("chat.html").read_bytes()
SYSTEM = "You are Lyra, a helpful assistant. Answer the user's question directly and concisely."
MAX_TURNS = 6


@torch.inference_mode()
def reply(model, messages):
    if not isinstance(messages, list) or not messages or len(messages) % 2 == 0:
        raise ValueError("Send a question after each reply.")
    for index, message in enumerate(messages):
        role = "assistant" if index % 2 else "user"
        if not isinstance(message, dict) or message.get("role") != role:
            raise ValueError("Invalid conversation.")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip() or len(content) > 2000:
            raise ValueError("Messages must contain 1–2,000 characters.")
    history = messages[-(2 * MAX_TURNS - 1):]
    tokens = model.tokenizer.apply_chat_template(
        [{"role": "system", "content": SYSTEM}, *history],
        add_generation_prompt=True, return_tensors="pt"
    )
    length = tokens.shape[1]
    if length + 160 > model.model.config.max_position_embeddings:
        raise ValueError("Start a new chat or shorten your question.")
    output = model.model.generate(
        tokens, attention_mask=torch.ones_like(tokens), max_new_tokens=160,
        do_sample=False, repetition_penalty=1.1, pad_token_id=model.tokenizer.eos_token_id
    )
    answer = model.tokenizer.decode(output[0, length:], skip_special_tokens=True).strip()
    if not answer:
        raise ValueError("Lyra returned an empty reply. Try rephrasing your question.")
    return answer


class Chat(BaseHTTPRequestHandler):
    def send_body(self, status, body, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.send_body(200, PAGE, "text/html; charset=utf-8")

    def do_POST(self):
        if self.path != "/chat" or self.headers.get_content_type() != "application/json":
            self.send_error(400)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 128000:
                raise ValueError("Conversation too large. Start a new chat.")
            messages = json.loads(self.rfile.read(size))
            result = {"answer": reply(self.server.model, messages)}
            status = 200
        except ValueError as error:
            result = {"error": str(error)}
            status = 400
        self.send_body(status, json.dumps(result).encode())


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), Chat)
    server.model = Lyra(sys.argv[1])
    print("Lyra is ready on port 8000.", flush=True)
    server.serve_forever()
