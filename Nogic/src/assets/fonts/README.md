# Bundled UI fonts

Nogic bundles its UI typefaces locally. **No Google Fonts or other CDN request
is made at runtime** (the CSP forbids it, and the app stays local-first).

## Download these files

Place the `.woff2` files in this folder (`Nogic/src/assets/fonts/`):

| UI label          | File name                    | Source |
|-------------------|-------------------------------------------|--------|
| Instrument Sans   | `InstrumentSans.woff2`          | https://fonts.google.com/specimen/Instrument+Sans |
| Inter             | `inter.woff2`                   | https://fonts.google.com/specimen/Inter |
| Plus Jakarta Sans | `Plus Jakarta Sans.woff2`     | https://fonts.google.com/specimen/Plus+Jakarta+Sans |
| Outfit            | `Outfit.woff2`                 | https://fonts.google.com/specimen/Outfit |

All four families are licensed under the SIL Open Font License 1.1 (OFL-1.1).
The `OFL.txt` in this folder contains each family's copyright notice and the
shared license text; retain it when redistributing the fonts.

## Wire them up

The four `@font-face` blocks are already declared in `src/App.css`:

```css
@font-face {
  font-family: "Instrument Sans";
  src: url("./assets/fonts/InstrumentSans.woff2") format("woff2");
  font-weight: 400 700;
  font-display: swap;
}

@font-face {
  font-family: "Inter";
  src: url("./assets/fonts/inter.woff2") format("woff2");
  font-weight: 400 700;
  font-display: swap;
}

@font-face {
  font-family: "Plus Jakarta Sans";
  src: url("./assets/fonts/Plus Jakarta Sans.woff2") format("woff2");
  font-weight: 400 700;
  font-display: swap;
}

@font-face {
  font-family: "Outfit";
  src: url("./assets/fonts/Outfit.woff2") format("woff2");
  font-weight: 400 700;
  font-display: swap;
}
```

Keep every font file present: Vite fails the build when a CSS `url()` cannot be
resolved.

## How the picker works

- Settings → General → **UI Font** writes the SQLite setting `ui_font`
  (default: `Instrument Sans`).
- `SettingsContext` mirrors the value onto
  `document.documentElement.style["--font-ui"]`.
- `src/App.css` uses `font-family: var(--font-ui, 'Instrument Sans', sans-serif);`,
  so the whole interface switches immediately, with no reload.
