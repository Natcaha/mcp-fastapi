import inspect, json, time

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import mcp_server as srv

OLLAMA = "http://localhost:11434"
MODEL = "llama3.2"

app = FastAPI(title="MCP + FastAPI + Ollama", version="0.1.0")

# Les outils exposés, découverts par introspection du module MCP
TOOLS = {n: f for n, f in vars(srv).items()
         if callable(f) and (n.startswith("read_") or n.startswith("write_"))}


def _schema(fn) -> dict:
    sig = inspect.signature(fn)
    props, req = {}, []
    for name, p in sig.parameters.items():
        t = {str: "string", int: "integer", bool: "boolean", float: "number"} \
            .get(p.annotation, "string")
        props[name] = {"type": t}
        if p.default is inspect.Parameter.empty:
            req.append(name)
    return {"type": "function", "function": {
        "name": fn.__name__,
        "description": (fn.__doc__ or "").strip(),
        "parameters": {"type": "object", "properties": props, "required": req}}}


class Ask(BaseModel):
    question: str = Field(min_length=1)
    auto_confirm: bool = False


@app.get("/health")
async def health():
    return {"status": "ok", "service": "mcp-fastapi", "tools": list(TOOLS)}


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse("static/index.html")


@app.get("/v1/tools")
async def tools():
    return [{"name": n,
             "kind": "write" if n.startswith("write_") else "read",
             "description": (f.__doc__ or "").strip(),
             "params": list(inspect.signature(f).parameters)}
            for n, f in TOOLS.items()]


@app.post("/v1/ask")
async def ask(body: Ask):
    """Le LLM choisit un outil, on l'exécute, il rédige la réponse."""
    t0 = time.perf_counter()
    trace = []
    msgs = [
        {"role": "system", "content":
            "Tu es l'assistant ERP. Utilise les outils pour répondre. "
            "Ne jamais inventer de chiffre : si aucun outil ne convient, dis-le. "
            "Les outils write_* modifient l'ERP et exigent une confirmation."},
        {"role": "user", "content": body.question},
    ]
    specs = [_schema(f) for f in TOOLS.values()]

    async with httpx.AsyncClient(timeout=120) as c:
        for _ in range(4):
            r = await c.post(f"{OLLAMA}/api/chat", json={
                "model": MODEL, "messages": msgs,
                "tools": specs, "stream": False,
                "options": {"temperature": 0},
            })
            r.raise_for_status()
            m = r.json()["message"]
            calls = m.get("tool_calls") or []
            if not calls:
                return {"answer": m.get("content", ""), "trace": trace,
                        "took_ms": int((time.perf_counter() - t0) * 1000)}

            msgs.append(m)
            for call in calls:
                fn = call["function"]["name"]
                args = call["function"]["arguments"] or {}
                if isinstance(args, str):
                    args = json.loads(args)

                if fn.startswith("write_") and not body.auto_confirm:
                    args["confirmed"] = False  # garde-fou côté serveur

                f = TOOLS.get(fn)
                out = f(**args) if f else {"error": f"outil {fn} inconnu"}
                trace.append({"tool": fn, "args": args, "result": out})
                msgs.append({"role": "tool", "content": json.dumps(out, ensure_ascii=False)})

    return {"answer": "Trop d'appels d'outils, abandon.", "trace": trace,
            "took_ms": int((time.perf_counter() - t0) * 1000)}


@app.get("/v1/audit")
async def audit():
    return srv.read_audit(50)
