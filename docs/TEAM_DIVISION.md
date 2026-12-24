# Four-Member Team Division

One GitHub repository contains the complete integrated project. Each member owns a defined group of files and is responsible for explaining and testing those files during evaluation.

## Member 1 — Backend A: Menu, Inventory and Storage

**Files owned**

- `backend/storage.py`
- `backend/inventory.py`
- `backend/menu.py`
- `data/sample/*.json`
- live JSON structure in `data/`

**Responsibilities**

- Load and save dictionaries through JSON files.
- Explain nested dictionaries and why they suit menu recipes and ingredient stock.
- Add ingredients, replenish stock and correct a stock count.
- Check whether a recipe can be made from available ingredients.
- Parse recipe text entered by the manager.
- Explain low-stock versus out-of-stock conditions.

**Must be able to explain**

- What is a dictionary key and value?
- Why is the recipe a nested dictionary?
- What is JSON and how does `json.load` convert it into Python data?
- Why does a low-stock warning not always mean a dish is unavailable?
- How does a recipe quantity use the same unit as inventory?

## Member 2 — Backend B: Orders, Priority Queue, Stations and Analytics

**Files owned**

- `backend/orders.py`
- `backend/scheduler.py`
- `backend/analytics.py`
- `tests/test_backend.py`

**Responsibilities**

- Validate all cart items and combine ingredient quantities.
- Calculate bills and create order dictionaries.
- Deduct stock only after complete-cart validation.
- Use `heapq` and tuples for Express/Bulk/Standard scheduling.
- Estimate ETAs and allocate the least-loaded generic workstation.
- Handle Pending → Preparing → Ready → Completed.
- Restore stock when a Pending order is cancelled.
- Produce dashboard metrics and chart data.

**Must be able to explain**

- What is a list and what is a tuple?
- Why does the heap tuple contain priority, sequence and order ID?
- Why does a smaller priority number come first?
- What is FIFO and how is it used within a tier?
- Why is the whole cart checked before stock deduction?
- How is the ETA calculated?

## Member 3 — Frontend A: Customer Portal

**Files owned**

- Customer screen section in `ui/customer.py`
- Customer-facing labels, cart and order tracking

**Responsibilities**

- Display the full menu and current availability.
- Disable selection for dishes with insufficient stock.
- Add/remove cart quantities.
- Show a bill preview and place the order.
- Display an order number, ETA and status.
- Demonstrate how manager replenishment changes menu availability.

**Must be able to explain**

- How a Streamlit button triggers Python code.
- Why widget keys are unique inside a repeated menu loop.
- How the cart is stored in `st.session_state` while the page reruns.
- Why checkout repeats availability validation.
- Where the displayed ETA comes from.

## Member 4 — Frontend B: Manager Dashboard and Integration

**Files owned**

- `ui/manager.py`
- `app.py`
- `README.md` and integration documentation

**Responsibilities**

- Build manager navigation and PIN gate.
- Connect manager forms to backend functions.
- Provide inventory, recipe, workstation and settings controls.
- Provide order queue dispatch and status controls.
- Display analytics and reset tools.
- Integrate both portals and test the complete application.

**Must be able to explain**

- How `app.py` selects a customer or manager portal.
- How the PIN check works and why it is not production authentication.
- How forms send values to backend functions.
- How changes are saved in JSON files.
- What the analytics charts represent.

## Integration contract

All four members share one data structure loaded by `backend.storage.load_all_data()`:

```python
{
    "menu": {},
    "inventory": {},
    "stations": {},
    "settings": {},
    "orders": {}
}
```

Frontend modules should call backend functions rather than reimplementing inventory or scheduling rules. When a function changes data, the UI calls `save_all_data(data)`.

## Suggested collaboration sequence

1. Member 1 confirms menu/inventory JSON fields and inventory/menu functions.
2. Member 2 uses those exact keys to implement and test order and scheduling functions.
3. Member 3 connects the customer page to `get_dish_availability` and `place_order`.
4. Member 4 connects manager forms and controls to the backend functions.
5. All four members run the test script and rehearse the same end-to-end demo.

Do not change dictionary key names or function signatures without telling the other members. The shared data contract is what keeps the modules compatible.
