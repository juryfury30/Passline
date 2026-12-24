# UI Redesign Notes (v2: golden-hour kitchen)

Design direction taken from the real-estate example prompts and adapted to a food-ordering platform:
cinematic hero, dynamic left-hand typography per category ("chapters"), a dish **spotlight** panel on the
right (the equivalent of the floor-info panel), an interactive **kitchen floor plan** for managers
(the equivalent of floor hover/selection), and a Kanban kitchen board.

## Customer portal
- Cinematic hero with live kitchen status chips; plays `static/hero.mp4` or shows `static/hero.jpg` when present.
- Category chapters: the big left-hand title and tagline change with the selected category.
- Dish cards with photo or artwork, availability badge, "Only N left" and a portions bar.
- Dish spotlight: description, ingredients (red when short on stock), availability.
- Tray with special instructions, order summary, floating cart pill, live tracker with a timeline.

## Manager dashboard
- Command centre: KPI tiles, interactive **kitchen floor plan** (heat-coloured stations) with a station inspector.
- Kitchen board: Queue (grouped by priority) / On the line / Ready columns; Dispatch, Mark Ready, Complete.
- Inventory: stock bars with minimum markers, "needs attention" filter, dishes each ingredient affects.
- Menu: dish descriptions and photo upload. Analytics: average order value, time-to-ready, service mix.

## Backend changes (all procedural, backward compatible)
| Function | Change |
|---|---|
| `menu.get_portions_available` | new: portions the current stock can still make |
| `menu.save_menu_item(..., description="")` | optional description (old calls still work) |
| `orders.place_order(..., notes="")` | optional special instructions (trimmed to 200 chars) |
| `orders.get_order_timeline` | new: placed / sent to kitchen / ready / completed (or cancelled) |
| `analytics.get_service_mix`, `get_average_order_value`, `get_average_turnaround_minutes` | new |
| `media.py` | new: finds/saves dish photos and hero media in `static/` |

Unchanged: heap scheduler, least-loaded dispatch, ETA estimation, stock validation and deduction,
cancellation refunds, billing, JSON storage.

## Configuration
`.streamlit/config.toml` sets the dark theme and `enableStaticServing = true` (needed for photos/video).

## Tests
`python -m pytest tests -q`  → 46 tests (16 original backend, 8 new backend/media, 22 end-to-end UI flows).
