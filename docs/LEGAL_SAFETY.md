# Legal Safety Audit

**Audit date:** 2026-11-08  
**Project license:** GNU GPL-3.0; see [LICENSE](../LICENSE).  
**Scope:** Locked npm dependencies, the Python sidecar requirements and their
installed dependency closure, locked Cargo dependencies, and bundled fonts and
images in `Nogic/src/assets/` and `Nogic/src-tauri/icons/`.

This is a repository-level license inventory, not legal advice. License fields
and upstream notices should be rechecked before a release, especially when
dependencies or bundled assets change.

## Summary

| Category | Result | Findings |
|---|---|---|
| NPM | **SCOPED FLAG RESOLVED** | `react-leaflet` and `@react-leaflet/core` were removed; the map now uses `leaflet` directly (BSD-2-Clause). `caniuse-lite` declares CC-BY-4.0 and requires attribution if redistributed. |
| Python | **SCOPED FLAGS RESOLVED** | PyMuPDF and its `pymupdf-layout` / `pymupdf4llm` dependencies were removed. PDF text extraction uses `pypdf` (BSD-3-Clause); OCR rendering uses `pdfplumber` (MIT), with its permissively licensed transitive PDFium dependency. `python-bidi` is LGPL-licensed. |
| Rust | **PASS — with metadata note** | No forbidden dependency license was found among 584 Cargo metadata packages. The two `BSL-1.0` crates use the permissive Boost Software License, not the Business Source License. The local `nogic` crate has no Cargo `license` field; the repository root contains the GPL-3.0 license. |
| Assets | **OFL NOTICE ADDED** | No bundled Calibri/Segoe font files or stock photos were found in the audited asset folders, and no named ISO/DIN/NF/EN/Neufert text was found in the checked data/docs. The UI font folder now includes all four font copyright notices and the SIL OFL 1.1 text. |

## Audit evidence

### NPM

- Ran `npm ls --all` in `Nogic/`; it completed successfully.
- Removed `react-leaflet` and `@react-leaflet/core` from the manifest and lock;
  `leaflet` remains as the direct BSD-2-Clause map library.
- The prior lockfile audit found no GPL-2.0-only, SSPL, Business Source
  License, Commons Clause, Elastic, PolyForm, 4-clause BSD, non-commercial, or
  research-only identifier.
- `caniuse-lite` declares CC-BY-4.0. Preserve attribution if its material is
  included in a distributed artifact. MPL-2.0 packages also occur in the
  locked graph; retain their notices and source availability for covered
  modifications.

### Python

- Removed `pymupdf==2.0`, `pymupdf-layout==2.0`, and `pymupdf4llm==2.0` from
  the workspace and system Python environments.
- Added `pypdf==7.0.0` (BSD-3-Clause) for text extraction and page counts and
  `pdfplumber==0.11.10` (MIT) for on-demand OCR page rendering. The installed
  `pdfplumber` closure includes `pdfminer.six`, Pillow, and `pypdfium2`;
  `pypdfium2` declares BSD-3-Clause, Apache-2.0, and dependency licenses.
  The PyInstaller spec includes `pypdfium2` so its standard hook collects the
  PDFium runtime assets. Preserve the applicable transitive notices in release
  materials.
- No GPL-2.0-only, SSPL, Business Source License, Commons Clause, Elastic,
  PolyForm, 4-clause BSD, non-commercial, or research-only identifier was
  found in the prior installed-dependency audit.
- `python-bidi==0.6.7` is LGPL-licensed. Preserve its license notices and
  applicable relinking/source obligations.
- The Scribe worker adds `faster-whisper==1.2.1` (MIT) with CTranslate2
  (MIT), Hugging Face Hub (Apache-2.0), tokenizers (Apache-2.0), ONNX Runtime
  (MIT), and PyAV (BSD-3-Clause). The OpenAI Whisper weights and the Silero VAD
  model download by faster-whisper are MIT-licensed, so they remain compatible
  with Nogic's GPL-3.0 distribution. Whisper weights are fetched at the user's
  request and cached outside the installer at
  `%APPDATA%/com.nogic.app/models/whisper`.

