"""AIDSM-SWB1 SB-X suite core (design 9.5; harness/sbx.py). Written by Claude Code, not by a model under test.

An in-memory stand-in for a suite of catalogue blocks, addressed by the registry's own names:
- routes: suite.call("ovm-desk", "POST /api/desk/tickets", {...}) -> dict (path parameters such as :id, {id} or [id]
  match concrete paths, and reach the handler as body["_params"]);
- events: suite.on("ticket.created", handler) subscribes; blocks (and glue) emit with suite.emit(name, payload);
- tables: suite.table("ovm-desk", "tickets") -> Table (insert, get, find, update, all);
- time: suite.now (fixed at the start), suite.every("day" | "hour", fn) for jobs, suite.tick(days=, hours=) in tests;
- glue's own routes: suite.add_route("POST /api/glue/...", fn) (block "glue").
A case's fake (suite_case.py, build(s)) registers the routes, tables and events it offers with s.route(), s.define_table()
and s.emits(). A name the case does not offer is classified against the registry's names (aidsm_registry_names.json):
present in the registry -> "unavailable" (real, but not part of this case); absent -> "invented". Both raise
NoSuchInterface (whose message does not say which) and are reported as one JSON line each on stderr (prefix
AIDSM-EVENT), which harness/sbx.py counts and never shows to the model.
"""
import copy
import datetime as _dt
import json
import os
import re
import sys

_EVENT_PREFIX = "AIDSM-EVENT "


class NoSuchInterface(LookupError):
    """A route, table or event that this suite does not offer."""


def _report(kind, what, name, block=None):
    try:
        os.write(2, (_EVENT_PREFIX + json.dumps({"kind": kind, "what": what, "block": block, "name": name}) +
                     "\n").encode())
    except OSError:
        pass


def _template_rx(route):
    method, _, path = route.partition(" ")
    parts = []
    for seg in path.strip("/").split("/"):
        if re.fullmatch(r":\w+|\{\w+\}|\[\w+\]|<\w+(?::\w+)?>", seg):
            name = re.sub(r"[:{}\[\]<>]", "", seg).split(":")[-1]
            parts.append(f"(?P<{name}>[^/]+)")
        else:
            parts.append(re.escape(seg))
    return re.compile(r"^" + re.escape(method.upper()) + r" /" + "/".join(parts) + r"/?$")


def _norm_route(route):
    method, _, path = (route or "").strip().partition(" ")
    return f"{method.upper()} {('/' + path.strip().lstrip('/')) if path else ''}"


class Table:
    def __init__(self, block, name):
        self.block, self.name = block, name
        self._rows, self._next = {}, 1

    def insert(self, row=None, **fields):
        r = dict(row or {}, **fields)
        r.setdefault("id", self._next)
        self._next = max(self._next, int(r["id"]) + 1) if isinstance(r["id"], int) else self._next + 1
        self._rows[r["id"]] = r
        return copy.deepcopy(r)

    def get(self, id):                                     # noqa: A002 - the registry's own word
        r = self._rows.get(id)
        if r is None and isinstance(id, str) and id.isdigit():
            r = self._rows.get(int(id))
        return copy.deepcopy(r)

    def find(self, **eq):
        return [copy.deepcopy(r) for r in self._rows.values() if all(r.get(k) == v for k, v in eq.items())]

    def update(self, id, **changes):                       # noqa: A002
        key = id if id in self._rows else (int(id) if isinstance(id, str) and id.isdigit() else id)
        if key not in self._rows:
            raise KeyError(f"{self.block}.{self.name}: no row {id!r}")
        self._rows[key].update(changes)
        return copy.deepcopy(self._rows[key])

    def all(self):
        return [copy.deepcopy(r) for r in self._rows.values()]

    def __len__(self):
        return len(self._rows)


