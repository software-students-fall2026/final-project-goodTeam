# Styling guide

The stylesheet is plain CSS in `web-app/app/static/`. Pages load `style.css`, which imports the modules in `css/`. There is no framework and no build step.

## Files

| File | What goes in it |
|---|---|
| `css/tokens.css` | Every colour and size, as CSS variables. The only place colours are written. |
| `css/base.css` | Reset, typography, links, focus ring, `[hidden]`, reduced motion. |
| `css/layout.css` | `.container`, `.narrow`, flash messages. |
| `css/nav.css` | The header and the pill-shaped nav buttons. |
| `css/components.css` | `.card`, forms, `.btn`, `.table`, `.badge`, `.error`, `.muted`. |
| `css/pages.css` | Styles for one page only (error pages so far). |

To add a module, create `css/<name>.css`, add an `@import` to `style.css`, and add its name to `MODULES` in `web-app/tests/test_static.py`.

## Dark mode

- Each colour is one variable written as `light-dark(light value, dark value)` in `tokens.css`. Use `var(--name)` everywhere else.
- By default the page follows the system setting (`color-scheme: light dark`).
- The nav button sets `data-theme="light"` or `"dark"` on `<html>` and remembers the choice in `localStorage` (`static/theme.js`). `theme.js` loads in the `<head>` before the stylesheet so the page does not flash.
- To add a colour, add one `light-dark(...)` token. To use it, write `var(--your-token)`. Do not write a hex colour outside `tokens.css`; a test fails if you do.
- `light-dark()` needs a 2024 browser (Chrome 123, Safari 17.5, Firefox 120 or newer).

## Classes to use

- Layout: `.container` (page width, centred), `.narrow` (a centred column for a form page, with a centred heading), `form.card` (a centred form card).
- Components: `.card`, `.table`, `.btn`, `.btn-secondary`, `.btn-danger`, `.form-field` (label plus input), `.error`, `.muted`, `.badge` with `.up`, `.warning`, `.down`, `.paused` or `.pending`.
- Nav: `.nav-link`, `.nav-link--primary`, `.nav-button`, `.nav-user`.
- Forms: a `<form class="card" data-validate novalidate>` shows red text above a field when its button is pressed (`static/form-errors.js`). Put each message in the `field_error` macro from `templates/_forms.html`. Give an input `data-required`, `data-min-length`, `data-pattern` and `data-message` to have it checked.
- Delete buttons: put `data-confirm="Delete this monitor?"` on the form (`static/confirm.js`).
- Page-specific templates should extend `base.html` and fill the `title`, `content` and `scripts` blocks.

## Checking your changes

```bash
cd web-app && .venv/bin/pytest tests/test_static.py
```

Then open the page in a browser in both modes (the nav button, or your system setting) and at phone width. The tests cover the markup and the CSS rules, not how the page looks.
