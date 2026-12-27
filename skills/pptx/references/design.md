# Design choices

## Theme by subject

| Theme | Fits |
|---|---|
| `istituzionale` (default) | management, offers, reports, public bodies |
| `verde` | sustainability, health, food, agriculture |
| `grafite` | technology, engineering, product reviews |
| `bordeaux` | training, culture, legal, institutions with a warm tone |

The user's brand colour (`brand=`) or template beats this table.

## One visual element per slide, serving the message

A trend: line. A comparison of amounts: bars. Parts of a whole (few): doughnut. One figure that matters: the
highlighted number. A sequence: process or timeline. Exact values to look up: table. A photo only if it shows
something the text is about. If nothing helps the message, numbered bands are enough.

Hierarchy comes from background colour, size and space: no decorative stripes, rules, shadows or icons added to fill.

## The user's template

Look at its layouts (`render.py template.potx --layouts`), fill their placeholders instead of adding text boxes, and
remove the placeholders left empty. Do not override its fonts, colours or slide size.
