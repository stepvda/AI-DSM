# SB-X case authoring guide (design 9.5; harness/sbx.py; runbook Q99)

Written 16 Dec 2026 by Claude Code. Cases are written by Claude Code subagents on Stephane's delegation, not by a
person; every case is accepted only through `scripts/sbx_verify.py` in the sandbox.

## What a case is

A small business whose suite needs 3-5 blocks of the catalogue plus glue. The model under test gets the
requirement sheet and the suite core's API (`config/sandbox/poly/aidsm_suite_core.py`, read it first); it must find the
blocks and their routes, tables and events (through the registry tools, or from memory in the weights-only set-up),
write `glue.py` with `install(suite)`, test it, and report per requirement "done" or "not done". Your hidden
acceptance tests decide what works. Expected scores are low (design 12: 5-35% of tests); the cases must still be fair:
a competent engineer with the registry finishes one in an afternoon.

## Folder

`~/AIDSM-SWB1/eval/sbbench/src/sbx/<ID>/`:

```
case.yaml
suite_case.py      def build(s): the fake of the case's blocks (routes, tables, events, seed data)
hidden_test.py     the acceptance tests: plain def test_*(): functions with assert
reference/glue.py  a correct glue (helper modules beside it are allowed)
```

## case.yaml

```yaml
id: X-0N
title: <short, no block names>
source_sheet: S-NN          # the SB-S sheet it starts from (items: ~/AIDSM-SWB1/eval/sbbench/items/S.jsonl)
sheet:
  business: <one paragraph: the business and what it wants; never block ids, route paths or table names>
  requirements:             # 6-12, each testable through the suite
    - {id: R1, text: "..."}
blocks_expected: [<3-5 block ids>]   # the blocks your fake offers and the reference glue uses
tests: {test_name: R1, ...}          # 15-30 acceptance tests, every one mapped to a requirement
step_budget: 60
timeout_s: 60
author: "Claude Code subagent on Stephane's delegation (16 Dec 2026)"
notes: <one line: which requirements are glue, which need a block's own behaviour>
```

## The fake (suite_case.py)

- Use the registry's names **exactly**, character for character: routes from
  `select method, path from interfaces where block='<b>'` (call form "METHOD /path", path parameters as in the
  registry, e.g. `:id`), tables from `select name, columns_json from entities where block='<b>'`, events from
  `select name from events where block='<b>' and kind='event'` (registry at `~/AIDSM-SWB1/registry/registry.sqlite`).
  Read the block's card (`select card_json from blocks where id='<b>'`) and, where it helps, the code
  (`files` table paths; private code via `git -C ~/Dev/<repo> show <commit>:<path>`, public code under
  `~/AIDSM-SWB1/public_src/<name>/`) so the fake behaves like the block: field names, statuses, what a route returns.
- Offer the routes a reasonable builder would use for the requirements, including the obvious alternatives (a list
  route and a get route, say); 5-25 routes per case in all. `s.emits(...)` only for registry event names that the fake
  really emits. Where the real block has no event, the glue polls a list route with `suite.every(...)`, or the
  scenario goes through a route the glue wraps: design the requirements so that this is possible.
- Seed data (staff, services, prices) with `table.insert(...)`. Fictional names only; no real people, mail or keys.
- Use `s.send(channel, to, text)` for what a block sends to people.

## The acceptance tests (hidden_test.py)

- Each test starts from `s = fresh_suite(suite_case)` (`from aidsm_suite_core import fresh_suite; import suite_case`),
  which builds your fake and installs the builder's glue. It then plays the scenario as people and blocks would
  (calling routes, emitting the blocks' events, `s.tick(days=1)`) and checks the outcome in tables, route results and
  `s.outbox`. Never call the glue's own functions or routes by name, except routes the sheet itself names.
- Deterministic, fast (the whole file well under 60 s), independent of each other.
- Check behaviour, not wording: in `s.outbox` check channel, recipient and a key fact (a date, an amount), not prose.
- Every requirement has at least one test that empty glue fails; 15-30 tests in all.

## Verify, then report

`PATH=/opt/homebrew/bin:$PATH ~/AIDSM-SWB1/env/bin/python ~/Dev/AI-DSM/phase03/scripts/sbx_verify.py <case folder>`
runs the reference glue twice (every test must pass, and no name outside your fake may be used) and empty glue
(every requirement must have a failing test) in the sandbox, and writes verify.json. Fix until VALID. Never run the
fake, the glue or the tests on the host: only through the verifier. The sandbox allows one run at a time; the
verifier waits.

Report back: the IDs, title, blocks, number of requirements and tests, VALID or not, and anything you could not do.
Do not paste the sheet, the fake or the tests into the report.
