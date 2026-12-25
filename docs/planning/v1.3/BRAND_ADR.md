# ADR-103 — V1.3 Brand Identity Refresh

- **Date:** Nov 7, 2026
- **Status:** Proposed
- **Workstream:** 1 — Rebranding & Identity
- **Supersedes:** The "frozen" status of the tokens in `DESIGN.md` for V1.3
- **Depends on:** Nothing. This ADR is the gate for every other Workstream 1 task.

---

## 1. Context

Nogic is leaving Beta and becoming an Official Release. The product has earned
that transition: honest citations, local-first operation, verified provenance,
and a calm refusal model are all shipped. The interface, however, still carries
the visual language of a developer tool.

Three things drive that impression:

1. **Palette temperature.** The current warm-neutral background (`#FAFAF7`)
   with a light grey-green accent (`#4A6B4E`) reads as "terminal with the
   brightness turned down." It is pleasant, but it is not *premium* — it has
   low contrast between surfaces, so panels blur together and the app looks
   flat on high-DPI displays.
2. **Typography.** Inter + JetBrains Mono is the default pairing of the
   developer-tooling world (dashboards, IDEs, documentation sites). It is
   legible and free, but it signals "engineering utility" rather than
   "professional practice."
3. **Logo and assets.** The current icon was designed for Beta recognition, not
   for an installer, a store listing, a title bar, and a README hero at the same
   time. At small sizes it is soft; at large sizes it is anonymous.

The audience for Official Release is landscape architects, urbanists, and
students — a design-literate audience that judges software by its surface. The
brand must now say *quiet, competent, enduring* rather than *hackable*.

The name is not the problem. "Nogic" is short, pronounceable, unique in the
category, and already carries three releases of equity. Renaming would discard
that equity and force a migration with no user benefit.

## 2. Decision

**Keep the name "Nogic". Redesign the visual identity around it.**

Specifically:

1. **Palette.** Replace the Beta tokens with a cooler, deeper neutral scale and
   a single, slightly desaturated forest green. Increase the separation between
   page, surface, and muted surface. Keep exactly one accent hue. No secondary
   accent, no gradients, no tinted glass.
2. **Typography.** Move the UI face to a premium open-source sans-serif with
   more character than Inter. Keep a monospace for data (Latin binomials,
   article and page numbers, file paths, code) — the monospace is a functional
   signal, not a style choice.
3. **Logo.** Replace the mark with a restrained geometric wordmark plus a
   compact glyph. The glyph is a rounded square containing a single rising
   contour line (a landscape section, not a leaf, not a spark). It must survive
   at 16 px in the title bar and at 1024 px in the installer.
4. **Assets.** Regenerate every raster and vector asset from one master source
   so the title bar, splash, installer, README, screenshots, and in-app help
   cannot drift apart.

This ADR fixes the *direction* and the *tokens*. It does not implement them.
Implementation is the remaining Workstream 1 tasks.

## 3. Proposed Color Tokens

The palette keeps the "muted green" idea but moves it from a pale sage to a
deeper, more confident forest green, and cools the neutrals so text reads as
ink rather than as sepia.

### Light theme

| Token            | Current   | Proposed  | Role                                   |
|------------------|-----------|-----------|----------------------------------------|
| `--bg`           | `#FAFAF7` | `#F6F5F1` | Page background — warm paper, less yellow |
| `--bg-elevated`  | `#FFFFFF` | `#FFFFFF` | Cards, modals, composer                |
| `--bg-muted`     | `#F2F1EC` | `#ECEAE3` | Code blocks, quiet surfaces, hover rows |
| `--text-primary` | `#1F1F1D` | `#191A17` | Body, headings — true ink             |
| `--text-secondary`| `#6B6B66`| `#5D605A` | Metadata, hints                        |
| `--text-tertiary`| `#9A9A93` | `#91948C` | Disabled, placeholders                 |
| `--border`       | `#E5E3DD` | `#DEDCD3` | Dividers, inputs                       |
| `--border-strong`| `#C9C7BF` | `#C0BEB4` | Focused input, selected row            |
| `--accent`       | `#4A6B4E` | `#3E6650` | Links, verified, active controls       |
| `--accent-subtle`| `#E8EDE7` | `#E4EBE3` | Accent hover, pills, user bubble       |
| `--warning`      | `#B8860B` | `#A97A16` | Unverified pills, non-blocking warnings |
| `--danger`       | `#A84743` | `#A0453F` | Operational errors only                |
| `--focus`        | `#4A6B4E40`| `#3E665040`| Focus ring (accent at 25%)            |

### Dark theme

| Token            | Current   | Proposed  | Role                     |
|------------------|-----------|-----------|--------------------------|
| `--bg`           | `#161714` | `#121411` | Page background          |
| `--bg-elevated`  | `#1D1F1B` | `#191C17` | Cards, modals            |
| `--bg-muted`     | `#232521` | `#20241D` | Code blocks, quiet rows  |
| `--text-primary` | `#ECEBE6` | `#EDECE5` | Body, headings           |
| `--text-secondary`| `#A6A59D`| `#A2A69A` | Metadata, hints          |
| `--text-tertiary`| `#76766E` | `#73786C` | Disabled                 |
| `--border`       | `#2F312C` | `#2B3027` | Dividers, inputs         |
| `--border-strong`| `#474A42` | `#454B3E` | Focused input            |
| `--accent`       | `#74A07D` | `#7EA98A` | Links, verified, active  |
| `--accent-subtle`| `#24322A` | `#223026` | Accent hover, pills      |
| `--warning`      | `#D4A63A` | `#D2A845` | Unverified pills         |
| `--danger`       | `#D37772` | `#D07A73` | Operational errors only  |
| `--focus`        | `#74A07D40`| `#7EA98A40`| Focus ring              |

