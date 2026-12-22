"""A private llama-server for the length of one task. Leaving the block frees the GPU."""

import http.client
import json
import os
import secrets
import socket
import subprocess
import time
from contextlib import contextmanager

from runtime import LLAMA, child


def post(port, token, path, body=None, timeout=240):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout if body else 2)
    try:
        conn.request(
            "POST" if body else "GET",
            "/" + path,
            json.dumps(body) if body else None,
            {"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        )
        result = conn.getresponse()
        if result.status == 503:
            raise ConnectionError
        if result.status != 200:
            raise RuntimeError(f"llama-server trả lỗi {result.status}.")
        return json.load(result)
    finally:
        conn.close()


@contextmanager
def serve(name, args, cancel):
    """Yield the (port, token) of a server that has finished loading its model."""
    if not LLAMA.is_file():
        raise RuntimeError("Thiếu llama-server. Kiểm tra cài đặt.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = secrets.token_urlsafe()
    env = os.environ.copy()
    cuda = LLAMA.parent / "cuda_v12"
    if (cuda / "ggml-cuda.dll").is_file():
        env["GGML_BACKEND_PATH"] = str(cuda / "ggml-cuda.dll")
        env["PATH"] = os.pathsep.join((str(cuda), str(LLAMA.parent), env["PATH"]))
    command = [str(LLAMA), "--host", "127.0.0.1", "--port", str(port), "--api-key", token]
    command += ["--offline", "--no-webui", "--jinja", "-ngl", "auto", *args]
    with child(
        command, cancel, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ) as proc:
        deadline = time.monotonic() + 300  # The largest model reads 14 GB from the disk.
        while True:
            if proc.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError(f"Không nạp được {name}. Kiểm tra llama.cpp và bộ nhớ trống.")
            try:
                post(port, token, "health")
                break
            except (ConnectionError, TimeoutError):
                if cancel.wait(0.25):
                    raise InterruptedError
        yield port, token


class Server:
    """Chat with the running llama-server."""

    def __init__(self, at, cancel):
        self.at, self.cancel = at, cancel

    def ask(self, path, body):
        if self.cancel.is_set():
            raise InterruptedError
        return post(*self.at, path, body, timeout=900)

    def size(self, text):
        return len(self.ask("tokenize", {"content": text})["tokens"])

    def chat(self, messages, tokens, **options):
        answer = self.ask(
            "v1/chat/completions",
            {"messages": messages, "max_tokens": tokens, "seed": 1, **options},
        )["choices"][0]
        text = (answer["message"].get("content") or "").strip()
        return text if answer["finish_reason"] == "stop" else ""
