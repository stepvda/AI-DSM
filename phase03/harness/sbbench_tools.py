"""The registry tools as SB-Bench offers them to a model: a plain-text tool-call protocol, its parser, the executor and
the batched agent loop (design 7.2 option O3, 9.5 "with the registry", 10.4 E2).

The protocol (sbbench-tools-1) is model-agnostic, so every subject model gets the same tools in the same words:
- the model calls one tool per reply, on one line:  TOOL: get_card {"block": "pub-kanboard"}
- the harness answers in the next user turn:        RESULT get_card: {...compact JSON...}
- when the model is ready it writes:                FINAL: <answer>
Parsing is lenient, because small models drift from any format: `TOOL: name {json}`, `TOOL: name(arg="v")`,
`TOOL: name value`, Qwen's `<tool_call>{"name": ..., "arguments": {...}}</tool_call>`, Gemma 4's
`<|tool_call>call:name {...}<tool_call|>` (since 16 Dec; its strings may be quoted as `<|"|>`), a JSON object
`{"tool": ..., "args": {...}}`, and a bare `get_card(...)` at the start of a line are all understood. A reply with
neither a tool call nor FINAL is taken as the final answer and flagged `no_marker`.

The tools run on the CPU against the read-only registry (scripts/registry_tools.py, which is not changed here). Every
result is cut down to the fields a builder needs and to a character budget, so that a result fits small contexts.
Every call is logged in the conversation record, so a run can be audited call by call.

Nothing here loads a model. The agent loop takes a `gen(cell_id, requests)` function; scripts/e2_sbbench.py passes
one that wraps harness.generate.run_cell, and the tests pass a scripted fake.
"""
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .chat import strip_reasoning

KIT = Path(__file__).resolve().parent.parent

TOOLS = {   # name -> parameters, in positional order
    "search_blocks": ["need"],
    "get_card": ["block"],
    "get_interface": ["block", "name"],
    "get_code": ["path"],
    "check_fit": ["a", "b"],
    "related": ["entity"],
}
ALIASES = {"query": "need", "q": "need", "text": "need", "block_id": "block", "id": "block", "app": "block",
           "interface": "name", "route": "name", "path_or_name": "name", "file": "path", "filename": "path",
           "block_a": "a", "block_b": "b", "first": "a", "second": "b", "table": "entity", "name_": "entity"}

TOOL_PROMPT = """You can look things up in the catalogue registry with these tools:
- search_blocks {{"need": "<words>"}}: blocks that match a business need
- get_card {{"block": "<block id>"}}: what a block is: its routes, tables, jobs and events, dependencies, packages
- get_interface {{"block": "<block id>", "name": "<route path, table or event, or part of one>"}}: matching routes, tables and events
- get_code {{"path": "<file path>"}}: the source text of one file
- check_fit {{"a": "<block id>", "b": "<block id>"}}: how two blocks connect in the code
- related {{"entity": "<table name>"}}: which blocks define and use a table
To call a tool, write one line in this form and stop:
TOOL: get_card {{"block": "{example}"}}
The result comes back in the next message, and you may call another tool. You have at most {budget} tool calls.
When you are ready, write FINAL: followed by your answer."""

BUDGET_NOTE = "You have used all your tool calls. Write FINAL: followed by your answer now."
CUTOFF_NOTE = "Your reply was cut off. Write your complete answer again, starting with FINAL:"
FINAL_RX = re.compile(r"(?im)^[ \t>*_#-]*(?:FINAL(?:\s+ANSWER)?|Final answer)\s*\**\s*[:\-]\s*\**[ \t]*")
TOOL_LINE_RX = re.compile(r"(?im)^[ \t>*_`-]*TOOL\s*\**\s*:\s*\**\s*([A-Za-z_]+)")
TOOL_CALL_TAG_RX = re.compile(r"(?is)<tool_call>\s*(\{.*?\})\s*</tool_call>")
# Gemma 4 writes its own tool-call tokens instead of the TOOL: line (16 Dec 2026: 0 of 400 calls read in its K run).
# It sometimes mixes the two, `call:TOOL:name {...}` (17 Dec: 2 of 2,072 calls, the first turn of SB-X 01 and 05 in
# m1b's T0 registry run, read as plain text and so ending both conversations); the TOOL: prefix is skipped.
GEMMA_CALL_RX = re.compile(r"(?is)<\|tool_call>\s*call\s*:\s*(?:TOOL\s*:\s*)?([A-Za-z_]\w*)\s*(\{.*?\})\s*"
                           r"(?:<tool_call\|>|\Z)")