class Suite:
    def __init__(self, registry_names=None, now=None):
        if registry_names is None and os.path.exists("aidsm_registry_names.json"):
            with open("aidsm_registry_names.json", encoding="utf-8") as f:
                registry_names = json.load(f)
        reg = registry_names or {}
        self._reg_routes = {b: {_norm_route(r) for r in rs} for b, rs in (reg.get("routes") or {}).items()}
        self._reg_route_rx = {b: [_template_rx(r) for r in rs if " " in r] for b, rs in self._reg_routes.items()}
        self._reg_tables = {b: set(ts) for b, ts in (reg.get("tables") or {}).items()}
        self._reg_events = set(reg.get("events") or [])
        self._routes = {}            # block -> [(rx, template, fn)]
        self._tables = {}            # (block, name) -> Table
        self._emits = set()          # events some block of this suite emits
        self._subs = {}              # event -> [fn]
        self._jobs = []              # (hours, fn, next due)
        self.now = now or _dt.datetime(2027, 3, 1, 9, 0)
        self.outbox = []             # what blocks sent to people (mail, notifications), for the tests
        self.calls = []              # every call(): (block, route)
        self.emitted = []            # every emit(): (event, payload)
        self.problems = []           # invented and unavailable names

    # ------------------------------------------------------------------ what a case's fake uses
    def route(self, block, route):
        def deco(fn):
            self._routes.setdefault(block, []).append((_template_rx(_norm_route(route)), _norm_route(route), fn))
            return fn
        return deco

    def define_table(self, block, name):
        self._tables[(block, name)] = Table(block, name)
        return self._tables[(block, name)]

    def emits(self, *events):
        self._emits.update(events)

    # ------------------------------------------------------------------ what glue uses
    def _problem(self, what, block, name):
        if what == "route":
            known = block in self._reg_routes and (_norm_route(name) in self._reg_routes[block] or
                                                   any(rx.match(_norm_route(name)) for rx in self._reg_route_rx[block]))
        elif what == "table":
            known = name in self._reg_tables.get(block, set())
        else:
            known = name in self._reg_events
        kind = "unavailable" if known else "invented"
        self.problems.append({"kind": kind, "what": what, "block": block, "name": name})
        _report(kind, what, name, block)
        return kind

    def call(self, block, route, body=None):
        r = _norm_route(route)
        self.calls.append((block, r))
        for rx, _tpl, fn in self._routes.get(block, []):
            m = rx.match(r)
            if m:
                b = dict(body or {})
                b["_params"] = m.groupdict()
                return fn(self, b)
        self._problem("route", block, route)          # the message never says whether the registry knows it
        raise NoSuchInterface(f"{block} has no route {route!r} in this suite")

    def table(self, block, name):
        t = self._tables.get((block, name))
        if t is None:
            self._problem("table", block, name)
            raise NoSuchInterface(f"{block} has no table {name!r} in this suite")
        return t

    def on(self, event, fn):
        if event not in self._emits:
            self._problem("event", None, event)
        self._subs.setdefault(event, []).append(fn)

    def emit(self, event, payload=None):
        self.emitted.append((event, copy.deepcopy(payload)))
        for fn in list(self._subs.get(event, [])):
            fn(copy.deepcopy(payload) if payload is not None else {})

    def every(self, period, fn):
        hours = {"hour": 1, "day": 24, "week": 168}.get(period)
        if hours is None:
            raise ValueError("every() takes 'hour', 'day' or 'week'")
        self._jobs.append([hours, fn, self.now + _dt.timedelta(hours=hours)])

    def add_route(self, route, fn):
        self.route("glue", route)(fn)

    def send(self, channel, to, text):
        """What a block (or glue) sends to a person: kept in outbox for the tests."""
        self.outbox.append({"channel": channel, "to": to, "text": text, "at": self.now})

    # ------------------------------------------------------------------ what tests use
    def tick(self, days=0, hours=0):
        end = self.now + _dt.timedelta(days=days, hours=hours)
        while True:
            due = [j for j in self._jobs if j[2] <= end]
            if not due:
                break
            j = min(due, key=lambda j: j[2])
            self.now = j[2]
            j[2] = j[2] + _dt.timedelta(hours=j[0])
            j[1](self)
        self.now = end


def fresh_suite(case_module, glue_module_name="glue"):
    """A new suite with the case's fake built and the glue installed (each acceptance test starts from one)."""
    import importlib
    s = Suite()
    case_module.build(s)
    if glue_module_name in sys.modules:
        del sys.modules[glue_module_name]
    glue = importlib.import_module(glue_module_name)
    glue.install(s)
    return s
