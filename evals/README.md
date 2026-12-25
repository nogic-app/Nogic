# V1.3 Golden Evaluation Harness

This directory contains the runner and scoring/reporting infrastructure.
Golden cases are generated in two batches: 200 programmatic cases grounded in
the app's local data and 200 cloud-assisted cases. The 400 cases include 80
each for Law RAG, Plant RAG, and LA Knowledge; 60 Documents; 40 Routing; 20
External APIs; and 40 Edge Cases.

## Test schema

Each entry in a `golden/*.json` file is a JSON object:

```json
{
  "id": "law_001",
  "pack": "data_dependent",
  "requires": ["law_library"],
  "category": "law_rag",
  "prompt": "The user prompt to send to Nogic",
  "modes": {
    "think": false,
    "web": false,
    "deep_think": false
  },
  "expected": {
    "type": "citation",
    "must_contain": ["required text"],
    "must_not_contain": ["forbidden text"],
    "min_sources": 1
  },
  "pass_threshold": 0.9,
  "tags": ["law", "retrieval"]
}
```

`id`, `category`, `prompt`, `modes`, and `expected.type` are required.
`pack` is optional and defaults to `universal`; use `data_dependent` for tests
that need a fixture or local law/plant/city data.
`requires`, `pass_threshold`, and `tags` are optional. `requires` is an array
containing any of `law_library`, `plant_table`, `la_corpus`, `internet`,
`scout_model`, or `architect_model`. The runner checks these resources before
invoking the chat pipeline. A case with any unavailable requirement is reported
as skipped, not failed. `skip_for_models` optionally lists model names for
which a case is skipped; the current evaluation supervisor model is
`qwen3:1.7b`. `expected.type` supports:

- `citation`: required and forbidden text plus a minimum source count.
- `refusal`: a recognized refusal phrase and no `[Loi` or `[Article` citation
  marker.
- `content_match`: all `must_contain` strings must appear.
- `file_generated`: a generated file must exist and satisfy the file checks.
- `worker_routed`: check workers observed in `worker_step` events.
- `api_response`: check response markers and attribution.

Document cases use `expected.type: "file_generated"` and may specify:

```json
{
  "format": "pptx",
  "min_slides": 4,
  "must_contain_text": ["Rabat"],
  "must_have_chart": true,
  "must_have_plant_cards": false,
  "must_have_images": true
}
```

Generated-file scoring checks that the file exists, is larger than 20 KB, has
the requested format/structure, and contains the requested text. It extracts
text and page counts from PDFs, headings from Word files, and cell contents,
sheet counts, and charts from Excel workbooks. PPTX image/chart/plant-card flags
are additional pass conditions. Chart detection accepts native chart shapes or
PNG images labeled with chart/graph metadata; plant-card detection looks for a
picture on a slide with plant-related text.

Use `min_pages` for PDFs, `min_sections` for DOCX, and `min_sheets` for XLSX.

Routing cases use `expected.type: "worker_routed"`:

```json
{
  "skill": "pptx",
  "workers_invoked": ["supervisor", "architect"],
  "workers_not_invoked": ["scout", "scribe"],
  "workers_order": ["supervisor", "architect"]
}
```

For document-routing tests, `skill` is a top-level case field forwarded to the
pipeline. `workers_order` is optional. API cases use
`expected.type: "api_response"`, `must_contain` for response
markers, and an optional `attribution` string or list (defaults to known
Open-Meteo, GBIF, and OpenStreetMap attributions). Site API cases may also set
`must_have_coordinates` and `must_have_map` to check the structured site data.

## Running

Run `python evals/generate_programmatic_qa.py` to generate and merge the 200
deterministic plant, LA corpus, routing, and external API cases. Prompts for the
other 200 cloud-assisted cases are in
`docs/planning/v1.3/EVAL_GENERATION_PROMPT.md`.

Validate every golden file before evaluating anything:

```powershell
python evals/validate_golden.py
python evals/run_evals.py --validate-only
```

The normal runner also validates all golden files first and refuses to start when
any test is invalid. Validation covers readable JSON, test and category fields,
file/category agreement, duplicate IDs, supported `expected.type` values, and
the allowed `modes` keys (`think`, `web`, `deep_think`, `skill`).

Run `python evals/run_evals.py` for all cases. Use `--category law_rag` to
select a category, `--id law_001` to select one case, `--pack universal` or
`--pack data_dependent` to select a pack, or `--quick` to run at most ten cases
sampled across available categories. Use `--limit N` to cap each pack at N
cases; `--pack all --limit 15` runs up to 15 cases from each pack. Eval workers
use `qwen3:1.7b` for the Supervisor setting, regardless of the app's configured
model. The default `--pack all` run reports separate pass rates for both packs.
Data-dependent runs use the fixtures in
`evals/fixtures/` in an isolated test database. Each test has a 180-second
limit. Progress is written to stderr.

The runner writes `results/<run_id>.partial.json` atomically after every
completed test. Pressing Ctrl+C finishes the current test, saves the
checkpoint, writes a partial report, and prints the resume command:

```powershell
python evals/run_evals.py --resume <run_id>
```

Resume skips test IDs that already have results. Pass `--rerun` with `--resume`
to run them again. The checkpoint survives Ctrl+C, Python exceptions, a closed
terminal, or a restart as long as the file is intact.

Pause without killing the process by creating the pause file. The current test
finishes; the next test does not start until the file is removed:

```powershell
python evals/run_evals.py --category law_rag --pause-file evals/.pause
New-Item evals/.pause
Remove-Item evals/.pause
```

The runner invokes `backend/chat_pipeline.py` in a separate process, collects
worker events and the final response, and uses a read-only SQLite connection.
It does not create chats or persist generated answers. Document output is
isolated under `%TEMP%/nogic_eval_{id}/`; an existing directory for that test
is removed before the run. Completed results are saved in
`results/{run_id}.json`, with Markdown reports in
`docs/planning/v1.3/EVAL_REPORT_{run_id}.md` and partial reports suffixed with
`_partial.md`. Reports separate invalid tests, runner errors, model failures,
and ordinary answer failures.