BARE_CALL_RX = re.compile(r"(?im)^[ \t`]*(" + "|".join(TOOLS) + r")\s*(\(|\{)")
JSON_CALL_RX = re.compile(r'(?is)\{\s*"(?:tool|name|function)"\s*:\s*"(' + "|".join(TOOLS) + r')"')


@dataclass
class Parsed:
    kind: str                  # "tool", "final", "error" (a malformed tool call) or "plain"
    name: str = None
    args: dict = None
    answer: str = None
    call_text: str = None      # the reply up to and including the call; what is kept in the conversation
    error: str = None


_RX_CACHE = {}


def _tool_rx(tools):
    """The two name-dependent patterns for a tool set (SB-X adds its own tools; 16 Dec)."""
    key = tuple(tools)
    if key not in _RX_CACHE:
        alt = "|".join(map(re.escape, tools))
        _RX_CACHE[key] = (re.compile(r"(?im)^[ \t`]*(" + alt + r")\s*(\(|\{)"),
                          re.compile(r'(?is)\{\s*"(?:tool|name|function)"\s*:\s*"(' + alt + r')"'))
    return _RX_CACHE[key]


FENCE_AFTER_RX = re.compile(r"```[^\n]*\n(.*?)```", re.S)


def _norm_args(name, args, tools=None):
    params = (tools or TOOLS)[name]
    out = {}
    for k, v in (args or {}).items():
        k2 = ALIASES.get(str(k).strip().lower(), str(k).strip().lower())
        if k2 in params:
            out[k2] = v if isinstance(v, str) else json.dumps(v) if isinstance(v, (dict, list)) else str(v)
    return out


def _positional(name, raw, tools=None):
    """`a, b` or `"a", 'b'` or `a` -> the tool's parameters in order."""
    parts = [p.strip().strip("\"'`") for p in re.split(r",(?=(?:[^\"']*[\"'][^\"']*[\"'])*[^\"']*$)", raw) if p.strip()]
    return {p: v for p, v in zip((tools or TOOLS)[name], parts)}


def _kwargs(raw):
    pairs = re.findall(r"(\w+)\s*[=:]\s*(\"[^\"]*\"|'[^']*'|[^,\)]+)", raw)
    return {k: v.strip().strip("\"'") for k, v in pairs}


def _args_after(text, start, name, tools=None):
    """Arguments that follow a tool name at text[start:]: a JSON object, a call in parentheses, or a bare value.
    Returns (args, end) or (None, error)."""
    rest = text[start:]
    m = re.match(r"[ \t]*", rest)
    i = m.end()
    if i < len(rest) and rest[i] == "{":
        try:
            obj, n = json.JSONDecoder().raw_decode(rest[i:])
            if not isinstance(obj, dict):
                return None, "the arguments must be a JSON object"
            return obj, start + i + n
        except json.JSONDecodeError as e:
            return None, f"the arguments are not valid JSON ({e.msg})"
    if i < len(rest) and rest[i] == "(":
        depth, j = 0, i
        while j < len(rest):
            depth += rest[j] == "("
            depth -= rest[j] == ")"
            if depth == 0:
                break
            j += 1
        inner = rest[i + 1:j]
        if "=" in inner or re.search(r"\w+\s*:", inner) and not inner.strip().startswith(("'", '"')):
            return _kwargs(inner), start + j + 1
        return _positional(name, inner, tools), start + j + 1
    line = rest[i:].split("\n", 1)[0].strip().strip("`")
    if not line:
        return {}, start + i
    return _positional(name, line, tools), start + i + len(rest[i:].split("\n", 1)[0])