The pip inventory reflects the currently selected Python environment; the
repository's pinned manifest remains the source of the direct dependency set.

### Rust / Tauri

- Ran `cargo tree --locked -e normal,build` and
  `cargo metadata --locked --all-features --format-version 1`.
- Reviewed **584** Cargo metadata packages, including platform-specific crates.
  No GPL-2.0-only, SSPL, Business Source License, Commons Clause, Elastic,
  PolyForm, 4-clause BSD, non-commercial, or research-only license was found.
- `clipboard-win` and `error-code` report `BSL-1.0`, the **Boost Software
  License 1.0** (permissive), not the Business Source License.
- `r-efi` offers MIT/Apache-2.0 alternatives alongside LGPL-2.1-or-later.
- The project crate's Cargo metadata does not declare a license; the top-level
  `LICENSE` identifies the project as GPL-3.0.

### Bundled assets

- `Nogic/src/assets/` contains three Nogic logo PNGs and four UI WOFF2 fonts.
  `Nogic/src-tauri/icons/` contains generated app-icon variants. The reviewed
  imagery is logo/icon artwork; no stock-photo assets were found.
- No `.ttf`, `.otf`, or other Calibri/Segoe font files are bundled in the
  audited asset folders. `backend/memo_docx_components.py` names "Segoe UI"
  as a font for generated Word documents; this is a font-family reference,
  not a bundled font file.
- No named ISO, DIN, NF, EN, or Neufert raw text was found in `backend/data/`
  or `docs/`. This check used filenames and searchable repository text; it did
  not OCR every PDF. The data folder includes Moroccan law PDFs, which were
  outside the named standards-content check.
- Upstream Google Fonts OFL files identify all four bundled UI families as
  SIL Open Font License 1.1. `Nogic/src/assets/fonts/OFL.txt` now includes
  their copyright notices and the OFL 1.1 text:

  | Bundled font | License | Upstream license notice |
  |---|---|---|
  | Instrument Sans | SIL OFL 1.1 | [Google Fonts OFL.txt](https://github.com/google/fonts/blob/main/ofl/instrumentsans/OFL.txt) |
  | Inter | SIL OFL 1.1 | [Google Fonts OFL.txt](https://github.com/google/fonts/blob/main/ofl/inter/OFL.txt) |
  | Plus Jakarta Sans | SIL OFL 1.1 | [Google Fonts OFL.txt](https://github.com/google/fonts/blob/main/ofl/plusjakartasans/OFL.txt) |
  | Outfit | SIL OFL 1.1 | [Google Fonts OFL.txt](https://github.com/google/fonts/blob/main/ofl/outfit/OFL.txt) |
  | Amiri | SIL OFL 1.1 | `backend/data/fonts/OFL.txt` (included) |

- `backend/data/fonts/Amiri-Regular.ttf` is accompanied by
  `backend/data/fonts/OFL.txt`, which contains SIL OFL 1.1. The shared UI
  `OFL.txt` is in the same folder as all four WOFF2 files and should be
  retained when they are redistributed.

## Yellow flags and release handling

| Item | License / evidence | Handling |
|---|---|---|
| `python-bidi` | LGPL | Retain notices and comply with applicable LGPL requirements. |
| `caniuse-lite` | CC-BY-4.0 | Preserve attribution if redistributed. No CC-BY-SA or ODbL dependency was identified in the checked npm lockfile. |
| `pdfplumber` rendering closure | MIT / BSD-3-Clause / Apache-2.0, including `pypdfium2` and its bundled PDFium components | Retain applicable upstream and component notices in the comprehensive third-party license inventory. |
| Cargo crate `nogic` | Cargo `license` field absent | Keep the top-level GPL-3.0 notice; consider declaring the license in Cargo metadata in a future manifest change. |

The flagged dependency replacements and UI-font notice are now complete.
The About-page checklist and comprehensive `THIRD_PARTY_LICENSES.md` work
remain open; those release tasks still need a full dependency/license inventory.
