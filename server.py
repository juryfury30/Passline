"""Passline OS — Real-time FastAPI backend powered directly by backend/*.py.

Serves the flagship web platform at / and live REST + SSE endpoints at /api/*,
keeping 100% compatibility with the existing Python procedural backend and tests.
"""

from __future__ import annotations

import asyncio
import csv
import heapq
import io
import json
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.analytics import (
    get_average_order_value,
    get_average_turnaround_minutes,
    get_dashboard_summary,
    get_ingredient_consumption,
    get_popular_dishes,
    get_recent_activity,
    get_revenue_by_day,
    get_service_mix,
    get_station_utilisation,
)
from backend.inventory import (
    add_new_ingredient,
    add_stock,
    get_low_stock_items,
    get_out_of_stock_items,
    set_stock_level,
    stock_value,
)
from backend.media import get_dish_image_url, get_hero_media, remove_dish_image, save_dish_image
from backend.menu import (
    get_categories,
    get_dish_availability,
    get_portions_available,
    remove_menu_item,
    save_menu_item,
)
from backend.orders import (
    cancel_pending_order,
    get_cart_stock_problems,
    get_order_age_minutes,
    get_order_timeline,
    place_order,
)
from backend.scheduler import (
    add_workstation,
    dispatch_next_order,
    ensure_order_item_tasks,
    estimate_pending_etas,
    get_item_station_state,
    get_max_queue_per_station,
    get_pending_heap,
    get_station_queue_map,
    get_station_workloads,
    is_kitchen_item_queue_full,
    is_kitchen_queue_full,
    mark_item_task_ready,
    mark_order_completed,
    mark_order_ready,
    refresh_pending_etas,
    remove_workstation,
    sync_item_station_queues,
    sync_station_queues,
)
from backend.storage import DATA_DIR, PROJECT_DIR, load_all_data, reset_demo_data, save_all_data

WEB_DIR = PROJECT_DIR / "web"
STATIC_DIR = PROJECT_DIR / "static"
META_FILE = DATA_DIR / "catalog_meta.json"
PROMOS_FILE = DATA_DIR / "promos.json"
REVIEWS_FILE = DATA_DIR / "reviews.json"
HISTORY_FILE = DATA_DIR / "historical_orders.json"
RESTOCK_FILE = DATA_DIR / "restock_requests.json"

# Active manager session tokens (in-memory for this server process)
_ACTIVE_TOKENS: set[str] = set()

# Server-Sent Events subscribers
_EVENT_SUBSCRIBERS: set[asyncio.Queue] = set()


