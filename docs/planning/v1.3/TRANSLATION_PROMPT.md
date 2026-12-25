# Nogic UI Translation Prompt

Use this prompt once for each target language. Replace the bracketed language
details, then paste the complete contents of `Nogic/src/locales/en.json` where
indicated.

Target language options:

| Locale code | Language |
|---|---|
| `zh` | Chinese (Simplified) |
| `de` | German |
| `tr` | Turkish |
| `ru` | Russian |
| `it` | Italian |
| `id` | Indonesian |
| `hi` | Hindi |
| `fa` | Persian |
| `ja` | Japanese |
| `ko` | Korean |
| `nl` | Dutch |
| `pl` | Polish |
| `vi` | Vietnamese |

---

Translate the Nogic application interface from English into **[TARGET
LANGUAGE NAME]** (locale code: **[LOCALE CODE]**).

## Required output

Return only one complete, valid UTF-8 JSON object. Do not wrap it in Markdown
fences or add notes before or after it. Use this exact nested JSON schema:

```json
{
  "sectionName": {
    "translationKey": "Translated string"
  }
}
```

Translate the string values only. Preserve every section, key, nesting level,
and value type from the source. Do not add, remove, rename, or reorder keys.
Do not shorten the JSON or replace any section with an ellipsis.

## Translation rules

- Preserve placeholders exactly, including `{name}`, `{{name}}`,
  `{{count}}`, and any other brace-delimited values.
- Keep product names, model names, commands, URLs, file paths, code, legal
  abbreviations, and technical terms untranslated when that is clearest.
  Preserve terms such as Nogic, Ollama, GBIF, Open-Meteo, OSMnx, CC BY 4.0,
  and UI command names.
- Preserve punctuation, numerals, units, and markup where their meaning
  depends on them. Do not translate JSON keys or interpolate placeholder
  values into the text.
- Use a clear, respectful register: formal for European languages; natural
  and appropriately polite for other languages. Prefer concise, calm wording
  consistent with a professional landscape-architecture application.
- Keep terminology consistent throughout the file. Do not invent claims,
  features, or legal meaning.
- Ensure all quotation marks, backslashes, and line breaks are correctly
  escaped so the result parses as JSON.

## Source file

Paste the entire current contents of `Nogic/src/locales/en.json` below this
line, without changing its keys or structure:

[PASTE THE COMPLETE en.json CONTENT HERE]
