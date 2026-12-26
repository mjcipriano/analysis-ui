# The icon library

Figures can carry icons from a built-in library of biology drawings (see
*Free elements, text and icons* in the [user guide](user-guide.md)). This page
describes how the icons are stored, for anyone who wants to add or improve
one.

**Licence.** The icons are original drawings created for this project and
released under the project's MIT licence (see `LICENSE`). They are not derived
from any other icon set; contributions must be your own original work and are
accepted under the same licence.

## Files

One JSON file per category in `backend/analysis_ui/icons/`:

```json
{"category": "Cells", "order": 10, "icons": [
  {"id": "cell_animal", "name": "Animal cell", "keywords": "eukaryote cytoplasm generic",
   "viewBox": "0 0 100 100",
   "colors": {"fill": "#F6D7B0", "accent": "#E07A5F", "detail": "#81B29A", "outline": "#3D405B"},
   "svg": "<ellipse cx=\"50\" cy=\"50\" rx=\"44\" ry=\"36\" fill=\"{{fill}}\" stroke=\"{{outline}}\" stroke-width=\"2.5\"/>…"}]}
```

| Field | Meaning |
|---|---|
| file name | The category id: lowercase snake_case, e.g. `lab_equipment.json` |
| `category` | The name shown on the category tab |
| `order` | Tabs are sorted by this number, then by name |
| `id` | Lowercase snake_case, **unique across the whole library** (use a prefix: `cell_`, `organelle_`, `mol_`, `lab_`, `sym_` …). Figures store this id, so never rename a published icon |
| `name` | Shown under the thumbnail and in exports (e.g. the name of the PowerPoint object) |
| `keywords` | Space-separated search words: synonyms, abbreviations, what the thing does |
| `viewBox` | `"0 0 W H"` with W and H above 0 and at most 200. The icon is drawn inside this box; its shape (W : H) is the icon's aspect ratio |
| `colors` | 1 to 5 **colour slots**: name → default colour as `#RRGGBB` |
| `svg` | The inner SVG markup only — no `<svg>` wrapper |

## The colour-slot convention

Colours never appear literally in `svg`. Every `fill` and `stroke` is either
`none` or a token `{{slot}}` naming a key of the icon's `colors`. That is what
makes an icon recolourable: the app substitutes the user's colours for the
tokens. Use the common slot names so that *Apply to all icons* gives a uniform
look across the library:

| Slot | Use it for |
|---|---|
| `fill` | The main body |
| `accent` | The feature that stands out (nucleus, active site, liquid …) |
| `detail` | Smaller secondary parts |
| `outline` | All outlines and line work — matched to the text colour by *Outline = text colour* |
| `fill2` | Occasionally, a second body colour |

Every slot must be visible in the drawing (a slot that changes nothing is
rejected), and every token must name a slot.

## What the markup may contain

Icons are data, and they are still validated strictly when they are loaded,
so that an icon can never carry scripts, links, styles or other markup into a
page or an export:

- **Elements:** `g`, `path`, `circle`, `ellipse`, `rect`, `line`, `polyline`,
  `polygon` — nothing else. No text (draw letters as paths), no images, no
  gradients, filters, styles, scripts, ids, comments or entities.
- **Attributes:** the geometry of each element (`d`, `cx`, `cy`, `r`, `rx`,
  `ry`, `x`, `y`, `width`, `height`, `x1`, `y1`, `x2`, `y2`, `points`), `fill`,
  `stroke`, `stroke-width`, `stroke-linecap`, `stroke-linejoin`,
  `stroke-dasharray`, `opacity`, `fill-opacity`, `stroke-opacity`,
  `transform` (translate, scale, rotate, skewX, skewY, matrix) and
  `fill-rule`.
- **Values** must be plain numbers, number lists, complete path data (every
  command with all its numbers, starting with `M`) or one of the allowed
  keywords. Opacities are 0 to 1.

An icon that breaks a rule is left out of the library (the rest still loads);
`analysis_ui.icons.problems()` lists what was rejected and why.

## Checking your icons

```bash
cd backend
python -m pytest -q tests/test_icons.py
```

The test covers every icon of every file in the folder: the format above,
unique ids, that the icon draws something at 96 px, and that changing each
colour slot changes the picture. To look at an icon:

```python
from analysis_ui import icons
open("icon.svg", "w").write(icons.render_svg("cell_animal", {"fill": "#FFD0D0"}, width=256))
```

`GET /api/icons` serves the validated library to the app (categories with
their icons: id, name, keywords, viewBox, colors, svg).

## Drawing tips

- Draw for small sizes: an icon is typically 10–20 mm wide in a figure. Few,
  bold shapes; outlines of about 2–3 units in a 100-unit box.
- Fill the viewBox, leaving a margin of half the outline width so strokes are
  not cut off.
- Use round line caps and joins for a consistent look.
- Keep it generic: no brand logos and nothing copied from other icon sets.

## Conventions used by particular categories

- **Cells** (`cells.json`) are drawn with a shared shading kit
  (`scripts/icon_sources/cell_art.py`): `fill` is the cell body, `accent` the
  nucleus, `detail` a third colour, and `fill2` the highlight colour (white by
  default). A few icons keep an older meaning for a slot (for example the
  plant cell, muscle fibres and the adipocyte); recolour and look.
- **Antibodies & engineered formats** (`antibodies.json`): `fill` is the
  variable domains of binding specificity A, `accent` specificity B, `fill2`
  specificity C or a payload / fusion partner, `detail` the constant domains
  and Fc. Heavy-chain domains use the slot at full strength and light-chain
  domains at half strength. The drawings are schematic: check a format's
  architecture against its primary reference before publishing.
