"""Local stdio MCP tools over the current NeuralOS document index."""
import json
import sys
from engine import BASE, Engine

TOOLS = [
    {"name": "college_answer", "description": "Ask a college question with a source citation.",
     "inputSchema": {"type": "object", "properties": {"question": {"type": "string", "maxLength": 500}},
                     "required": ["question"], "additionalProperties": False}},
    {"name": "college_files", "description": "List document names in the selected NeuralOS folder.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
]


def dispatch(engine, method, params):
    if method == "initialize":
        return {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                "serverInfo": {"name": "neuralos-college", "version": "1.0.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method != "tools/call":
        raise LookupError("Unknown method")
    if params["name"] == "college_files":
        result = engine.lib.files()
    elif params["name"] == "college_answer":
        result = engine.handle({"action": "college", "question": params["arguments"]["question"]})["result"]
    else:
        raise ValueError("Unknown tool")
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}


def run():
    (BASE / "data").mkdir(exist_ok=True)
    engine = Engine(BASE / "data/neuralos.sqlite3", BASE / "Examples")
    for line in sys.stdin:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if "id" not in request:
                continue
            reply["id"] = request["id"]
            reply["result"] = dispatch(engine, request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Invalid JSON"}
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            reply["error"] = {"code": -32602, "message": str(error)}
        except LookupError as error:
            reply["error"] = {"code": -32601, "message": str(error)}
        except Exception as error:
            reply["error"] = {"code": -32603, "message": str(error)}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    run()
