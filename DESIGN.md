# Nogic — Design Brief (v0)

## Thesis
The surface is calm, quiet, typography-first — one column, generous
whitespace, a neutral palette with one muted green. A user coming from
Claude or ChatGPT feels at home immediately. Nothing announces "AI."

Provenance is on demand, not always-on. A citation is a quiet inline link;
hover or tap it and the PDF opens at the right page. A plant name is plain
text; hover it and a card shows Latin name, verified pill, source URL,
verbatim quote. A refusal reads as calm inline text, never as an error
state. The app earns trust by behaving honestly, not by looking busy.

## Tokens (V1.3)

### Color

Light theme (`:root`):

| Token            | Value             | Use                                      |
|------------------|-------------------|------------------------------------------|
| --bg             | #F6F4EC           | Main page background (Paper)             |
| --bg-side        | #EDEADF           | Sidebar surface                          |
| --bg-elevated    | #FFFFFF           | Cards, modals                            |
| --bg-muted       | #E7E4D8           | Quiet surfaces                           |
| --text-primary   | #1E2327           | Body, headings (Ink)                     |
| --text-secondary | #4F5A54           | Metadata, hints                          |
| --text-tertiary  | #5B665F           | Disabled and tertiary text               |
| --border         | #D9D5C3           | Dividers, inputs                         |
| --border-strong  | #B9B49F           | Focused input                            |
| --accent         | #3F5E45           | Forest — text, icons, links              |
| --fill           | #4A6B4E           | Leaf — buttons, toggles, active fills    |
| --accent-subtle  | #DDE6D8           | Soft green backgrounds                   |
| --on-accent      | #FFFFFF           | Foreground on existing accent controls   |
| --warning        | #7A5A0E           | Warning text and icons                   |
| --warning-bg     | #F3E8C8           | Warning backgrounds                      |
| --danger         | #A84743           | Errors only — never refusals             |
| --overlay        | rgba(30,35,39,.40) | Scrim behind dialogs                     |
| --focus          | #3F5E4540          | Forest focus ring                        |

Dark theme (`.dark`):

| Token            | Value             | Use                                      |
|------------------|-------------------|------------------------------------------|
| --bg             | #171B1E           | Main page background                     |
| --bg-side        | #1E2327           | Sidebar surface                          |
| --bg-elevated    | #242A2E           | Cards, modals                            |
| --bg-muted       | #2B3237           | Quiet surfaces                           |
| --text-primary   | #ECEBE4           | Body, headings                           |
| --text-secondary | #A9B1AB           | Metadata, hints                          |
| --text-tertiary  | #8D9791           | Disabled and tertiary text               |
| --border         | #323A3F           | Dividers, inputs                         |
| --border-strong  | #4A5459           | Focused input                            |
| --accent         | #9DBA9F           | Leaf dark — text, icons, links           |
| --fill           | #4A6B4E           | Leaf — buttons, toggles, active fills    |
| --accent-subtle  | #27342B           | Soft green backgrounds                   |
| --on-accent      | #1E2327           | Foreground on existing accent controls   |
| --warning        | #D9B15A           | Warning text and icons                   |
| --warning-bg     | #35301F           | Warning backgrounds                      |
| --danger         | #E58E88           | Errors only — never refusals             |
| --overlay        | rgba(8,10,11,.64)  | Scrim behind dialogs                     |
| --focus          | #9DBA9F40          | Leaf dark focus ring                     |

### Brand Colors

- **Forest:** `#3F5E45` — light-theme text, icons, and links.
- **Leaf:** `#4A6B4E` — button and active-state fill in both themes.
- **Sage:** `#DDE6D8` — soft green surface.
- **Paper:** `#F6F4EC` — light-theme page surface.
- **Ink:** `#1E2327` — primary text and dark-theme sidebar surface.
- **Leaf dark:** `#9DBA9F` — dark-theme text, icons, and links.

The three-layer surface architecture separates sidebar (`--bg-side`), page
(`--bg`), and elevated cards/modals (`--bg-elevated`) in both themes. Quiet
surface and semantic tokens are separate from these structural layers.

The composer's send button uses `--fill` for its background and white text in
both themes. The fill is Leaf `#4A6B4E` in both modes; do not use `--accent`
for filled controls. Text, icons, and links use `--accent`.

Existing accent-based controls use `--on-accent` for their foreground. Keep
the foreground contrasted with whichever token supplies that control's
background.

### Typography
- UI: Instrument Sans is the default face (ADR-104; user-selectable: Inter,
  Plus Jakarta Sans, Outfit). Fallback: system-ui, -apple-system, sans-serif.
- Data: JetBrains Mono (fallback: ui-monospace). Used only for Latin names,
  article numbers, page numbers, file paths, code.
