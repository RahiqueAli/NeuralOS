"""Start a workspace-local Ollama only for AI requests. Use a private loopback port."""

import atexit
import http.client
import json
import os
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from guardrails import filtered, redact

BASE = Path(__file__).resolve().parent
AI = BASE / "ai"
DEFAULT = "qwen2.5:1.5b"
QUALITY = "qwen3:4b-instruct"
VISION = "qwen3-vl:4b"
CODER = "qwen2.5-coder:0.5b"
_server = None
_port = None
_job = None


def cleanup():
    global _server, _job
    if _server and _server.poll() is None:
        _server.terminate()
    if _job:
        _job.Close()
    if _server:
        try:
            _server.wait(timeout=2)
        except subprocess.TimeoutExpired:
            _server.kill()
    _server = _job = None


atexit.register(cleanup)


def read_stream(response, publish=True):
    """Forward filtered prefixes over the worker pipe. Never stream unfiltered tokens."""
    stop = Path(tempfile.gettempdir()) / f"neuralos-{os.getppid()}.cancel"
    text = ""
    sent = ""
    for line in response:
        if stop.exists():
            raise InterruptedError("Stopped generating.")
        item = json.loads(line)
        if item.get("error"):
            raise ValueError("Local generation failed.")
        text += item.get("message", {}).get("content", "")
        if item.get("done"):
            item["message"]["content"] = text
            return item
        # Keep the incomplete word back so partial emails and secrets stay off screen.
        if not publish:
            continue
        prefix = text.rsplit(None, 1)[0] if len(text.split()) > 1 else ""
        safe = filtered(prefix)
        if safe and safe != sent:
            print(json.dumps({"partial": safe}), flush=True)
            sent = safe
    raise ValueError("Local generation stopped unexpectedly.")


def request(port, path, payload=None, timeout=None):
    if payload and payload.get("_hold"):
        payload = dict(payload)
        payload.pop("_hold")
        payload["stream"] = True
        publish = False
    else:
        publish = True
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout or (150 if payload else 2))
    try:
        c.request(
            "POST" if payload else "GET",
            "/api/" + path,
            json.dumps(payload) if payload else None,
            {"Content-Type": "application/json"},
        )
        response = c.getresponse()
        if response.status == 200 and payload and payload.get("stream"):
            return read_stream(response, publish)
        result = json.loads(response.read())
        if response.status != 200 or "error" in result:
            raise ValueError(result.get("error", "Ollama could not answer."))
        return result
    finally:
        c.close()


def start():
    global _server, _port, _job
    if _server and _server.poll() is None:
        return _port
    import win32api
    import win32job

    cleanup()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        _port = s.getsockname()[1]
    home = BASE / "data" / "ollama"
    home.mkdir(exist_ok=True, parents=True)
    env = dict(os.environ)
    env.pop("OPENAI_API_KEY", None)
    env.update(
        OLLAMA_HOST="127.0.0.1:" + str(_port),
        OLLAMA_MODELS=str(AI / "models"),
        OLLAMA_NO_CLOUD="1",
        OLLAMA_NOPRUNE="1",
        OLLAMA_NUM_PARALLEL="1",
        OLLAMA_MAX_LOADED_MODELS="1",
        OLLAMA_KEEP_ALIVE="2m",
        HOME=str(home),
        USERPROFILE=str(home),
        OLLAMA_CONTEXT_LENGTH="3072",
    )
    _job = win32job.CreateJobObject(None, "NeuralOS-" + str(os.getpid()))
    info = win32job.QueryInformationJobObject(
        _job, win32job.JobObjectExtendedLimitInformation
    )
    info["BasicLimitInformation"]["LimitFlags"] |= (
        win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    )
    win32job.SetInformationJobObject(
        _job, win32job.JobObjectExtendedLimitInformation, info
    )
    try:
        with (home / "service.log").open("wb") as logs:
            _server = subprocess.Popen(
                [str(AI / "ollama.exe"), "serve"],
                cwd=AI,
                env=env,
                creationflags=0x08000000,
                stdin=subprocess.DEVNULL,
                stdout=logs,
                stderr=logs,
            )
        handle = win32api.OpenProcess(0x0101, False, _server.pid)
        try:
            win32job.AssignProcessToJobObject(_job, handle)
        finally:
            handle.Close()
        for _ in range(40):
            if _server.poll() is not None:
                break
            try:
                if any(m["name"] in models() for m in request(_port, "tags")["models"]):
                    return _port
            except (OSError, ValueError, http.client.HTTPException):
                pass
            time.sleep(0.2)
        raise ValueError(
            "Local AI could not start. See data/ollama/service.log or select Local commands."
        )
    except Exception:
        cleanup()
        raise


def models():
    if not (AI / "ollama.exe").is_file():
        return []
    root = AI / "models/manifests/registry.ollama.ai/library"
    return [name for name in (QUALITY, DEFAULT, CODER, VISION) if (root / name.replace(":", "/")).is_file()]


def ollama(path, payload, timeout=None):
    if payload.get("model") not in models():
        raise ValueError("Select the bundled local model in Settings.")
    if path == "chat":
        messages = [
            dict(item, content=redact(item["content"]) if item["role"] == "system" else filtered(item["content"]))
            for item in payload["messages"]
        ]
        payload = dict(payload, messages=messages)
    began = time.monotonic()
    port = start()
    if timeout is not None:
        timeout -= time.monotonic() - began
        if timeout <= 0:
            raise TimeoutError("Local startup exceeded the request budget.")
    result = request(port, path, payload, timeout)
    if path == "chat":
        result["message"]["content"] = filtered(result["message"]["content"])
    return result


def completion(model, messages, schema=None):
    body = {
        "model": model,
        "stream": False,
        "messages": messages,
        "options": {
            "temperature": 0 if schema else 0.35,
            "num_ctx": 3072,
            "num_predict": 380,
            "num_thread": 4,
        },
    }
    if schema:
        body["format"] = schema
    return ollama("chat", body)["message"]["content"]


def plan(model, goal, apps):
    if not model:
        raise ValueError("Select the local Qwen model in Settings first.")
    schema = {
        "type": "object",
        "required": ["steps"],
        "properties": {
            "steps": {
                "type": "array",
                "minItems": 1,
                "maxItems": 5,
                "items": {
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["find", "open", "recall", "ask"],
                        },
                        "argument": {"type": "string"},
                    },
                    "required": ["action", "argument"],
                },
            }
        },
    }
    guide = (
        "Create a short desktop workflow for the exact request. Use only these operations: "
        "find searches the indexed folder by topic. recall retrieves saved preferences. "
        "ask answers a question using earlier results. open launches only "
        + ", ".join(apps)
        + ". "
        "Do not add unrelated actions. Use concise search terms. For example to summarize expenses "
        "use find with argument budget expenses then ask with argument summarize the expenses."
    )
    result = completion(
        model,
        [{"role": "system", "content": guide}, {"role": "user", "content": goal}],
        schema,
    )
    return [
        item["action"] + " " + item["argument"].strip()
        for item in json.loads(result)["steps"]
    ]
