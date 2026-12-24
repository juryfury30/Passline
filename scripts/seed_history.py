"""Generate realistic 14-day historical orders and verified reviews for analytics & social proof."""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"

NAMES = [
    "Ananya Rao", "Kabir Mehta", "Riya Kapoor", "Vikram Nair", "Zoya Khan",
    "Arjun Desai", "Diya Menon", "Siddharth Joshi", "Tara Bhatia", "Ishaan Verma",
    "Neha Kulkarni", "Dev Malhotra", "Sana Sheikh", "Karan Gill", "Priya Iyer",
    "Rohan Sen", "Aditi Sharma", "Nikhil Gupta", "Meera Reddy", "Varun Chopra",
]

COMMENTS = [
    ("M106", 5, "The smoky makhani gravy is unreal. Arrived piping hot in 16 minutes with Express."),
    ("M101", 5, "Best paneer tikka wrap in the city — mint chutney is super fresh and actually spicy."),
    ("M107", 5, "Wood-fired crust stayed blistered and the truffle aroma hit the second I opened the seal."),
    ("M111", 5, "Warm molten center with sea salt flakes. Ordered twice this week already."),
    ("M103", 5, "Masala fries are genuinely addictive and didn't turn soggy on the way home."),
    ("M104", 5, "Velvety, dark-roasted, not overly sweet. My daily 4 PM ritual."),
    ("M108", 5, "Charred perfection and super tender. Great macro-friendly dinner option."),
    ("M112", 5, "Felt like cracking open a real clay handi at a heritage Hyderabadi kitchen."),
    ("M110", 5, "Real Alphonso richness with genuine saffron warmth. Incredible pairing with the biryani."),
    ("M109", 4, "Ridiculously crispy glaze. Could eat a whole bowl myself."),
    ("M102", 5, "Crispy laced patty edge and soft toasted bun — way better than any fast-food chain."),
    ("M105", 4, "Golden sourdough pull and buttery crunch. Instant comfort."),
]


def main():
    rng = random.Random(42)
    menu = json.loads((DATA_DIR / "menu.json").read_text(encoding="utf-8"))
    settings = json.loads((DATA_DIR / "settings.json").read_text(encoding="utf-8"))
    dish_ids = list(menu.keys())
    weights = [15, 10, 18, 16, 8, 22, 14, 13, 9, 15, 16, 12]
    stations = ["Station 1", "Station 2", "Station 3", "Station 4"]

    now = datetime.now().astimezone()
    orders = {}
    order_num = 801
    seq = 1

    # Generate 84 realistic orders across the past 14 days
    for day_offset in range(13, -1, -1):
        day_base = now - timedelta(days=day_offset)
        # Weekend / recent lift
        base_count = rng.randint(4, 9) if day_offset > 3 else rng.randint(6, 10)
        for _ in range(base_count):
            # Peak lunch (12-14) and dinner (19-22) distribution
            hour = rng.choices(
                [11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23],
                weights=[3, 12, 16, 9, 4, 5, 6, 10, 18, 22, 17, 9, 4],
            )[0]
            minute = rng.randint(0, 59)
            created = day_base.replace(hour=hour, minute=minute, second=rng.randint(0, 59), microsecond=0)
            if created > now:
                created = now - timedelta(minutes=rng.randint(25, 180))

            n_items = rng.choices([1, 2, 3, 4], weights=[25, 40, 25, 10])[0]
            chosen = rng.choices(dish_ids, weights=weights, k=n_items)
            cart = {}
            for d in chosen:
                cart[d] = cart.get(d, 0) + rng.choices([1, 2, 3], weights=[72, 22, 6])[0]

            items = {}
            ingredients_used = {}
            subtotal = 0.0
            total_units = 0
            prep_minutes = 0
            for d_id, qty in cart.items():
                dish = menu[d_id]
                items[d_id] = {
                    "name": dish["name"],
                    "quantity": qty,
                    "unit_price": float(dish["price"]),
                    "prep_time": int(dish["prep_time"]),
                    "recipe": dict(dish["recipe"]),
                }
                for ing, amt in dish["recipe"].items():
                    ingredients_used[ing] = round(ingredients_used.get(ing, 0.0) + float(amt) * qty, 4)
                subtotal += float(dish["price"]) * qty
                total_units += qty
                prep_minutes += int(dish["prep_time"]) * qty

            req_service = "Express" if rng.random() < 0.28 else "Standard"
            if req_service == "Express":
                tier, priority = "Express", 1
                express_fee = round(subtotal * float(settings.get("express_surcharge_percent", 10)) / 100, 2)
            elif total_units >= int(settings.get("bulk_order_threshold", 8)):
                tier, priority = "Bulk", 2
                express_fee = 0.0
            else:
                tier, priority = "Standard", 3
                express_fee = 0.0

            gst = float(settings.get("gst_percent", 5))
            tax = round((subtotal + express_fee) * gst / 100, 2)
            total = round(subtotal + express_fee + tax, 2)

            cancelled = rng.random() < 0.05
            wait_to_start = rng.randint(1, 5) if tier == "Express" else rng.randint(3, 11)
            cook_time = max(4, min(22, int(prep_minutes * rng.uniform(0.55, 0.85))))
            started = created + timedelta(minutes=wait_to_start)
            ready = started + timedelta(minutes=cook_time)
            completed = ready + timedelta(minutes=rng.randint(2, 7))

            order_id = str(order_num)
            order_num += 1
            order = {
                "order_id": order_id,
                "customer": rng.choice(NAMES),
                "items": items,
                "ingredients_used": ingredients_used,
                "total_units": total_units,
                "tier": tier,
                "priority": priority,
                "sequence": seq,
                "subtotal": round(subtotal, 2),
                "express_fee": express_fee,
                "gst_percent": gst,
                "tax_amount": tax,
                "total": total,
                "prep_minutes": max(1, prep_minutes),
                "eta_minutes": wait_to_start + cook_time,
                "status": "Cancelled" if cancelled else "Completed",
                "station": None if cancelled else rng.choice(stations),
                "notes": rng.choice(["", "", "", "Extra spicy please", "No onions", "Less ice", "Send extra napkins"]),
                "created_at": created.isoformat(timespec="seconds"),
                "historical": True,
            }
            if cancelled:
                order["cancelled_at"] = (created + timedelta(minutes=2)).isoformat(timespec="seconds")
            else:
                order["started_at"] = started.isoformat(timespec="seconds")
                order["ready_at"] = ready.isoformat(timespec="seconds")
                order["completed_at"] = completed.isoformat(timespec="seconds")
            orders[order_id] = order
            seq += 1

    (DATA_DIR / "historical_orders.json").write_text(json.dumps(orders, indent=2, ensure_ascii=False), encoding="utf-8")

    reviews = []
    for i, (dish_id, rating, comment) in enumerate(COMMENTS):
        reviews.append({
            "id": f"REV-{100 + i}",
            "dish_id": dish_id,
            "dish_name": menu[dish_id]["name"],
            "author": NAMES[i % len(NAMES)],
            "rating": rating,
            "comment": comment,
            "tier": "Express" if i % 3 == 0 else "Standard",
            "created_at": (now - timedelta(days=i + 1, hours=rng.randint(1, 8))).isoformat(timespec="seconds"),
            "verified": True,
        })
    (DATA_DIR / "reviews.json").write_text(json.dumps(reviews, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Seeded {len(orders)} historical orders and {len(reviews)} verified reviews.")


if __name__ == "__main__":
    main()