- Scale: 14px body, 13px secondary, 12px metadata, 16px lead,
  20/24/32px headings. No display type over 32px.
- Line height: 1.6 body, 1.3 headings.

### Spacing
4px grid. Common: 4, 8, 12, 16, 24, 32, 48, 64.
Content column max 720px. Sidebar 256px (collapsible to 64px).

### Radius & shadow
- Radius: 6px inputs/buttons, 8px cards, 12px modals.
- Pills reserved for status badges. Primary buttons are never pill-shaped.
- Shadow: at most `0 1px 2px rgba(0,0,0,0.04)`. Quiet, never dramatic.

### Motion
- 120ms hover, 200ms open/close, 400ms page transition.
- Easing: cubic-bezier(0.2, 0.8, 0.2, 1).
- No bouncy springs. No shimmering skeletons — a single opacity pulse.

## Component conventions

### Window title bar
The frameless desktop window uses a fixed 32px title bar with the Nogic logo
on the left and Minimize, Maximize/Restore, and Close controls on the right.
The title bar is the window drag region; controls use the existing design
tokens and remain visually quiet.

### Startup splash and onboarding
The startup splash uses the page background, a centered theme-aware Nogic
wordmark, a quiet accent progress bar, and a local-only assurance at the
bottom edge. The first-run wizard uses a 40/60 split: a Leaf brand panel with
the "Cite or refuse." statement on the left and the active step, form, progress
dots, and navigation on the page surface at right. Model choices are large
selectable cards with size and capability metadata.

### User message
Right-aligned inside a rounded bubble with `--bg-muted` background. No tails.

### Assistant message
Left-aligned with no background bubble. A 32px `logo-icon.png` avatar sits in a
`--bg-muted` rounded square. Answer text uses 15px with relaxed line height;
copy, regenerate, and branch controls are quiet icons below the answer. An
optional Cached status pill uses a quiet muted surface; the optional memory
chip uses `--bg-muted` and `--border`.

### Citation
Inline quiet link. Underline on hover only. Format:
`Loi 12.90, art. 46` — law number + article, monospace. Click opens PDF
at page in system viewer (embedded pane on second click).

### Plant name
Latin binomial always monospace, neutral color. Hover/tap reveals a card:
common name, verified/unverified pill, water need, source URL + verbatim
quote, "Open in Plants" link.

### Plant results
Plant cards use an elevated, bordered rounded container. Their expandable
header shows the comparison checkbox, Latin and common names, verification,
water need, and a chevron. Expanded details show water, sun, source link, and
the verbatim quote; the comparison action sits above the group.

### Site card
The map uses a muted tile treatment with the parcel in Sage (`#DDE6D8`) and a
Leaf (`#4A6B4E`) outline. Its elevated footer shows the site name, location,
type, area, plants, water, and map-capture action.

### Weather card
Weather answers render structured current conditions, today's high/low and rain
probability, up to 12 hourly rows, and a concise recommendation. Use the
elevated token surface, quiet borders, accent-colored Lucide icons, localized
labels, and a small Open-Meteo CC BY 4.0 attribution.

### PDF source viewer
PDF citations open a right-side panel instead of a modal. Its header contains
the file, country, page navigation, zoom, and close action. The viewer surface
is `--bg-muted`; the page is white with a quiet shadow and a Sage passage
highlight. A floating citation pill stays at the bottom of the viewer.

### Generated files and slash commands
Generated-file cards use an elevated bordered surface with a muted file icon,
file name, generation status, Open, and Save as actions. Slash commands appear
as a compact list above the composer with muted hover rows.

### Chat attachments
Image attachments show a 40px local thumbnail beside the file name and size.
PDF, Word, and Excel attachments use a 40px square document icon with a
format-specific color and a small Leaf mark. Audio files (MP3, WAV, M4A, and
OGG) use a purple Music icon with the same Leaf mark; other files use the muted
default icon treatment.

Composer attachment chips use a compact 24px thumbnail or colored file icon
with the same Leaf mark, a truncated file name, file size, and a remove action.
Multiple chips wrap above the text input.

### Verified / Unverified pills
11px uppercase tracking-wide.
- Verified: --accent-subtle bg, --accent text.
- Unverified: --warning at 15% bg, --warning text.

### Refusal
Plain inline text, italic, --text-secondary. No box, no icon, no red.
Examples:
- "Not in the table."
- "These articles do not address setbacks for this zone."
- "I couldn't verify this. Try Web search, or add it to the table."

### Operational errors
Operational failures use a quiet bottom-center toast, separate from refusals.
The toast uses `--bg-elevated` and `--border`, names the error bucket, and
offers only the relevant recovery action (Retry, Open Logs, or Open Settings).

### Source footer
Below every cited answer. 12px, --text-secondary, separated by thin " · ".
Format: `Sources · Loi 12.90, art. 46 (p. 17) · Kew POWO`

