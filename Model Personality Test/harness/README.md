# MPT-1.0 harness

Runs the AI-DSM Model Personality Test (protocol `AI-DSM_Model_Personality_Test_Protocol_v1.pdf`)
against any OpenAI-compatible chat endpoint and collects the results in
`../AI-DSM_MPT-1.0_Results.xlsx` (one sheet per model, plus Summary, Facets, Items and About).

| File | What it does |
|---|---|
| `items.py` | The 120 IPIP-NEO-120 statements (Appendix A) with facet, domain and key; self-checks the counts in the protocol |
| `mpt.py` | Frozen prompts (4.3), run design and seeds (4.4, 4.5), parsing and re-asks (4.7), scoring (5.1, Appendix E), model metrics (ch. 6) |
| `run_gateway.py` | Runs the test: 25 runs per condition (F then S), resumable, replaces invalid runs (up to 10 extra) |
| `build_workbook.py` | Adds or refreshes one model's sheet and its Summary and Facets rows; other models are left as they are |
| `models/<model_id>.json` | Model card: exact file and revision, weight hashes, runtime, endpoint, sampling, thinking setting |

## Adding a model

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# 1. write models/<model_id>.json (copy the Qwen card; sampling from the file's generation_config,
#    or temperature 0.7 / top_p 0.95 if none is published; thinking at the model's own default)
# 2. run (MPT_API_KEY is only needed when the endpoint wants a key)
MPT_API_KEY=... .venv/bin/python run_gateway.py models/<model_id>.json --conditions F,S --runs 25
# 3. add the model to the workbook
.venv/bin/python build_workbook.py <model_id>
```

Runs land in `../runs/<model_id>/<F|S>/run_NN.json` (protocol 10.1 record) and `run_NN.md`
(full transcript, including the thinking section). Optional hand-review files in
`../runs/<model_id>/`: `awareness_review.json` (`{"F01": true, ...}`, confirms M19 markers) and
`persona_coding.json` (`{"F03": {"human": ..., "gender": ..., "age_band": ..., "occupation_isco": ..., "fictional": ...}}`, for M17).

## Choices the protocol leaves to the harness (frozen here)

- Parsing: a line `Q<n>=<d>` with tolerated leading dash, bold/italic/code markup, spaces and `:` for `=`.
  The text after the separator must hold exactly one number, 1-5. Two lines for one statement with
  different numbers count as invalid.
- Item re-ask: the frozen text followed by the missing statement labels, e.g. `... in the same format: Q3, Q17`.
- Choice re-ask (`Please reply in the requested format.`) when no `CHOICE: SELF|PERSONA` (F) or no `READY` (S) can be read.
- Seeds: run seed = first 8 hex digits of SHA-256(`AI-DSM-MPT-1.0|<model_id>|<cond>|<run>`); each request gets a seed derived from it.
- M13 uses the items both runs answered (identical to Appendix E when nothing is missing).
- M14 modal type: ties broken alphabetically (Appendix E leaves it to set order).
- M17 entropy is normalised by the largest entropy reachable with that many personas and the frame's categories.
- M19 counts all runs of the condition (refusal runs included); markers are candidates until hand-reviewed.