def parse_reply(text, tools=None):
    """Find the first tool call or FINAL marker in a model reply (whichever comes first). `tools`: another tool set
    (name -> parameters; SB-X); a parameter named `content` left out of the call is taken from the first fenced block
    after it, which then belongs to the call."""
    text = strip_reasoning(text)   # Gemma 4 thought blocks hide line-start markers (16 Dec)
    tools = tools or TOOLS
    bare_rx, json_rx = (BARE_CALL_RX, JSON_CALL_RX) if tools is TOOLS else _tool_rx(tools)
    cands = []
    m = FINAL_RX.search(text)
    if m:
        cands.append((m.start(), "final", m))
    for rx, kind in ((TOOL_LINE_RX, "line"), (TOOL_CALL_TAG_RX, "tag"), (GEMMA_CALL_RX, "gemma"), (bare_rx, "bare"),
                     (json_rx, "json")):
        m = rx.search(text)
        if m:
            cands.append((m.start(), kind, m))
    if not cands:
        return Parsed("plain", answer=text.strip())
    pos, kind, m = min(cands, key=lambda c: c[0])
    if kind == "final":
        return Parsed("final", answer=text[m.end():].strip())
    if kind == "tag":
        try:
            obj = json.loads(m.group(1))
            name = obj.get("name") or obj.get("tool")
            args = obj.get("arguments") or obj.get("args") or obj.get("parameters") or {}
            if isinstance(args, str):
                args = json.loads(args)
        except (json.JSONDecodeError, AttributeError) as e:
            return Parsed("error", call_text=text[:m.end()], error=f"the tool call is not valid JSON ({e})")
        return _finish(name, args, text[:m.end()], tools, text)
    if kind == "gemma":
        raw = m.group(2).replace('<|"|>', '"')
        try:
            args = json.loads(raw)
        except json.JSONDecodeError:
            try:   # bare keys, {block: "x"}
                args = json.loads(re.sub(r'([{,]\s*)([A-Za-z_]\w*)\s*:', r'\1"\2":', raw))
            except json.JSONDecodeError as e:
                return Parsed("error", name=m.group(1), call_text=text[:m.end()],
                              error=f"the tool call's arguments are not valid JSON ({e.msg})")
        return _finish(m.group(1), args, text[:m.end()], tools, text)
    if kind == "json":
        try:
            obj, n = json.JSONDecoder().raw_decode(text[m.start():])
        except json.JSONDecodeError as e:
            return Parsed("error", call_text=text[:m.end()], error=f"the tool call is not valid JSON ({e.msg})")
        name = obj.get("tool") or obj.get("name") or obj.get("function")
        args = obj.get("args") or obj.get("arguments") or obj.get("parameters") or \
            {k: v for k, v in obj.items() if k not in ("tool", "name", "function")}
        return _finish(name, args, text[:m.start() + n], tools, text)
    name = m.group(1)
    start = m.end() if kind == "line" else m.start(2)
    if name not in tools:
        return Parsed("error", name=name, call_text=text[:m.end()].strip(),
                      error=f"there is no tool {name!r}; the tools are {', '.join(tools)}")
    args, end = _args_after(text, start, name, tools)
    if args is None:
        return Parsed("error", name=name, call_text=text[:m.end()].strip(), error=end)
    return _finish(name, args, text[:end], tools, text)


def _finish(name, args, call_text, tools=None, full=None):
    tools = tools or TOOLS
    if name not in tools:
        return Parsed("error", name=name, call_text=call_text.strip(),
                      error=f"there is no tool {name!r}; the tools are {', '.join(tools)}")
    args = _norm_args(name, args if isinstance(args, dict) else {}, tools)
    if "content" in tools[name] and not args.get("content") and full is not None:
        m = FENCE_AFTER_RX.search(full, len(call_text))
        if m:
            args["content"] = m.group(1)
            call_text = full[:m.end()]
    missing = [p for p in tools[name] if not args.get(p)]
    if missing:
        return Parsed("error", name=name, args=args, call_text=call_text.strip(),
                      error=f"{name} needs {', '.join(missing)}, for example: TOOL: {name} " +
                      json.dumps({p: "..." for p in tools[name]}))
    return Parsed("tool", name=name, args=args, call_text=call_text.strip())


# ---------------------------------------------------------------------------------------------- the executor

def _load_registry(path=None):
    sys.path.insert(0, str(KIT / "scripts"))
    from registry_tools import DB, Registry   # noqa: E402  (read-only SQLite; no model, no network)
    return Registry(Path(path).expanduser() if path else DB)