### Streaming
Text appears token-by-token. While streaming, the Nogic Pipeline Trace sits
above the text as a quiet monospace pill with a pulsing Leaf icon, the active
worker in brackets, and its action. It starts at `[Supervisor] Thinking...`,
updates from `worker_step` events, and changes to `Drafting...` when answer
text begins while retaining the last active worker. The ticker disappears when
done. Sources collapse into "3 sources" if any.

### Composer
Single textarea, auto-grow to 6 lines. Bottom row:
- Left: "+" attach, a stop control while streaming, and mode toggles (Web,
  DeepThink).
- Right: Fast/Think dropdown and 36px circular send, --fill bg,
  --on-accent up-arrow.
During streaming, the left stop control is shown and send is disabled.
Centered below the composer: "Runs on your machine. Missing law/plant
questions may be sent to the web when Web Fallback is on in Settings →
Advanced."

## Screen list

| Screen             | Purpose                                       | Slice  | Mockup |
|--------------------|-----------------------------------------------|--------|--------|
| Startup splash     | Local startup progress and assurance         | 0      | ✓      |
| Onboarding         | First-run identity, model, and law setup       | 0      | ✓      |
| Home               | Greeting, new/open project, example prompts   | 0      | ✓      |
| Workspace          | Chat, composer, sidebar, source footer        | 0–3    | ✓      |
| Settings → Models  | Advisor + health pill + current model         | 0      | ✓      |
| Settings (others)  | General / Language / Memory / Advanced        | 0      | —      |
| Laws               | Library, versions, languages, open-at-page    | 1      | —      |
| Plants             | Verified table, provenance, filters           | 2      | —      |
| Memo preview       | North-star PDF preview                        | 3      | —      |
| Trust              | Eval status, honesty rate                     | v1.5   | —      |

Mock the three checked screens first. The rest follow their pattern.

## RTL & Arabic
- Full RTL for Arabic UI — layout direction flips, not just text.
  Sidebar to the right, composer "+" to the right.
- Numerals: Western (123), not Eastern (١٢٣). Matches PDF page numbers
  in citations, and Moroccan digital convention.
- Arabic UI font: Noto Naskh Arabic (fallback: system Arabic serif).
- Latin names in Arabic UI remain monospace and LTR — inline isolation so
  "Rosmarinus" doesn't break the RTL flow.
- Citations in Arabic UI: Arabic law names, Western numerals for article
  and page, monospace.

## Do not (the AI-generic trap list)
- No purple/blue gradients of any kind.
- No sparkles, magic wands, glowing orbs, brain icons, robot mascots.
- No "AI-powered" in headlines. The word "AI" appears only in Settings.
- No "Ask me anything!" or "How can I help?" placeholder copy.
- No chat bubbles with tails.
- No oversized or decorative typing indicators; use the restrained streaming
  dots above or the monospace ticker.
- No shimmering skeleton screens. Use dimmed placeholder text.
- No emoji as UI affordances. Emoji in user messages only.
- No 48px primary buttons. Quiet actions at 32–36px.
- No badge stampede — at most 2 badges per row.
- No full-bleed hero images on any screen.
- No drop shadows heavier than `0 1px 2px rgba(0,0,0,0.04)`.

## Sample data (must be real, not invented)
- Law: Loi 12.90 (AR, consolidated 2024), Article 19 and Article 46.
  Full text from the Bulletin Officiel PDF. Page 8 and page 17
  respectively.
- Plant: Rosmarinus officinalis — from Kew Plants of the World Online.
  Include the source URL and a verbatim quote.
- Chat stream example:
    [user] what setback for a 3-story building in Rabat?
    [assistant] Loi 12.90, art. 46 sets the setback at 10 m from the
    public right-of-way and 5 m from neighboring parcels, unless a
    specific plan d'aménagement overrides this.
  — with "Loi 12.90, art. 46" as a live inline link.

### Composer Controls
The bottom row of the composer contains the mode toggles. They must remain quiet and only use the accent color when active.

- Left side: `+` (Attach), a stop control while streaming, `DeepThink`
  (Toggle), and `Web` (Toggle).
- Right side: `Fast/Think` (Dropdown), `Send` (36px circle).
- Toggle controls carry a 1px `--border` border. The Fast/Think dropdown is a
  native select with a chevron and uses `--bg-elevated` for its option list.
- Active state: Background `--accent-subtle`, text `--accent`, border `--accent`.
- Inactive state: Background `--bg-muted`, text `--text-secondary`, border `--border`.

Streaming states update the ticker one step at a time based on active toggles:
- Default: `thinking`, then `drafting`
- Web: `searching web`, then `reading sources`, then `drafting`
- DeepThink: `planning`, then `drafting`, `critiquing`, and `revising`