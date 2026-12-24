# Project Architecture and Logic Notes

## 1. High-level architecture

The application has two Streamlit screens that use the same backend dictionaries and JSON files:

- Customer Portal: reads the menu and inventory, builds a cart, requests an order and reads status.
- Manager Dashboard: edits menu and inventory, manages the order queue and stations, and views analytics.

The backend is split into small procedural modules. Each module exposes functions that accept dictionaries and return a result or update the supplied dictionary. There are no custom class definitions, constructors, inheritance, `self` or polymorphism in this project.

## System flow diagram

```mermaid
flowchart TD
    C[Customer Portal] --> M[Show all menu items]
    M --> A{Recipe ingredients available?}
    A -->|No| U[Show unavailable; disable Add to Cart]
    A -->|Yes| CART[Add dish to cart]
    CART --> CHECK[Validate combined cart requirements]
    CHECK -->|Insufficient stock| ERROR[Show error; keep stock unchanged]
    CHECK -->|All ingredients available| DEDUCT[Deduct / reserve ingredients]
    DEDUCT --> P[Create Pending order]
    P --> H[heapq priority queue]
    H --> S[Manager dispatches next order]
    S --> W[Assign least-loaded generic workstation]
    W --> PREP[Preparing]
    PREP --> READY[Manager marks Ready]
    READY --> DONE[Manager marks Completed]
    INV[Manager inventory controls] --> M
    P --> ETA[Estimate ETA from queue and station workload]
    DATA[JSON files] <--> C
    DATA <--> INV
    DATA <--> H
    DATA <--> ANA[Manager analytics]
```

## 2. Main data dictionaries

### Menu

```python
menu = {
    "M101": {
        "name": "Paneer Tikka Wrap",
        "category": "Wraps",
        "price": 160.0,
        "prep_time": 8,
        "recipe": {
            "Paneer": 0.15,
            "Tortilla": 1,
            "Mint Sauce": 0.03
        }
    }
}
```

### Inventory

```python
inventory = {
    "Paneer": {
        "stock": 3.0,
        "unit": "kg",
        "minimum_stock": 0.5,
        "cost_per_unit": 320.0
    }
}
```

### Orders

```python
orders = {
    "1001": {
        "order_id": "1001",
        "customer": "Customer 1",
        "items": {"M101": {"name": "Paneer Tikka Wrap", "quantity": 2}},
        "tier": "Standard",
        "priority": 3,
        "sequence": 1,
        "status": "Pending",
        "eta_minutes": 16
    }
}
```

### Workstations

```python
stations = {
    "Station 1": {"name": "Station 1"},
    "Station 2": {"name": "Station 2"}
}
```

### Settings

The settings dictionary stores configurable tax percentage, Express surcharge, Bulk threshold, bottleneck threshold, next order ID and next FIFO sequence number.

## 3. Customer order workflow

1. The menu screen calls `get_dish_availability` for each dish.
2. The customer adds available dishes to a cart dictionary: `{dish_id: quantity}`.
3. Checkout calls `place_order`.
4. `_get_cart_requirements` combines recipe quantities across all cart items.
5. The program checks every combined ingredient requirement against inventory.
6. If any ingredient is insufficient, it returns an error and does not change stock.
7. If every ingredient is available, stock is deducted once and the order dictionary is created.
8. The order is stored as Pending and its ETA is recalculated from the priority queue.

**Why combine the recipe requirements?** Checking each dish separately can create an over-selling bug. For example, two dishes may each need four cheese slices and inventory may contain six. Each dish is individually possible, but the combined cart needs eight. The complete-cart check prevents this.

## 4. Priority queue using `heapq`

Each pending order is inserted as a tuple:

```python
(priority, arrival_sequence, order_id)
```

The Python heap returns the smallest tuple first:

- Express: priority 1
- Bulk: priority 2
- Standard: priority 3

The arrival sequence is the second value, so earlier orders in the same tier are handled first. The order ID is a final tie-breaker.

Bulk is assigned automatically when the customer chooses Standard and their total number of food units reaches the configured threshold. Express always remains the highest tier.

## 5. Workstation allocation and ETA

All workstations are generic. Any station can prepare any menu item.

Current station workload is calculated by adding the preparation minutes of all orders assigned to that station that are still marked Preparing.

To estimate Pending ETAs:

1. Start with current workload for each station.
2. Build the `heapq` of pending orders.
3. Remove pending orders in priority/FIFO order.
4. For each order, choose the station with the smallest projected workload.
5. Calculate its projected completion time as:

```text
ETA = station projected workload + order preparation minutes
```

6. Add the order's preparation minutes to that station's projected workload before estimating the next order.

The order preparation estimate is calculated as the sum of `dish preparation time × quantity` for all items. This is intentionally conservative and easy to explain; it does not model simultaneous cooking by multiple chefs.

## 6. Order status workflow

```text
Pending → Preparing → Ready → Completed
    │
    └── Cancelled (only while Pending)
```

- Pending: ingredients have been reserved; order waits in priority queue.
- Preparing: manager dispatched it to a station; its preparation minutes count as station workload.
- Ready: manager confirms preparation is complete; station workload is freed.
- Completed: order has been handed over.
- Cancelled: only pending orders can be cancelled; reserved ingredients are returned to stock.

## 7. Billing formula

Let:

- `subtotal` = sum of selling price × quantity
- `express_fee` = subtotal × configured Express surcharge percentage / 100 (Express orders only)
- `taxable_amount` = subtotal + express fee
- `tax_amount` = taxable amount × configured tax percentage / 100

Then:

```text
Final bill = subtotal + express fee + tax amount
```

All rates are manager-configurable demonstration inputs. The project does not claim that a particular rate is legally applicable to a real restaurant.

## 8. Inventory rules

- Below or equal to minimum stock: manager sees a low-stock alert.
- Enough stock to fulfil a recipe: dish remains orderable, even if stock is low.
- Not enough stock for a recipe: dish is shown but Add to Cart is disabled.
- Replenishing stock can make the dish orderable again without manually changing its menu status.
- Expiry dates and spoilage are not part of this version because the team selected no expiry tracking.

## 9. Storage

The application saves five dictionaries as JSON files in `data/`:

- `menu.json`
- `inventory.json`
- `stations.json`
- `settings.json`
- `orders.json`

JSON maps naturally to dictionaries and nested recipes. An empty installation seeds all five files from data/sample. Partial live sets and unreadable JSON fail closed. Each load carries an in-memory snapshot. Before saving, a process-local lock protects comparison with disk and replacement of changed files. A stale snapshot triggers a refresh message. The application attempts to roll back earlier replacements on a write error. Sample restore is an explicit override.

app.py routes each browser session to ui/customer.py or ui/manager.py. Cart, filters, checkout fields and receipt access belong to the session. Menu photos belong to static/dishes and persist through resets. ui/theme.py loads base.css and the active portal stylesheet. The browser uses native Streamlit widgets, with escaped HTML for typography, tables and charts.

## 10. Scope and limitations to state honestly

- One running application on one laptop is the assumed demo setup.
- Concurrent sessions on one server have stale-write checks. Independent processes and crashes between replacements remain risks. A form left open can contain outdated values. Review the latest records before editing.
- The manager PIN is a classroom gate, not secure enterprise authentication.
- ETA is a queue estimate; it is not a sensor-based live kitchen timer.
- All workstations are interchangeable; specialised station skills are not modelled.
- No payment gateway, delivery tracking, supplier integration or expiry-batch tracking is included.