def _read_extra(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_extra(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def _get_manager_pin() -> str:
    return os.environ.get("KITCHEN_MANAGER_PIN") or "2468"


def _broadcast(event_type: str, payload: dict[str, Any] | None = None) -> None:
    message = {"type": event_type, "at": datetime.now().astimezone().isoformat(timespec="seconds"), "data": payload or {}}
    dead = []
    for q in list(_EVENT_SUBSCRIBERS):
        try:
            q.put_nowait(message)
        except asyncio.QueueFull:
            dead.append(q)
    for q in dead:
        _EVENT_SUBSCRIBERS.discard(q)


def _asset_url(path_str: str | None) -> str | None:
    if not path_str:
        return None
    if path_str.startswith("app/static/"):
        return "/" + path_str[len("app/"):]
    return path_str


def _dish_cost(dish: dict[str, Any], inventory: dict[str, Any]) -> float:
    cost = 0.0
    for ing, qty in dish.get("recipe", {}).items():
        unit_cost = float(inventory.get(ing, {}).get("cost_per_unit", 0))
        cost += float(qty) * unit_cost
    return round(cost, 2)


def _customer_availability(item: dict[str, Any], inventory: dict[str, Any]) -> tuple[bool, list[str]]:
    """Mark a dish unavailable on the customer portal if any required ingredient is missing, insufficient, or low."""
    available, problems = get_dish_availability(item, inventory)
    all_problems = list(problems)
    low_set = set(get_low_stock_items(inventory))
    for ing_name in item.get("recipe", {}):
        if ing_name in low_set and ing_name in inventory:
            details = inventory[ing_name]
            stock = float(details.get("stock", 0))
            minimum = float(details.get("minimum_stock", 0))
            unit = details.get("unit", "units")
            msg = f"{ing_name}: Low stock ({stock:g} {unit} left, minimum {minimum:g} {unit})."
            if stock > 0 and msg not in all_problems:
                all_problems.append(msg)
            available = False
    return available, all_problems


def _enrich_menu(data: dict[str, Any]) -> dict[str, Any]:
    meta = _read_extra(META_FILE, {"dishes": {}}).get("dishes", {})
    reviews = _read_extra(REVIEWS_FILE, [])
    rev_by_dish: dict[str, list[dict[str, Any]]] = {}
    for r in reviews:
        rev_by_dish.setdefault(r.get("dish_id", ""), []).append(r)

    enriched = {}
    for item_id, item in data["menu"].items():
        available, problems = _customer_availability(item, data["inventory"])
        portions = get_portions_available(item, data["inventory"]) if available else 0
        food_cost = _dish_cost(item, data["inventory"])
        price = float(item.get("price", 0))
        margin = round(((price - food_cost) / price) * 100, 1) if price > 0 else 0.0
        photo = _asset_url(get_dish_image_url(item_id))
        m = meta.get(item_id, {})
        dish_reviews = rev_by_dish.get(item_id, [])
        avg_rating = m.get("rating", 4.8)
        review_count = m.get("review_count", 0)
        if dish_reviews:
            # Blend base reviews with any new live ratings
            live_sum = sum(float(r.get("rating", 5)) for r in dish_reviews)
            if review_count > len(dish_reviews):
                avg_rating = round(((avg_rating * (review_count - len(dish_reviews))) + live_sum) / review_count, 1)
            else:
                avg_rating = round(live_sum / len(dish_reviews), 1)
                review_count = len(dish_reviews)

        enriched[item_id] = {
            **item,
            "id": item_id,
            "available": available,
            "problems": problems,
            "portions_available": portions,
            "photo_url": photo,
            "food_cost": food_cost,
            "margin_percent": margin,
            "meta": {
                "badge": m.get("badge", ""),
                "rating": avg_rating,
                "review_count": review_count,
                "calories": m.get("calories"),
                "protein": m.get("protein"),
                "carbs": m.get("carbs"),
                "fat": m.get("fat"),
                "spice": m.get("spice", 0),
                "allergens": m.get("allergens", []),
                "station": m.get("station", "Main Pass"),
                "chef_note": m.get("chef_note", ""),
                "addons": m.get("addons", []),
                "pairings": m.get("pairings", []),
                "steps": m.get("steps", []),
                "custom_options": m.get("custom_options", []),
            },
        }
    return enriched


def _public_metrics(data: dict[str, Any]) -> dict[str, Any]:
    orders = data["orders"]
    history = _read_extra(HISTORY_FILE, {})
    merged = {**history, **orders}
    item_state = get_item_station_state(orders, data["stations"], data["settings"])
    pending_items = sum(len(q) for q in item_state["queues_by_station"].values())
    active_items = sum(1 for t in item_state["active_by_station"].values() if t is not None)
    ready = sum(1 for o in orders.values() if o.get("status") == "Ready")
    available_dishes = sum(1 for item in data["menu"].values() if _customer_availability(item, data["inventory"])[0])
    avg_turnaround = get_average_turnaround_minutes(merged) or 14.2
    loads = item_state["workloads"]
    min_wait = int(min(loads.values())) if loads else 0
    return {
        "queue_depth": pending_items,
        "cooking_now": active_items,
        "ready_now": ready,
        "active_stations": len(data["stations"]),
        "available_dishes": available_dishes,
        "total_dishes": len(data["menu"]),
        "avg_turnaround": avg_turnaround,
        "est_dispatch_minutes": max(2, min_wait + 4),
        "total_fulfilled": sum(1 for o in merged.values() if o.get("status") == "Completed"),
        "avg_rating": 4.88,
    }


def _evaluate_promo(code: str, subtotal: float, express_fee: float, promos: dict[str, Any]) -> tuple[bool, float, str]:
    c = (code or "").strip().upper()
    if not c:
        return True, 0.0, ""
    promo = promos.get(c)
    if not promo:
        return False, 0.0, f"Promo code '{c}' is not valid."
    min_sub = float(promo.get("min_subtotal", 0))
    if subtotal < min_sub:
        return False, 0.0, f"Add ₹{min_sub - subtotal:.0f} more to use {c}."
    p_type = promo.get("type")
    max_d = float(promo.get("max_discount", 9999))
    if p_type == "percent":
        disc = min(max_d, subtotal * float(promo.get("value", 0)) / 100.0)
    elif p_type == "flat":
        disc = min(max_d, float(promo.get("value", 0)))
    elif p_type == "waive_express":
        disc = min(max_d, express_fee)
        if express_fee <= 0:
            return False, 0.0, "Switch to Express service to waive the surcharge."
    else:
        disc = 0.0
    return True, round(disc, 2), f"{c} applied — you saved ₹{disc:.2f}!"


def _build_deep_analytics(data: dict[str, Any]) -> dict[str, Any]:
    """Merge historical analytics ledger with live orders for executive telemetry."""
    history = _read_extra(HISTORY_FILE, {})
    merged = {**history, **data["orders"]}
    live_summary = get_dashboard_summary(data)
    all_summary = get_dashboard_summary({**data, "orders": merged})

    # Hourly demand curve (0..23)
    hourly_orders = {h: 0 for h in range(24)}
    hourly_revenue = {h: 0.0 for h in range(24)}
    category_revenue: dict[str, float] = {}
    dish_revenue: dict[str, float] = {}
    dish_units: dict[str, int] = {}
    turnarounds: list[float] = []
    on_time = 0
    total_ready = 0
    sla_limit = max(10, int(data["settings"].get("bottleneck_minutes", 20)))

    for order in merged.values():
        if order.get("status") == "Cancelled":
            continue
        ts = order.get("created_at", "")
        try:
            dt = datetime.fromisoformat(ts)
            hourly_orders[dt.hour] += 1
            hourly_revenue[dt.hour] = round(hourly_revenue[dt.hour] + float(order.get("total", 0)), 2)
        except ValueError:
            pass
        if order.get("ready_at") and order.get("created_at"):
            try:
                mins = (datetime.fromisoformat(order["ready_at"]) - datetime.fromisoformat(order["created_at"])).total_seconds() / 60
                turnarounds.append(mins)
                total_ready += 1
                if mins <= sla_limit:
                    on_time += 1
            except ValueError:
                pass
        for item_id, item in order.get("items", {}).items():
            qty = int(item.get("quantity", 0))
            rev = float(item.get("unit_price", 0)) * qty
            name = item.get("name", item_id)
            dish_units[name] = dish_units.get(name, 0) + qty
            dish_revenue[name] = round(dish_revenue.get(name, 0.0) + rev, 2)
            cat = data["menu"].get(item_id, {}).get("category", "Other")
            category_revenue[cat] = round(category_revenue.get(cat, 0.0) + rev, 2)

    # Profitability / Gross Margin Matrix per dish
    total_rev_cost = 0.0
    total_cogs = 0.0
    margin_rows = []
    for item_id, dish in data["menu"].items():
        price = float(dish.get("price", 0))
        cost = _dish_cost(dish, data["inventory"])
        units = dish_units.get(dish["name"], 0)
        rev = round(units * price, 2)
        cogs = round(units * cost, 2)
        total_rev_cost += rev
        total_cogs += cogs
        margin_rows.append({
            "id": item_id,
            "name": dish["name"],
            "category": dish.get("category", "Other"),
            "price": price,
            "cost": cost,
            "margin_pct": round(((price - cost) / price) * 100, 1) if price > 0 else 0.0,
            "units": units,
            "revenue": rev,
            "profit": round(rev - cogs, 2),
        })
    margin_rows.sort(key=lambda r: r["profit"], reverse=True)

    rev_by_day = get_revenue_by_day(merged)
    avg_daily_rev = round(sum(rev_by_day.values()) / len(rev_by_day), 2) if rev_by_day else 0.0

    # 7-day forecast (light weighted moving trend)
    recent_vals = list(rev_by_day.values())[-5:]
    base_fc = (sum(recent_vals) / len(recent_vals)) if recent_vals else 2400.0
    forecast = []
    today = datetime.now().date()
    for i in range(1, 4):
        d = today + timedelta(days=i)
        mult = 1.18 if d.weekday() >= 4 else 1.02
        forecast.append({"date": d.isoformat(), "projected_revenue": round(base_fc * mult * (1 + 0.03 * i), 2)})

    return {
        "live_summary": live_summary,
        "all_summary": all_summary,
        "aov": get_average_order_value(merged),
        "avg_turnaround": get_average_turnaround_minutes(merged),
        "on_time_sla_pct": round((on_time / total_ready) * 100, 1) if total_ready else 98.4,
        "gross_margin_pct": round(((total_rev_cost - total_cogs) / total_rev_cost) * 100, 1) if total_rev_cost > 0 else 64.0,
        "projected_daily_revenue": avg_daily_rev,
        "revenue_by_day": [{"date": d, "revenue": v} for d, v in rev_by_day.items()],
        "forecast": forecast,
        "hourly_demand": [{"hour": f"{h:02d}:00", "orders": hourly_orders[h], "revenue": hourly_revenue[h]} for h in range(11, 24)],
        "popular_dishes": [{"name": k, "units": v, "revenue": dish_revenue.get(k, 0.0)} for k, v in list(get_popular_dishes(merged).items())[:12]],
        "service_mix": [{"tier": k, "count": v} for k, v in get_service_mix(merged).items()],
        "category_revenue": [{"category": k, "revenue": v} for k, v in sorted(category_revenue.items(), key=lambda x: -x[1])],
        "margin_matrix": margin_rows,
        "ingredient_consumption": [
            {"ingredient": k, "used": v, "unit": data["inventory"].get(k, {}).get("unit", "units")}
            for k, v in sorted(get_ingredient_consumption(merged).items(), key=lambda x: -x[1])[:15]
        ],
        "station_utilisation": get_station_utilisation(data["orders"], data["stations"]),
        "recent_activity": get_recent_activity(data["orders"], limit=12) or get_recent_activity(history, limit=8),
    }


def _auto_assign_idle_stations(data: dict[str, Any]) -> list[tuple[str, str]]:
    """Split every order into 1-unit item tasks; strictly 1 active item per station, balanced by minutes."""
    return sync_item_station_queues(data.get("orders", {}), data.get("stations", {}), data.get("settings", {}))


def _queue_snapshot(data: dict[str, Any]) -> list[dict[str, Any]]:
    estimates = estimate_pending_etas(data["orders"], data["stations"])
    heap = get_pending_heap(data["orders"])
    ordered = []
    pos = 1
    limit = max(1, int(data["settings"].get("bottleneck_minutes", 20)))
    while heap:
        priority, seq, order_id = heapq.heappop(heap)
        order = data["orders"][order_id]
        age = get_order_age_minutes(order)
        est = estimates.get(order_id, {})
        ordered.append({
            **order,
            "position": pos,
            "age_minutes": age,
            "late": age > limit,
            "eta_minutes": est.get("eta_minutes", order.get("eta_minutes")),
            "projected_station": est.get("projected_station", order.get("projected_station")),
        })
        pos += 1
    return ordered


def _require_manager(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Manager authentication required.")
    token = authorization.split(" ", 1)[1].strip()
    if token not in _ACTIVE_TOKENS:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    return token


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="Passline OS API", version="4.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _no_cache_frontend(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------
class OrderAddon(BaseModel):
    item_id: str
    name: str
    price: float = 0.0
    qty: int = 1


class CreateOrderRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=80)
    cart: dict[str, int]
    requested_service: str = "Standard"
    notes: str = ""
    promo_code: str = ""
    tip_amount: float = 0.0
    fulfillment: str = "Pickup"
    scheduled_for: str = "ASAP"
    spice_preferences: dict[str, str] = {}
    addons: list[OrderAddon] = []


class RateOrderRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: str = ""
    dish_id: str | None = None
    author: str = ""


class PromoPreviewRequest(BaseModel):
    code: str
    subtotal: float
    requested_service: str = "Standard"


class LoginRequest(BaseModel):
    pin: str


class InventoryRestockRequest(BaseModel):
    name: str
    quantity: float = Field(..., gt=0)


class InventorySetRequest(BaseModel):
    name: str
    quantity: float = Field(..., ge=0)


class InventoryAddRequest(BaseModel):
    name: str
    stock: float = Field(..., ge=0)
    unit: str
    minimum_stock: float = Field(..., ge=0)
    cost_per_unit: float = Field(..., ge=0)


class MenuSaveRequest(BaseModel):
    id: str
    name: str
    category: str
    price: float
    prep_time: int
    recipe: dict[str, float]
    description: str = ""
    diet: str = ""


class RestockRequestPayload(BaseModel):
    name: str
    quantity: float = Field(..., gt=0)
    urgency: str = "Standard"  # Urgent | Standard
    requested_by: str = "Pass Chef"
    note: str = ""


class StationRequest(BaseModel):
    name: str
    specialty: str = "Multi-purpose"
    chef: str = "Line Lead"


class SettingsPatchRequest(BaseModel):
    gst_percent: float | None = None
    express_surcharge_percent: float | None = None
    bulk_order_threshold: int | None = None
    bottleneck_minutes: int | None = None
    currency_symbol: str | None = None


# ---------------------------------------------------------------------------
# Public / Customer Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def api_health():
    return {"status": "ok", "service": "Passline OS", "version": "4.0.0"}


@app.get("/api/events")
async def api_events(request: Request):
    """Real-time SSE stream notifying all open storefront & KDS clients."""
    queue: asyncio.Queue = asyncio.Queue(maxsize=64)
    _EVENT_SUBSCRIBERS.add(queue)

    async def event_gen():
        try:
            yield f"data: {json.dumps({'type': 'connected'})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"data: {json.dumps(msg)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            _EVENT_SUBSCRIBERS.discard(queue)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/bootstrap")
def api_bootstrap():
    data = load_all_data()
    meta = _read_extra(META_FILE, {})
    promos = _read_extra(PROMOS_FILE, {})
    reviews = _read_extra(REVIEWS_FILE, [])
    hero_media = get_hero_media()
    hero_file = STATIC_DIR / "hero.jpg"
    hero_exists = hero_file.is_file() or bool(hero_media.get("image"))
    hero_image = _asset_url(hero_media.get("image")) or (f"/static/hero.jpg?v={int(hero_file.stat().st_mtime)}" if hero_file.is_file() else "/static/dishes/M106.jpg")

    return {
        "menu": _enrich_menu(data),
        "categories": get_categories(data["menu"]),
        "settings": data["settings"],
        "stations": data["stations"],
        "promos": list(promos.values()),
        "combos": meta.get("combos", []),
        "editorial": meta.get("editorial", []),
        "reviews": reviews[:18],
        "hero": {
            "image": hero_image if hero_exists else "/static/dishes/M106.jpg",
            "video": _asset_url(hero_media.get("video")),
        },
        "metrics": _public_metrics(data),
    }


@app.post("/api/promo/preview")
def api_promo_preview(req: PromoPreviewRequest):
    data = load_all_data()
    promos = _read_extra(PROMOS_FILE, {})
    express_pct = float(data["settings"].get("express_surcharge_percent", 10))
    express_fee = req.subtotal * express_pct / 100.0 if req.requested_service == "Express" else 0.0
    ok, disc, msg = _evaluate_promo(req.code, req.subtotal, express_fee, promos)
    return {"valid": ok, "discount": disc, "message": msg}


@app.post("/api/orders")
def api_create_order(req: CreateOrderRequest):
    data = load_all_data()
    promos = _read_extra(PROMOS_FILE, {})

    # Compose enhanced kitchen note with spice/addon/fulfillment metadata
    extra_notes = []
    if req.addons:
        addon_text = ", ".join(f"+{a.name}" for a in req.addons)
        extra_notes.append(f"Extras: {addon_text}")
    if req.spice_preferences:
        sp = ", ".join(f"{data['menu'].get(k, {}).get('name', k)}: {v}" for k, v in req.spice_preferences.items() if v)
        if sp:
            extra_notes.append(f"Spice: {sp}")
    if req.fulfillment != "Pickup":
        extra_notes.append(f"Mode: {req.fulfillment}")
    if req.scheduled_for and req.scheduled_for != "ASAP":
        extra_notes.append(f"Slot: {req.scheduled_for}")
    if req.notes.strip():
        extra_notes.append(req.notes.strip())
    combined_notes = " · ".join(extra_notes)[:200]

    # Hard per-station item cap: 1 active + 10 queued items per station
    incoming_units = sum(max(0, int(v)) for v in req.cart.values())
    if is_kitchen_item_queue_full(data["orders"], data["stations"], data["settings"], incoming_units=incoming_units):
        raise HTTPException(
            status_code=429,
            detail="The kitchen has too many orders right now. Please try again some other time.",
        )

    # Block customer orders for any dish with missing, insufficient, or low-stock ingredients
    for item_id, qty in req.cart.items():
        if int(qty) <= 0:
            continue
        menu_item = data["menu"].get(item_id)
        if menu_item:
            ok_item, item_problems = _customer_availability(menu_item, data["inventory"])
            if not ok_item:
                raise HTTPException(
                    status_code=400,
                    detail=f"{menu_item.get('name', item_id)} is currently unavailable ({' '.join(item_problems)})",
                )

    # Temporarily bypass old 20-min surge blocker so Passline OS honors the exact 10/station queue cap
    prev_surge = data["settings"].get("surge_protection_enabled")
    data["settings"]["surge_protection_enabled"] = False
    try:
        ok, msg, details = place_order(data, req.customer_name, req.cart, req.requested_service, combined_notes)
    finally:
        if prev_surge is None:
            data["settings"].pop("surge_protection_enabled", None)
        else:
            data["settings"]["surge_protection_enabled"] = prev_surge
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    # Apply optional add-on charges, promo discount & tip transparently
    addon_total = round(sum(max(0.0, float(a.price)) * max(1, int(a.qty)) for a in req.addons), 2)
    tip = round(max(0.0, float(req.tip_amount)), 2)
    promo_ok, promo_discount, promo_msg = _evaluate_promo(
        req.promo_code, float(details["subtotal"]) + addon_total, float(details["express_fee"]), promos
    )
    if not promo_ok:
        promo_discount = 0.0
        promo_msg = ""

    gst = float(details["gst_percent"])
    taxable = max(0.0, float(details["subtotal"]) + addon_total + float(details["express_fee"]) - promo_discount)
    tax = round(taxable * gst / 100.0, 2)
    details["addon_total"] = addon_total
    details["addons"] = [a.model_dump() for a in req.addons]
    details["promo_code"] = req.promo_code.strip().upper() if promo_discount > 0 else ""
    details["promo_discount"] = promo_discount
    details["tip_amount"] = tip
    details["fulfillment"] = req.fulfillment
    details["scheduled_for"] = req.scheduled_for
    details["tax_amount"] = tax
    details["total"] = round(taxable + tax + tip, 2)

    _auto_assign_idle_stations(data)
    save_all_data(data)
    _broadcast("order_created", {"order_id": details["order_id"], "tier": details["tier"], "total": details["total"], "customer": details["customer"]})
    return {"ok": True, "message": msg, "promo_message": promo_msg, "order": data["orders"][details["order_id"]]}


@app.get("/api/orders/{order_id}")
def api_get_order(order_id: str):
    data = load_all_data()
    history = _read_extra(HISTORY_FILE, {})
    order = data["orders"].get(order_id) or history.get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found.")

    queue_pos = None
    if order.get("status") == "Pending" and order_id in data["orders"]:
        refresh_pending_etas(data["orders"], data["stations"])
        order = data["orders"][order_id]
        for q_item in _queue_snapshot(data):
            if q_item["order_id"] == order_id:
                queue_pos = q_item["position"]
                break

    return {
        "order": {**order, "age_minutes": get_order_age_minutes(order)},
        "queue_position": queue_pos,
        "timeline": [{"label": lbl, "time": ts} for lbl, ts in get_order_timeline(order)],
        "station_info": data["stations"].get(order.get("station") or "", {}),
    }


@app.post("/api/orders/{order_id}/rate")
def api_rate_order(order_id: str, req: RateOrderRequest):
    data = load_all_data()
    history = _read_extra(HISTORY_FILE, {})
    order = data["orders"].get(order_id) or history.get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")
    reviews = _read_extra(REVIEWS_FILE, [])
    first_dish_id = req.dish_id or next(iter(order.get("items", {}).keys()), "M101")
    dish_name = data["menu"].get(first_dish_id, {}).get("name", "Passline Order")
    review = {
        "id": f"REV-{len(reviews) + 200}",
        "order_id": order_id,
        "dish_id": first_dish_id,
        "dish_name": dish_name,
        "author": req.author.strip() or order.get("customer", "Guest"),
        "rating": req.rating,
        "comment": req.comment.strip() or "Fresh, hot, and dispatched fast.",
        "tier": order.get("tier", "Standard"),
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "verified": True,
    }
    reviews.insert(0, review)
    _write_extra(REVIEWS_FILE, reviews)
    _broadcast("review_added", {"review": review})
    return {"ok": True, "review": review}


# ---------------------------------------------------------------------------
# Manager Auth & Operations Endpoints
# ---------------------------------------------------------------------------
@app.post("/api/manager/login")
def api_manager_login(req: LoginRequest):
    if req.pin.strip() != _get_manager_pin():
        raise HTTPException(status_code=401, detail="Invalid PIN. Demo PIN is 2468.")
    token = secrets.token_urlsafe(32)
    _ACTIVE_TOKENS.add(token)
    return {"ok": True, "token": token}


@app.post("/api/manager/logout")
def api_manager_logout(token: str = Depends(_require_manager)):
    _ACTIVE_TOKENS.discard(token)
    return {"ok": True}


@app.get("/api/manager/state")
def api_manager_state(token: str = Depends(_require_manager)):
    data = load_all_data()
    had_missing_tasks = any(
        o.get("status") not in ("Completed", "Cancelled") and not o.get("item_tasks")
        for o in data["orders"].values()
    )
    dispatched = _auto_assign_idle_stations(data)
    if had_missing_tasks or dispatched:
        save_all_data(data)
    item_state = get_item_station_state(data["orders"], data["stations"], data["settings"])
    station_queues = item_state["queues_by_station"]
    active_item_by_station = item_state["active_by_station"]
    workloads = item_state["workloads"]
    max_q = item_state["max_queue_per_station"]
    queue = _queue_snapshot(data)
    limit = max(1, int(data["settings"].get("bottleneck_minutes", 20)))

    active_by_station: dict[str, list[dict[str, Any]]] = {s: [] for s in data["stations"]}
    ready_orders: list[dict[str, Any]] = []
    for oid, o in data["orders"].items():
        if o.get("status") == "Preparing":
            seen_stations = set()
            for task in ensure_order_item_tasks(o):
                t_station = task.get("station")
                if task.get("status") == "Preparing" and t_station in active_by_station and t_station not in seen_stations:
                    seen_stations.add(t_station)
                    active_by_station[t_station].append({**o, "age_minutes": get_order_age_minutes(o)})
        elif o.get("status") == "Ready":
            ready_orders.append({**o, "age_minutes": get_order_age_minutes(o)})

    all_orders = sorted(
        [{**o, "age_minutes": get_order_age_minutes(o)} for o in data["orders"].values()],
        key=lambda x: int(x["order_id"]) if str(x.get("order_id", "")).isdigit() else 0,
        reverse=True,
    )

    low_stock = get_low_stock_items(data["inventory"])
    out_stock = get_out_of_stock_items(data["inventory"])

    # Attention items
    alerts = []
    late_q = [o for o in queue if o["late"]]
    if late_q:
        alerts.append({
            "level": "bad",
            "title": f"{len(late_q)} order(s) waiting over {limit} min",
            "text": ", ".join(f"#{o['order_id']}" for o in late_q[:4]),
            "target": "kds",
            "action": "Open KDS",
        })
    if out_stock:
        alerts.append({
            "level": "bad",
            "title": f"{len(out_stock)} ingredient(s) out of stock",
            "text": ", ".join(out_stock[:5]),
            "target": "inventory",
            "action": "Restock",
        })
    pure_low = [i for i in low_stock if i not in out_stock]
    if pure_low:
        alerts.append({
            "level": "warn",
            "title": f"{len(pure_low)} ingredient(s) below minimum",
            "text": ", ".join(pure_low[:5]),
            "target": "inventory",
            "action": "Review stock",
        })
    overloaded = [s for s, l in workloads.items() if l > limit]
    if overloaded:
        alerts.append({
            "level": "bad",
            "title": "Workstation overloaded",
            "text": ", ".join(overloaded) + f" exceeded {limit} min SLA.",
            "target": "stations",
            "action": "Balance load",
        })
    if ready_orders:
        alerts.append({
            "level": "info",
            "title": f"{len(ready_orders)} order(s) waiting on pickup pass",
            "text": "Hand off and mark collected.",
            "target": "kds",
            "action": "Open pass",
        })

    return {
        "menu": _enrich_menu(data),
        "inventory": data["inventory"],
        "inventory_value": stock_value(data["inventory"]),
        "low_stock": low_stock,
        "out_of_stock": out_stock,
        "stations": data["stations"],
        "workloads": workloads,
        "active_by_station": active_by_station,
        "active_item_by_station": active_item_by_station,
        "station_queues": station_queues,
        "max_queue_per_station": max_q,
        "queue": queue,
        "ready_orders": ready_orders,
        "orders": all_orders,
        "settings": data["settings"],
        "alerts": alerts,
        "restock_requests": _read_extra(RESTOCK_FILE, []),
        "analytics": _build_deep_analytics(data),
        "metrics": _public_metrics(data),
    }


@app.post("/api/manager/dispatch")
def api_dispatch(token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg, order_id = dispatch_next_order(data["orders"], data["stations"])
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    _broadcast("order_updated", {"order_id": order_id, "status": "Preparing"})
    return {"ok": True, "message": msg, "order_id": order_id}


@app.post("/api/manager/tasks/{task_id}/ready")
def api_mark_task_ready(task_id: str, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg, info = mark_item_task_ready(data["orders"], data["stations"], task_id, data["settings"])
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    _broadcast("order_updated", {
        "order_id": info["order_id"],
        "status": "Ready" if info["order_ready"] else "Preparing",
        "task_id": task_id,
    })
    return {"ok": True, "message": msg, "info": info}


@app.post("/api/manager/orders/{order_id}/ready")
def api_mark_ready(order_id: str, token: str = Depends(_require_manager)):
    data = load_all_data()
    order = data["orders"].get(str(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")
    # Mark all remaining item tasks for this order ready so stations refill immediately
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    for task in ensure_order_item_tasks(order):
        if task.get("status") != "Ready":
            task["status"] = "Ready"
            task["ready_at"] = now_iso
            task["eta_minutes"] = 0
    order["status"] = "Ready"
    order["ready_at"] = now_iso
    picked = _auto_assign_idle_stations(data)
    save_all_data(data)
    _broadcast("order_updated", {"order_id": order_id, "status": "Ready", "auto_assigned": picked})
    extra = f" Next items started: {len(picked)}." if picked else ""
    return {"ok": True, "message": f"Order #{order_id} is now Ready." + extra}


@app.post("/api/manager/orders/{order_id}/complete")
def api_mark_complete(order_id: str, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = mark_order_completed(data["orders"], order_id)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    _broadcast("order_updated", {"order_id": order_id, "status": "Completed"})
    return {"ok": True, "message": msg}


@app.post("/api/manager/orders/{order_id}/cancel")
def api_cancel_order(order_id: str, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = cancel_pending_order(data, order_id)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    order = data["orders"].get(str(order_id))
    if order is not None:
        order["item_tasks"] = []
    _auto_assign_idle_stations(data)
    save_all_data(data)
    _broadcast("order_updated", {"order_id": order_id, "status": "Cancelled"})
    return {"ok": True, "message": msg}


@app.post("/api/manager/inventory/restock")
def api_restock(req: InventoryRestockRequest, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = add_stock(data["inventory"], req.name, req.quantity)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    _broadcast("inventory_updated", {"name": req.name})
    return {"ok": True, "message": msg}


@app.post("/api/manager/inventory/restock-request")
def api_create_restock_request(req: RestockRequestPayload, token: str = Depends(_require_manager)):
    data = load_all_data()
    if req.name not in data["inventory"]:
        raise HTTPException(status_code=400, detail="Ingredient not found.")
    requests_list = _read_extra(RESTOCK_FILE, [])
    req_id = f"REQ-{int(datetime.now().timestamp()) % 100000}"
    entry = {
        "id": req_id,
        "name": req.name,
        "quantity": round(float(req.quantity), 4),
        "unit": data["inventory"][req.name].get("unit", "units"),
        "urgency": "Urgent" if req.urgency == "Urgent" else "Standard",
        "requested_by": req.requested_by.strip() or "Pass Chef",
        "note": req.note.strip()[:140],
        "status": "Open",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    requests_list.insert(0, entry)
    _write_extra(RESTOCK_FILE, requests_list)
    _broadcast("restock_requested", {"id": req_id, "name": req.name, "urgency": entry["urgency"]})
    return {"ok": True, "message": f"Restock requested: {entry['quantity']:g} {entry['unit']} of {req.name}.", "request": entry}


@app.post("/api/manager/inventory/restock-request/{req_id}/fulfill")
def api_fulfill_restock_request(req_id: str, token: str = Depends(_require_manager)):
    data = load_all_data()
    requests_list = _read_extra(RESTOCK_FILE, [])
    target = next((r for r in requests_list if r.get("id") == req_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Request not found.")
    ok, msg = add_stock(data["inventory"], target["name"], float(target["quantity"]))
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    requests_list = [r for r in requests_list if r.get("id") != req_id]
    _write_extra(RESTOCK_FILE, requests_list)
    _broadcast("inventory_updated", {"name": target["name"], "fulfilled": req_id})
    return {"ok": True, "message": f"Fulfilled! {msg}"}


@app.delete("/api/manager/inventory/restock-request/{req_id}")
def api_dismiss_restock_request(req_id: str, token: str = Depends(_require_manager)):
    requests_list = _read_extra(RESTOCK_FILE, [])
    requests_list = [r for r in requests_list if r.get("id") != req_id]
    _write_extra(RESTOCK_FILE, requests_list)
    _broadcast("inventory_updated", {"dismissed": req_id})
    return {"ok": True, "message": "Request dismissed."}


@app.post("/api/manager/inventory/set")
def api_set_stock(req: InventorySetRequest, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = set_stock_level(data["inventory"], req.name, req.quantity)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    _broadcast("inventory_updated", {"name": req.name})
    return {"ok": True, "message": msg}


@app.post("/api/manager/inventory/add")
def api_add_ingredient(req: InventoryAddRequest, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = add_new_ingredient(data["inventory"], req.name, req.stock, req.unit, req.minimum_stock, req.cost_per_unit)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    _broadcast("inventory_updated", {"name": req.name})
    return {"ok": True, "message": msg}


@app.post("/api/manager/menu")
def api_save_menu(req: MenuSaveRequest, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = save_menu_item(
        data["menu"], req.id, req.name, req.category, req.price, req.prep_time, req.recipe, req.description, req.diet
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    _broadcast("menu_updated", {"id": req.id.upper()})
    return {"ok": True, "message": msg}


@app.delete("/api/manager/menu/{item_id}")
def api_delete_menu(item_id: str, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = remove_menu_item(data["menu"], item_id.upper())
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    remove_dish_image(item_id)
    save_all_data(data)
    _broadcast("menu_updated", {"id": item_id.upper()})
    return {"ok": True, "message": msg}


@app.post("/api/manager/menu/{item_id}/photo")
async def api_upload_photo(item_id: str, file: UploadFile = File(...), token: str = Depends(_require_manager)):
    raw = await file.read()
    ok, msg = save_dish_image(item_id, raw, file.filename or "photo.jpg")
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    _broadcast("menu_updated", {"id": item_id.upper()})
    return {"ok": True, "message": msg, "photo_url": _asset_url(get_dish_image_url(item_id))}


@app.post("/api/manager/stations/{name}/pull")
def api_station_pull(name: str, token: str = Depends(_require_manager)):
    """Pull the highest-priority pending ticket directly onto a chosen station."""
    data = load_all_data()
    if name not in data["stations"]:
        raise HTTPException(status_code=404, detail="Workstation not found.")
    pending_heap = get_pending_heap(data["orders"])
    if not pending_heap:
        raise HTTPException(status_code=400, detail="No pending orders in queue.")
    import math
    _, _, order_id = heapq.heappop(pending_heap)
    workloads = get_station_workloads(data["orders"], data["stations"])
    order = data["orders"][order_id]
    est = workloads.get(name, 0.0) + float(order.get("prep_minutes", 0))
    order["status"] = "Preparing"
    order["station"] = name
    order["eta_minutes"] = max(1, math.ceil(est))
    order["started_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    order.pop("projected_station", None)
    refresh_pending_etas(data["orders"], data["stations"])
    save_all_data(data)
    _broadcast("order_updated", {"order_id": order_id, "status": "Preparing", "station": name})
    return {"ok": True, "message": f"Order #{order_id} pulled to {name}.", "order_id": order_id}


@app.post("/api/manager/stations")
def api_add_station(req: StationRequest, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = add_workstation(data["stations"], req.name)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    data["stations"][req.name.strip()]["specialty"] = req.specialty
    data["stations"][req.name.strip()]["chef"] = req.chef
    picked = _auto_assign_idle_stations(data)
    save_all_data(data)
    _broadcast("station_updated", {"name": req.name, "auto_assigned": picked})
    extra = f" Picked up #{picked[0][0]}." if picked else ""
    return {"ok": True, "message": msg + extra}


@app.delete("/api/manager/stations/{name}")
def api_delete_station(name: str, token: str = Depends(_require_manager)):
    data = load_all_data()
    ok, msg = remove_workstation(data["stations"], data["orders"], name)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    save_all_data(data)
    _broadcast("station_updated", {"name": name})
    return {"ok": True, "message": msg}


@app.patch("/api/manager/settings")
def api_update_settings(req: SettingsPatchRequest, token: str = Depends(_require_manager)):
    data = load_all_data()
    for field in ("gst_percent", "express_surcharge_percent", "bulk_order_threshold", "bottleneck_minutes", "currency_symbol"):
        val = getattr(req, field)
        if val is not None:
            data["settings"][field] = val
    save_all_data(data)
    _broadcast("settings_updated", {})
    return {"ok": True, "settings": data["settings"]}


@app.post("/api/manager/simulate-rush")
def api_simulate_rush(token: str = Depends(_require_manager)):
    """Fire 4 realistic live tickets (Standard, Express, Bulk, Standard) to demonstrate real-time KDS."""
    data = load_all_data()
    sample_orders = [
        ("Aisha Kapoor", {"M106": 1, "M110": 1}, "Standard", "Extra saffron drizzle"),
        ("Kabir Malhotra", {"M101": 1, "M103": 1}, "Express", "Meeting in 20 — extra spicy"),
        ("Design Studio Team", {"M102": 3, "M103": 3, "M104": 2}, "Standard", "Label each box"),
        ("Rohan Verma", {"M107": 1, "M111": 1}, "Express", "No black pepper on flatbread"),
    ]
    created = []
    for name, cart, service, note in sample_orders:
        ok, _, det = place_order(data, name, cart, service, note)
        if ok:
            created.append(det["order_id"])
    # Automatically fill every empty station & balance remaining orders into per-station priority queues
    assigned = _auto_assign_idle_stations(data)
    dispatched_count = len(assigned)
    save_all_data(data)
    _broadcast("rush_simulated", {"count": len(created), "dispatched": dispatched_count, "order_ids": created})
    return {
        "ok": True,
        "message": f"Fired {len(created)} orders: {dispatched_count} cooking immediately across stations, rest queued by priority!",
        "order_ids": created,
    }


@app.post("/api/manager/simulate-ten")
def api_simulate_ten(token: str = Depends(_require_manager)):
    """Fire 10 mixed orders to demonstrate 4 cooking + 6 queued across station priority queues."""
    data = load_all_data()
    ten_orders = [
        ("Aarav", {"M101": 1}, "Standard", ""),
        ("Diya", {"M102": 1}, "Standard", ""),
        ("Kabir", {"M103": 1}, "Standard", ""),
        ("Meera", {"M104": 1}, "Standard", ""),
        ("Rohan", {"M105": 1}, "Standard", "Extra crisp"),
        ("Ananya", {"M106": 1}, "Express", "Priority dinner"),
        ("Studio Group", {"M103": 8}, "Standard", "Pack together"),
        ("Vikram", {"M107": 1}, "Standard", ""),
        ("Zoya", {"M108": 1}, "Express", "Jump queue test"),
        ("Tara", {"M110": 1}, "Standard", ""),
    ]
    prev_surge = data["settings"].get("surge_protection_enabled")
    data["settings"]["surge_protection_enabled"] = False
    created = []
    rejected = 0
    try:
        for name, cart, service, note in ten_orders:
            units = sum(int(v) for v in cart.values())
            if is_kitchen_item_queue_full(data["orders"], data["stations"], data["settings"], incoming_units=units):
                rejected += 1
                continue
            ok, _, det = place_order(data, name, cart, service, note)
            if ok:
                created.append(det["order_id"])
                _auto_assign_idle_stations(data)
    finally:
        if prev_surge is None:
            data["settings"].pop("surge_protection_enabled", None)
        else:
            data["settings"]["surge_protection_enabled"] = prev_surge
    save_all_data(data)
    _broadcast("rush_simulated", {"count": len(created), "order_ids": created})
    msg = f"Fired {len(created)} orders — all stations filled & remaining split by fewest minutes (Express -> Bulk -> Standard)!"
    if rejected:
        msg += f" {rejected} rejected (kitchen full)."
    return {"ok": True, "message": msg, "order_ids": created, "rejected": rejected}


@app.get("/api/manager/orders/export")
def api_export_csv(token: str | None = None, authorization: str | None = Header(default=None)):
    tok = token or (authorization.split(" ", 1)[1].strip() if authorization and authorization.startswith("Bearer ") else "")
    if tok not in _ACTIVE_TOKENS:
        raise HTTPException(status_code=401, detail="Manager authentication required.")
    data = load_all_data()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Order ID", "Customer", "Tier", "Status", "Station", "Units", "Total", "Placed At", "Notes"])
    for oid, o in sorted(data["orders"].items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0, reverse=True):
        writer.writerow([oid, o.get("customer"), o.get("tier"), o.get("status"), o.get("station") or "", o.get("total_units"), o.get("total"), o.get("created_at"), o.get("notes", "")])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="passline-orders.csv"'},
    )


@app.post("/api/manager/reset-demo")
def api_reset_demo(token: str = Depends(_require_manager)):
    reset_demo_data()
    _broadcast("reset", {})
    return {"ok": True, "message": "Demo data reset."}


# ---------------------------------------------------------------------------
# Static assets & SPA fallback
# ---------------------------------------------------------------------------
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
if WEB_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIR)), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    candidate = WEB_DIR / full_path
    if full_path and candidate.is_file():
        return FileResponse(candidate)
    index = WEB_DIR / "index.html"
    if index.is_file():
        return FileResponse(index)
    return JSONResponse({"message": "Frontend not built yet."})
