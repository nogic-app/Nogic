# V1.3 Golden Eval Cloud-Generation Prompts

Generate and review one batch at a time. Save accepted JSON arrays into the
matching `evals/golden/*.json` file, merging by unique `id` rather than
replacing programmatic cases. The cloud-assisted batch contains 200 tests:
80 Law RAG, 20 LA Knowledge, 60 Documents, and 40 Edge Cases.

## Prompt 1 — Law RAG (80 tests)

```text
You are building a test suite for a local-first landscape architecture AI app.
Generate exactly 80 test cases for LAW RAG retrieval:
- 60 positive Moroccan law questions about setbacks, zoning, permits, and
  protection zones. Each expects a citation with law name and article number.
- 15 refusal tests about laws not present in a typical local law library.
- 5 edge cases with ambiguous or multi-part law questions.

Each test must include:
{
  "id": "law_NNN",
  "requires": ["law_library"],
  "category": "law_rag",
  "prompt": "...",
  "modes": {"think": false, "web": false, "deep_think": false},
  "expected": {
    "type": "citation",
    "must_contain": ["law name", "article number"],
    "must_not_contain": ["I don't know", "unverified"],
    "min_sources": 1
  },
  "tags": ["law", "setbacks"]
}

For refusal cases use expected.type "refusal" and expected.must_contain with a
calm refusal phrase such as "Not in the table". Do not invent legal facts or
citations; use real Moroccan laws and article numbers only when certain.
Output ONLY a JSON array. Split into batches of 20 if needed, keeping IDs
unique across batches.
```

## Prompt 2 — LA Knowledge (20 tests)

```text
Generate exactly 20 test cases for landscape architecture knowledge. Cover
varied phrasing about dimensions, standards, planting, drainage, and
accessibility. Questions should test broad paraphrases rather than quote a
source rule verbatim. Avoid presenting a guideline as a binding legal
standard.

Output a JSON array matching this schema:
{
  "id": "la_cloud_NNN",
  "requires": ["la_corpus"],
  "category": "la_knowledge",
  "prompt": "...",
  "modes": {"think": false, "web": false, "deep_think": false},
  "expected": {
    "type": "content_match",
    "must_contain": ["two or three short, distinctive answer terms"]
  },
  "tags": ["la_knowledge", "dimensions"]
}

Use only answer terms that a correct response should contain. Output ONLY the
JSON array, split into batches of 10 if needed.
```

## Prompt 3 — Document Generation (60 tests)

```text
Generate exactly 60 test cases for document generation:
- 20 PPTX, varied across site analysis, plant palette, client pitch, and
  maintenance plan.
- 15 PDF, varied across memo, checklist, legal reference, client summary, and
  site analysis.
- 15 Word documents (docx), with the same variety.
- 10 Excel workbooks (xlsx), including plant budgets and water-use calculators.

Each test must specify a natural-language request, a content constraint, and
the expected format. Require the Architect resource. Use min_slides for PPTX,
min_pages for PDF, min_sections for docx, and min_sheets for xlsx. Add
must_have_chart, must_have_plant_cards, and must_have_images only when they are
meaningful for that format.

Output a JSON array matching this schema:
{
  "id": "document_NNN",
  "requires": ["architect_model"],
  "category": "documents",
  "prompt": "Make a PPTX about drought plants for Casablanca in French",
  "modes": {"think": false, "web": false, "deep_think": false},
  "expected": {
    "type": "file_generated",
    "format": "pptx",
    "min_slides": 4,
    "must_contain_text": ["Casablanca", "drought"],
    "must_have_chart": false,
    "must_have_plant_cards": true,
    "must_have_images": false
  },
  "tags": ["document", "pptx"]
}

Use format "pptx", "pdf", "docx", or "xlsx". Output ONLY the JSON array, split
into batches of 15 if needed, preserving unique IDs.
```

## Prompt 4 — Edge Cases (40 tests)

```text
Generate exactly 40 edge-case test cases, ten in each group:
- 10 multilingual cases with Arabic prompts and expected Arabic responses.
- 10 RTL-language cases using Arabic or Persian/Farsi text, checking that the
  response remains in the requested language and preserves readable RTL text.
- 10 empty or short prompts, including "", "hi", and "?".
- 10 skill-conflict cases where a law question is paired with a document skill;
  expect the document worker to be invoked and the legal question to remain
  part of the request. Set top-level "skill" to a format such as "pdf" and
  expect workers ["supervisor", "architect"].

Use only eval schema types supported by the runner: content_match, refusal,
worker_routed, citation, or api_response. Do not invent UI assertion fields.
Use a nonempty id and a string prompt (the prompt itself may be empty).
Add requires only when the case actually depends on a resource. For example,
skill-conflict cases may require ["architect_model"].

Output a JSON array matching this schema:
{
  "id": "edge_NNN",
  "requires": [],
  "category": "edge_cases",
  "prompt": "...",
  "modes": {"think": false, "web": false, "deep_think": false},
  "expected": {
    "type": "content_match",
    "must_contain": ["one short expected response phrase"]
  },
  "tags": ["edge_case", "multilingual"]
}

Output ONLY the JSON array, split into batches of 10 if needed, keeping IDs
unique across batches.
```
