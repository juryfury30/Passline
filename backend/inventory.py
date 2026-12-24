"""Inventory calculations and stock updates using dictionaries and functions."""


def check_ingredient_stock(inventory, ingredient_name, required_quantity):
    """Return whether one ingredient has enough stock for a recipe line."""
    if ingredient_name not in inventory:
        return False, "Ingredient is not registered in inventory."

    available_quantity = float(inventory[ingredient_name].get("stock", 0))
    if available_quantity + 1e-9 < required_quantity:
        unit = inventory[ingredient_name].get("unit", "units")
        return False, f"Need {required_quantity:g} {unit}; only {available_quantity:g} {unit} available."

    return True, "Available"


def check_recipe_stock(inventory, recipe, multiplier=1):
    """Check every ingredient in a recipe and return a list of problems."""
    problems = []
    for ingredient_name, quantity_needed in recipe.items():
        required_quantity = float(quantity_needed) * multiplier
        is_available, message = check_ingredient_stock(
            inventory, ingredient_name, required_quantity
        )
        if not is_available:
            problems.append(f"{ingredient_name}: {message}")
    return len(problems) == 0, problems


def get_low_stock_items(inventory):
    """Return ingredients at or below their manager-defined minimum stock."""
    low_stock_items = []
    for ingredient_name, details in inventory.items():
        stock = float(details.get("stock", 0))
        minimum_stock = float(details.get("minimum_stock", 0))
        if stock <= minimum_stock:
            low_stock_items.append(ingredient_name)
    return low_stock_items


def get_out_of_stock_items(inventory):
    """Return ingredients whose available stock is zero or lower."""
    out_of_stock = []
    for ingredient_name, details in inventory.items():
        if float(details.get("stock", 0)) <= 0:
            out_of_stock.append(ingredient_name)
    return out_of_stock


def add_stock(inventory, ingredient_name, quantity):
    """Increase an existing ingredient's stock by a positive quantity."""
    if ingredient_name not in inventory:
        return False, "Ingredient does not exist. Add it as a new ingredient first."
    if quantity <= 0:
        return False, "Replenishment quantity must be greater than zero."

    inventory[ingredient_name]["stock"] = round(
        float(inventory[ingredient_name].get("stock", 0)) + quantity, 4
    )
    return True, f"Added {quantity:g} {inventory[ingredient_name].get('unit', 'units')} of {ingredient_name}."


def add_new_ingredient(inventory, name, stock, unit, minimum_stock, cost_per_unit):
    """Add an ingredient after checking its values."""
    cleaned_name = name.strip()
    if not cleaned_name:
        return False, "Ingredient name cannot be empty."
    if cleaned_name in inventory:
        return False, "That ingredient already exists. Use replenishment instead."
    if stock < 0 or minimum_stock < 0 or cost_per_unit < 0:
        return False, "Stock, minimum stock and unit cost cannot be negative."
    if not unit.strip():
        return False, "Please provide a stock unit, such as kg, litres or pcs."

    inventory[cleaned_name] = {
        "stock": round(float(stock), 4),
        "unit": unit.strip(),
        "minimum_stock": round(float(minimum_stock), 4),
        "cost_per_unit": round(float(cost_per_unit), 2),
    }
    return True, f"Added {cleaned_name} to inventory."


def set_stock_level(inventory, ingredient_name, new_quantity):
    """Set a stock count for a correction after a physical stock check."""
    if ingredient_name not in inventory:
        return False, "Ingredient does not exist."
    if new_quantity < 0:
        return False, "Stock cannot be negative."
    inventory[ingredient_name]["stock"] = round(float(new_quantity), 4)
    return True, f"Stock for {ingredient_name} updated."


def stock_value(inventory):
    """Estimate the value of the current inventory."""
    total_value = 0.0
    for details in inventory.values():
        total_value += float(details.get("stock", 0)) * float(details.get("cost_per_unit", 0))
    return round(total_value, 2)
