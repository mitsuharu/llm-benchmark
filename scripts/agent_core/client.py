"""Bounded OpenAI-compatible streaming requests. No response reasoning is stored."""
import json
import multiprocessing
import os
import urllib.request
import urllib.parse

MAX_RESPONSE = 256 * 1024
MAX_REQUEST = 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def nonnegative(value):
    return value if type(value) is int and value >= 0 else None


def request(config, messages, max_tokens, timeout):
    payload = dict(model=config["model"], messages=messages, max_tokens=max_tokens, stream=True)
    if config.get("include_usage", True):
        payload["stream_options"] = {"include_usage": True}
    if config.get("temperature") is not None:
        payload["temperature"] = config["temperature"]
    body = json.dumps(payload, ensure_ascii=False).encode()
    if len(body) > MAX_REQUEST:
        return {"status": "request_limit"}
    headers = {"Content-Type": "application/json"}
    key_name = config.get("api_key_env", "BENCHMARK_API_KEY")
    key = os.environ.get(key_name) if key_name else None
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(config["base_url"].rstrip("/") + "/chat/completions",
                                 data=body, headers=headers)
    content = []
    size = 0
    usage = {}
    finish = None
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
        while True:
            line = response.readline(MAX_RESPONSE + 1)
            if not line:
                break
            if len(line) > MAX_RESPONSE:
                return {"status": "response_limit"}
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                break
            event = json.loads(data)
            if event.get("error"):
                return {"status": "api_error"}
            usage.update(event.get("usage") or {})
            for choice in event.get("choices", []):
                value = choice.get("delta", {}).get("content")
                if isinstance(value, str):
                    size += len(value.encode())
                    if size > MAX_RESPONSE:
                        return {"status": "response_limit"}
                    content.append(value)
                if choice.get("finish_reason") is not None:
                    finish = choice["finish_reason"]
    return dict(status="completed" if finish == "stop" else
                "truncated" if finish is not None else "api_error",
                content="".join(content), input_tokens=nonnegative(usage.get("prompt_tokens")),
                output_tokens=nonnegative(usage.get("completion_tokens")))


def worker(conn, config, messages, max_tokens, timeout):
    try:
        conn.send(request(config, messages, max_tokens, timeout))
    except Exception:
        # Do not include URLs, API keys, or server-provided error text.
        conn.send({"status": "api_error"})
    finally:
        conn.close()


def bounded_request(config, messages, max_tokens, timeout):
    if timeout <= 0:
        return {"status": "timeout"}
    import time
    start = time.monotonic()
    ctx = multiprocessing.get_context("spawn")
    receiver, sender = ctx.Pipe(duplex=False)
    process = ctx.Process(target=worker, args=(sender, config, messages, max_tokens, timeout))
    process.start()
    sender.close()
    try:
        if receiver.poll(max(0, timeout - (time.monotonic() - start))):
            try:
                return receiver.recv()
            except EOFError:
                return {"status": "api_error"}
        return {"status": "timeout"}
    finally:
        receiver.close()
        if process.is_alive():
            process.terminate()
        process.join(1)
        if process.is_alive():
            process.kill()
            process.join()


def validate_config(config):
    if not isinstance(config, dict):
        raise ValueError("config must be an object")
    allowed = {"base_url", "model", "runtime", "runtime_version", "quantization",
               "context_length", "temperature", "include_usage", "api_key_env", "max_request_tokens", "host_id"}
    if set(config) - allowed:
        raise ValueError("unknown config keys")
    if not isinstance(config.get("base_url"),str):
        raise ValueError("invalid base_url")
    url = urllib.parse.urlsplit(config["base_url"])
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("invalid base_url")
    if not isinstance(config.get("model"), str) or not config["model"].strip():
        raise ValueError("model is required")
    if "include_usage" in config and type(config["include_usage"]) is not bool:
        raise ValueError("invalid include_usage")
    if "temperature" in config:
        import math
        t = config["temperature"]
        if type(t) not in (int, float) or not math.isfinite(t) or t < 0:
            raise ValueError("invalid temperature")
    if config.get("api_key_env") is not None and (not isinstance(config["api_key_env"], str) or not config["api_key_env"].isidentifier()):
        raise ValueError("invalid api_key_env")
    for key in ("runtime", "runtime_version", "quantization"):
        if key in config and config[key] is not None and not isinstance(config[key], str):
            raise ValueError("invalid " + key)
    if "context_length" in config and (type(config["context_length"]) is not int or config["context_length"] <= 0):
        raise ValueError("invalid context_length")
    if "max_request_tokens" in config and (type(config["max_request_tokens"]) is not int or config["max_request_tokens"] <= 0):
        raise ValueError("invalid max_request_tokens")
    if "host_id" in config:
        import re
        if not isinstance(config["host_id"], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", config["host_id"]):
            raise ValueError("invalid host_id; use a non-sensitive label")
    return config
