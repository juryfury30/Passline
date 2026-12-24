"""Menu and recipe editing helpers."""

from backend.inventory import check_recipe_stock


def get_dish_availability(menu_item, inventory):
    """Check whether all ingredients for one menu item are currently available."""
    recipe = menu_item.get("recipe", {})
    if not recipe:
        return False, ["This dish has no recipe configured."]
    return check_recipe_stock(inventory, recipe)


def get_portions_available(menu_item, inventory):
    """Return how many portions of a dish the current stock can still make."""
    recipe = menu_item.get("recipe", {})
    if not recipe:
        return 0
    portions = None
    for ingredient_name, amount_per_dish in recipe.items():
        if ingredient_name not in inventory or float(amount_per_dish) <= 0:
            return 0
        stock = float(inventory[ingredient_name].get("stock", 0))
        possible = int((stock + 1e-9) // float(amount_per_dish))
        if portions is None or possible < portions:
            portions = possible
    return max(0, portions or 0)


def get_menu_status(menu, inventory):
    """Build a simple status dictionary for every dish in the menu."""
    status = {}
    for item_id, item_details in menu.items():
        available, problems = get_dish_availability(item_details, inventory)
        status[item_id] = {
            "available": available,
            "message": "Available" if available else "; ".join(problems),
        }
    return status


def recipe_to_text(recipe):
    """Convert a recipe dictionary into the simple editor format."""
    parts = []
    for ingredient, quantity in recipe.items():
        parts.append(f"{ingredient}={quantity}")
    return "; ".join(parts)


def parse_recipe_text(recipe_text, inventory):
    """Read recipes entered as 'Paneer=0.15; Tortilla=1'."""
    recipe = {}
    if not recipe_text.strip():
        return None, "Enter at least one ingredient and quantity."

    entries = recipe_text.split(";")
    for entry in entries:
        if not entry.strip():
            continue
        if "=" not in entry:
            return None, f"Invalid recipe entry '{entry.strip()}'. Use Ingredient=quantity."

        ingredient_name, quantity_text = entry.split("=", 1)
        ingredient_name = ingredient_name.strip()
        if ingredient_name not in inventory:
            return None, f"'{ingredient_name}' is not in inventory. Add it first."
        try:
            quantity = float(quantity_text.strip())
        except ValueError:
            return None, f"Quantity for {ingredient_name} must be a number."
        if quantity <= 0:
            return None, f"Quantity for {ingredient_name} must be greater than zero."
        if ingredient_name in recipe:
            return None, f"Ingredient '{ingredient_name}' appears more than once."
        recipe[ingredient_name] = round(quantity, 4)

    if not recipe:
        return None, "Enter at least one valid ingredient."
    return recipe, "Recipe accepted."


DIET_OPTIONS = ("", "Veg", "Non-veg", "Egg", "Vegan")
COMMON_ALLERGENS = (
    "Milk",
    "Egg",
    "Fish",
    "Crustacean shellfish",
    "Tree nuts",
    "Peanuts",
    "Wheat",
    "Soy",
    "Sesame",
)


def get_item_allergens(menu_item, inventory=None):
    """Aggregate declared allergens from item and ingredient metadata.

    Never assumes an item is allergen-free when metadata is missing.
    """
    declared = []
    seen = set()
    item_meta = menu_item.get("allergens")
    has_item_meta = isinstance(item_meta, list)
    if has_item_meta:
        for entry in item_meta:
            name = str(entry).strip()
            key = name.lower()
            if name and key not in seen:
                seen.add(key)
                declared.append(name)

    missing_ingredients = []
    has_any_ing_meta = False
    if inventory is not None:
        for ingredient_name in menu_item.get("recipe", {}):
            ing_details = inventory.get(ingredient_name)
            if not isinstance(ing_details, dict) or not isinstance(ing_details.get("allergens"), list):
                missing_ingredients.append(ingredient_name)
                continue
            has_any_ing_meta = True
            for entry in ing_details["allergens"]:
                name = str(entry).strip()
                key = name.lower()
                if name and key not in seen:
                    seen.add(key)
                    declared.append(name)

    unknown = not has_item_meta and (not has_any_ing_meta or bool(missing_ingredients))
    return {
        "declared": declared,
        "unknown": unknown,
        "missing_ingredients": missing_ingredients,
    }


def search_menu(menu, query):
    """Return the IDs of dishes matching every word of the query (menu order kept).

    Searches the dish name, description, category, diet and ingredient names.
    """
    words = str(query).lower().split()
    if not words:
        return list(menu.keys())
    matches = []
    for item_id, item in menu.items():
        haystack = " ".join([
            str(item.get("name", "")),
            str(item.get("description", "")),
            str(item.get("category", "")),
            str(item.get("diet", "")),
            " ".join(item.get("recipe", {}).keys()),
        ]).lower()
        if all(word in haystack for word in words):
            matches.append(item_id)
    return matches


def get_categories(menu):
    """Categories in the order they first appear on the menu."""
    return list(dict.fromkeys(item.get("category", "Other") for item in menu.values()))


def rename_category(menu, old_name, new_name):
    """Move every dish from one category to another. Returns (success, message)."""
    cleaned_name = str(new_name).strip()
    if not cleaned_name:
        return False, "Enter a name for the category."
    moved = 0
    for item in menu.values():
        if item.get("category", "Other") == old_name:
            item["category"] = cleaned_name
            moved += 1
    if moved == 0:
        return False, f"No dishes use the category {old_name}."
    return True, f"{moved} dish(es) moved to {cleaned_name}."


def save_menu_item(menu, item_id, name, category, price, prep_time, recipe, description="", diet="", allergens=None):
    """Add a new dish or update an existing dish using a dictionary."""
    cleaned_id = item_id.strip().upper()
    cleaned_name = name.strip()
    if not cleaned_id or not cleaned_name:
        return False, "Dish ID and dish name are required."
    if price <= 0 or prep_time <= 0:
        return False, "Price and preparation time must be greater than zero."
    if not recipe:
        return False, "A dish must have at least one recipe ingredient."
    cleaned_diet = str(diet).strip()
    if cleaned_diet not in DIET_OPTIONS:
        return False, "Diet must be one of: Veg, Non-veg, Egg, Vegan, or left blank."

    existing = menu.get(cleaned_id, {})
    record = {
        "name": cleaned_name,
        "category": category.strip() or "Other",
        "price": round(float(price), 2),
        "prep_time": int(prep_time),
        "recipe": recipe,
        "description": str(description).strip()[:240],
        "diet": cleaned_diet,
    }
    if allergens is not None:
        record["allergens"] = [str(a).strip() for a in allergens if str(a).strip()]
    elif isinstance(existing.get("allergens"), list):
        record["allergens"] = list(existing["allergens"])
    menu[cleaned_id] = record
    return True, f"{cleaned_name} saved to the menu."


def remove_menu_item(menu, item_id):
    """Remove a menu item if it exists."""
    if item_id not in menu:
        return False, "Menu item not found."
    removed_name = menu[item_id].get("name", item_id)
    del menu[item_id]
    return True, f"{removed_name} removed from the menu."
