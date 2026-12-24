"""Menu and recipe editing helpers."""

from math import isfinite

from backend.inventory import check_recipe_stock


def get_dish_availability(menu_item, inventory):
    """Check whether all ingredients for one menu item are currently available."""
    recipe = menu_item.get("recipe", {})
    if not recipe:
        return False, ["This dish has no recipe configured."]
    return check_recipe_stock(inventory, recipe)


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
        if not isfinite(quantity) or round(quantity, 4) <= 0:
            return None, f"Enter a finite quantity of at least 0.0001 for {ingredient_name}."
        if ingredient_name in recipe:
            return None, f"Ingredient '{ingredient_name}' appears more than once."
        recipe[ingredient_name] = round(quantity, 4)

    if not recipe:
        return None, "Enter at least one valid ingredient."
    return recipe, "Recipe accepted."


def save_menu_item(menu, item_id, name, category, price, prep_time, recipe):
    """Add a new dish or update an existing dish using a dictionary."""
    cleaned_id = item_id.strip().upper()
    cleaned_name = name.strip()
    if not cleaned_id or not cleaned_name:
        return False, "Dish ID and dish name are required."
    if not isfinite(price) or round(price, 2) <= 0 or not isfinite(prep_time) or prep_time < 1:
        return False, "Price and preparation time must be greater than zero."
    if not recipe:
        return False, "A dish must have at least one recipe ingredient."

    menu[cleaned_id] = {
        "name": cleaned_name,
        "category": category.strip() or "Other",
        "price": round(float(price), 2),
        "prep_time": int(prep_time),
        "recipe": recipe,
    }
    return True, f"{cleaned_name} saved to the menu."


def remove_menu_item(menu, item_id):
    """Remove a menu item if it exists."""
    if item_id not in menu:
        return False, "Menu item not found."
    removed_name = menu[item_id].get("name", item_id)
    del menu[item_id]
    return True, f"{removed_name} removed from the menu."