class ToolExecutor:
    """Runs one tool call against the registry and returns the compact result the model sees."""

    def __init__(self, registry=None, max_chars=2400, path=None):
        self.reg = registry or _load_registry(path)
        self.max_chars = max_chars

    def call(self, name, args):
        try:
            fn = getattr(self, f"_{name}")
            res = fn(**args)
        except TypeError as e:
            res = {"error": f"bad arguments for {name}: {e}"}
        except Exception as e:                     # the registry must never crash a run
            res = {"error": f"{type(e).__name__}: {e}"}
        return res

    def render(self, name, res):
        s = json.dumps(res, ensure_ascii=False, separators=(",", ":"))
        if len(s) > self.max_chars:
            s = s[:self.max_chars] + " ...[truncated]"
        return f"RESULT {name}: {s}"

    def _search_blocks(self, need):
        r = self.reg.search_blocks(need, k=6)
        return {"need": need, "blocks": [{"block": b["block"], "name": b["name"], "one_line": b["one_line"]}
                                         for b in r.get("blocks", [])], **({"note": r["note"]} if "note" in r else {})}

    def _get_card(self, block):
        c = self.reg.get_card(block)
        if "error" in c:
            return c
        d = c.get("derived", {})
        out = {"id": c.get("id"), "name": c.get("name"), "one_line": c.get("one_line")}
        for k in ("area", "functions", "entities", "events", "extension_points", "strengths", "gaps",
                  "market_position"):
            if c.get(k):
                out[k] = c[k]
        out["files"] = d.get("files")
        out["routes"] = {"count": d.get("interfaces", {}).get("count", 0),
                         "sample": d.get("interfaces", {}).get("sample", [])[:12]}
        out["tables"] = [{"name": e["name"], "columns": [x.split()[0] for x in e.get("columns", [])][:6]}
                         for e in d.get("entities", [])[:12]]
        out["tables_count"] = d.get("entities_count", 0)
        out["jobs_and_events"] = [{"name": e["name"], "kind": e["kind"], "role": e["role"]}
                                  for e in d.get("events", [])[:10]]
        out["depends_on"] = [x["block"] for x in d.get("depends_on", [])][:8]
        out["used_by"] = [x["block"] for x in d.get("used_by", [])][:8]
        out["external_packages"] = [x["package"] for x in d.get("external_packages", [])][:10]
        return out

    def _get_interface(self, block, name):
        r = self.reg.get_interface(block, name, limit=15)
        return {"block": block, "query": name, "found": r.get("found"),
                "routes": [{"method": x["method"], "path": x["path"], **({"file": x["file"]} if i < 5 else {})}
                           for i, x in enumerate(r.get("routes", []))],
                "tables": [{"name": e["name"], "op": e["op"],
                            "columns": [c.split()[0] for c in e.get("columns", [])][:8]} for e in r.get("entities", [])[:5]],
                "jobs_and_events": [{"name": e["name"], "kind": e["kind"], "role": e["role"]}
                                    for e in r.get("events", [])[:8]]}

    def _get_code(self, path):
        r = self.reg.get_code(path, max_chars=self.max_chars * 2)
        if "pieces" not in r:
            return r
        return {"file": r["file"], "block": r["block"], "kind": r["kind"],
                "text": "\n".join(p.get("text", "") for p in r["pieces"] if "text" in p)}

    def _check_fit(self, a, b):
        r = self.reg.check_fit(a, b)
        keep = ("verdict", "a_to_b", "b_to_a", "tables_of_b_used_by_a", "tables_of_a_used_by_b", "tables_used_by_both",
                "jobs_and_events", "common_dependencies")
        return {"a": a, "b": b, **{k: (r[k][:8] if isinstance(r.get(k), list) else r.get(k)) for k in keep}}

    def _related(self, entity):
        r = self.reg.related(entity)
        if "error" in r:
            return r
        return {"entity": entity,
                "defined_in": [{"block": d["block"], "columns": [c.split()[0] for c in d.get("columns", [])][:8]}
                               for d in r.get("defined_in", [])[:5]],
                "used_by": [{"block": u["block"], "op": u["op"], "files": u["files"]} for u in r.get("used_by", [])[:10]],
                "blocks": r.get("blocks", [])}


# ---------------------------------------------------------------------------------------------- the agent loop

@dataclass
class Req:
    """One generation request; scripts/e2_sbbench.py turns it into a harness.generate.Prompt."""
    key: str
    messages: list
    system: str = None
    max_tokens: int = 160
    greedy: bool = True
    meta: dict = field(default_factory=dict)


@dataclass
class Conv:
    """One item's conversation in registry mode, with every step logged."""
    key: str
    system: str
    messages: list
    steps: list = field(default_factory=list)
    n_calls: int = 0
    forced_final: bool = False
    retried: bool = False
    final: str = None
    status: str = None             # final | no_marker | budget | over_context | error
    gen_tokens: int = 0
    prompt_tokens: int = 0

    def record(self):
        return {"key": self.key, "status": self.status, "final": self.final, "n_calls": self.n_calls,
                "gen_tokens": self.gen_tokens, "prompt_tokens": self.prompt_tokens, "steps": self.steps,
                "messages": self.messages}