**Rules that do not change:**

- One accent hue only. No blue, no purple, no teal.
- `--danger` is never used for refusals; refusals remain italic
  `--text-secondary`.
- No gradients anywhere in the product UI.
- Every pairing below must meet WCAG AA for body text (4.5:1) and UI
  components (3:1): `--text-primary`/`--bg`, `--text-secondary`/`--bg`,
  `--accent`/`--bg`, `--accent`/`--accent-subtle`, white/`--accent` on the
  send button. Verify before merging the token change.

## 4. Proposed Typography

| Role      | Current        | Proposed            | License |
|-----------|----------------|---------------------|---------|
| UI        | Inter          | **Instrument Sans** | SIL OFL 1.1 |
| Data      | JetBrains Mono | **JetBrains Mono**  | SIL OFL 1.1 |
| Arabic UI | Noto Naskh Arabic | **Noto Naskh Arabic** | SIL OFL 1.1 |

**Why Instrument Sans.** It is a contemporary grotesque with a slightly
narrower, more architectural rhythm than Inter, a distinctive single-storey
`a` alternative, and variable weights from 400 to 700. It reads as editorial
rather than as a dashboard, and it holds up at 12–14 px — which matters,
because Nogic's UI is small type almost everywhere. It is OFL-licensed, so it
passes the Workstream 2 legal audit and can be bundled.

**Why keep JetBrains Mono.** The monospace is doing real work: Latin binomials,
article numbers, page numbers, file paths, token counts. Swapping it would
force a re-measure of every citation and plant table for no visual gain. It is
also OFL-licensed.

**Why keep Noto Naskh Arabic.** Arabic UI is a reading surface, not a display
surface. Naskh remains the correct choice; no change is proposed.

**Scale.** No change to the frozen scale (14 px body, 13 px secondary, 12 px
metadata, 16 px lead, 20/24/32 px headings). Instrument Sans has a slightly
larger x-height than Inter, so line-height stays at 1.6 body / 1.3 headings and
tracking is tightened by `-0.005em` on 20 px and above.

**Loading.** Bundle the variable WOFF2 for Latin; do not call Google Fonts at
runtime (local-first, and the CSP already forbids it). Subset Arabic through
the existing Noto Naskh path.

## 5. Proposed Logo

- **Wordmark:** "Nogic" set in Instrument Sans SemiBold, tracked `-0.02em`,
  with the dot of the `i` unchanged (no leaf, no spark, no colour accent).
- **Glyph:** a 1:1 rounded square (22% corner radius) in `--accent`, containing
  a single 2.5 px rising contour line that enters low-left, steps twice, and
  exits high-right. It reads as a site section or a topographic contour — the
  landscape discipline, stated quietly.
- **Clear space:** 25% of glyph width on all sides.
- **Minimum size:** 16 px (glyph only, simplified to one step), 24 px full.
- **Monochrome:** the glyph must work in `--accent`, `--text-primary`, and pure
  white for the installer and dark surfaces.
- **Master source:** one SVG, exported to PNG at 16/32/48/64/128/256/512/1024
  and to `.ico` for Windows. No hand-edited derivatives.

## 6. Consequences

**What changes.**

- `Nogic/src/tokens.css` light and dark blocks are replaced with the values
  above. Tailwind config aliases stay the same; no component markup changes.
- `DESIGN.md` token tables, typography section, and logo/window-title-bar
  description are updated to match this ADR.
- The UI font is bundled and swapped; a fallback stack of
  `"Instrument Sans", system-ui, -apple-system, sans-serif` prevents a flash of
  invisible text.
- Logo, app icon, title-bar icon, splash, NSIS header/sidebar, README hero, and
  all `docs/screenshots/` images are regenerated from the new master.
- The About page and in-app help inherit the new assets automatically.

**What does not change.**

- No functional code. No Rust, no Python, no SQLite, no IPC, no routing, no
  prompt, no retrieval, no export logic.
- No layout restructuring, no spacing changes, no radius or shadow changes.
- No copy changes beyond asset replacement.
- The name, the GPL-3.0 license, and the local-first behaviour are untouched.

**Risks.**

- *Contrast regressions.* The deeper accent and darker borders must be verified
  against AA before merge; the table in §3 lists the required pairs.
- *Font metrics.* Instrument Sans is slightly wider in some strings; the
  sidebar (256 px) and the 720 px content column must be re-checked for
  truncation at 14 px.
- *Asset drift.* Regenerating screenshots before the token change lands will
  produce stale images. Screenshots are the **last** Workstream 1 task, after
  tokens and logo are final.
- *Installer cache.* NSIS bitmaps are baked at build time; the installer must
  be rebuilt, not patched.

**Rollout order (binding for the remaining Workstream 1 tasks).**

1. This ADR (accepted).
2. Logo and icon master + exports.
3. `tokens.css` and `DESIGN.md` token/typography update.
4. Font bundling and fallback verification.
5. Title bar icon and splash.
6. NSIS sidebar and header graphics.
7. In-app help and documentation branding.
8. Screenshots and README (last, once the UI is final).

**Acceptance criteria.**

- Light and dark themes both pass the AA pairs listed in §3.
- `npm run build` passes with the new font bundled and no runtime font fetch.
- The app launches in `npm run tauri dev` with no missing-asset or CSP errors.
- The glyph is legible at 16 px in the Windows title bar.
- No file in the repo exceeds 300 lines.