def fit_messages(conv, count_tokens, context, max_new, margin=64):
    """The conversation as it can be sent: if it is too long for the context, the oldest tool results are elided.
    Returns (messages, prompt_tokens) or (None, prompt_tokens) when even the elided form does not fit."""
    msgs = [dict(m) for m in conv.messages]
    limit = context - max_new - margin
    n = count_tokens(msgs, conv.system)
    i = 0
    while n > limit and i < len(msgs):
        m = msgs[i]
        if m["role"] == "user" and m["content"].startswith("RESULT ") and "[result elided" not in m["content"]:
            head = m["content"].split(":", 1)[0]
            msgs[i] = {"role": "user", "content": f"{head}: [result elided to fit the context]"}
            n = count_tokens(msgs, conv.system)
        i += 1
    return (msgs if n <= limit else None), n


def run_agent(gen, cell_prefix, convs, executor, budget, step_max, final_max, count_tokens, context, margin=64,
              log=None):
    """Run every conversation to a final answer, in batched steps: step s of all live conversations is one cell.

    gen(cell_id, [Req]) -> {key: {"text", "n_tokens", "finish"}}. A conversation ends when the model writes FINAL,
    writes a plain answer, uses up its tool budget and is asked once more for its answer, or no longer fits the
    context. A final answer cut off by `step_max` is asked for again once with `final_max` tokens. An executor with a
    `for_key` method (harness.stale.StaleExecutors) gives each conversation its own executor; a plain ToolExecutor
    serves them all, as before."""
    live = [c for c in convs if c.status is None]
    step = 0
    while live:
        reqs, sent = [], {}
        for c in live:
            want = final_max if (c.forced_final or c.retried) else step_max
            msgs, n = fit_messages(c, count_tokens, context, want, margin)
            if msgs is None:
                c.status, c.final = "over_context", ""
                c.steps.append({"step": step, "over_context": True, "prompt_tokens": n})
                continue
            c.prompt_tokens += n
            reqs.append(Req(key=c.key, messages=msgs, system=c.system, max_tokens=want, meta={"step": step}))
            sent[c.key] = want
        rows = gen(f"{cell_prefix}-s{step:02d}", reqs) if reqs else {}
        for c in live:
            if c.status is not None:
                continue
            r = rows.get(c.key) or {"text": "", "n_tokens": 0, "finish": "error"}
            text, finish = r.get("text", ""), r.get("finish")
            c.gen_tokens += r.get("n_tokens", 0)
            p = parse_reply(text, getattr(executor, "tools", None))
            rec = {"step": step, "finish": finish, "n_tokens": r.get("n_tokens", 0), "kind": p.kind}
            cut = finish == "length" and sent[c.key] < final_max and not c.retried
            if finish == "error":
                c.status, c.final = "error", ""
                rec["error"] = r.get("error")
            elif p.kind in ("final", "plain"):
                if cut:
                    c.messages += [{"role": "assistant", "content": text}, {"role": "user", "content": CUTOFF_NOTE}]
                    c.retried = True
                    rec["cut_off"] = True
                else:
                    c.final = p.answer
                    c.status = "final" if p.kind == "final" else ("budget" if c.forced_final else "no_marker")
            elif c.forced_final:            # still calling tools after the budget: the reply is the answer
                c.final, c.status = text.strip(), "budget"
                rec["tool_after_budget"] = p.name
            elif p.kind == "tool":
                ex = executor.for_key(c.key) if hasattr(executor, "for_key") else executor   # E5's stale registry
                res = ex.call(p.name, p.args)
                shown = ex.render(p.name, res)
                c.n_calls += 1
                rec.update(tool=p.name, args=p.args, result_chars=len(shown), result_error=res.get("error"))
                c.messages += [{"role": "assistant", "content": p.call_text},
                               {"role": "user", "content": shown + ("\n" + BUDGET_NOTE if c.n_calls >= budget else "")}]
                if c.n_calls >= budget:
                    c.forced_final = True
            else:                           # malformed call: explained, and it costs a step
                c.n_calls += 1
                rec.update(tool_error=p.error)
                c.messages += [{"role": "assistant", "content": p.call_text or text},
                               {"role": "user", "content": f"RESULT error: {p.error}" +
                                ("\n" + BUDGET_NOTE if c.n_calls >= budget else "")}]
                if c.n_calls >= budget:
                    c.forced_final = True
            c.steps.append(rec)
        live = [c for c in live if c.status is None]
        step += 1
        if step > budget + 3:               # safety: a loop can never run longer than its budget allows
            for c in live:
                c.status, c.final = "budget", c.final or ""
            live = []
        if log:
            log(f"{cell_prefix} step {step}: {len(live)} conversations still open")
    return convs
