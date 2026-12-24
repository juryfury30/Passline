# Build, Run and Test Checklist

## Step 1 — Install and open the project

1. Install Python 3.10 or later.
2. Extract the project folder.
3. Open that folder in VS Code.
4. Open the terminal in the project root.
5. Create and activate a virtual environment.
6. Run `python -m pip install -r requirements.txt`.

## Step 2 — Start the app

Run:

```bash
streamlit run app.py
```

The browser opens the Customer Portal. Use the sidebar to select Manager Dashboard. The default classroom PIN is `2468` unless it has been changed through the environment variable or Streamlit secrets.

## Step 3 — Understand the sample setup

The sample data has five dishes and ingredients for wraps, burgers, fries, coffee and sandwiches. It starts with two generic stations. The manager can change the menu, recipes, ingredient stock, tax percentage, Express surcharge, Bulk threshold and number of stations.

## Step 4 — Test the Customer Portal

- Confirm that all five starter dishes are visible. Use Refresh menu after manager-side stock changes to reload availability.
- Add a Paneer Tikka Wrap and Masala Fries.
- Check the subtotal, tax and total.
- Place the order as Standard.
- Record the displayed order ID and ETA.
- Open Manager Dashboard and dispatch the order.
- Return to Customer Portal and track its status.

## Step 5 — Test the priority queue

- Place one Standard order.
- Place one Express order.
- Place a qualifying Bulk order by ordering at least the configured threshold of units using Standard service.
- Open Manager Dashboard → Orders & Kitchen.
- Confirm the queue order is Express, Bulk, Standard, subject to the orders actually placed.
- Dispatch the next order and explain the tuple `(priority, sequence, order_id)`.

## Step 6 — Test inventory and live menu

- Note a dish's current ingredient stock.
- Place enough orders to reduce an ingredient below the quantity needed for another dish.
- Confirm the dish remains visible but becomes unavailable.
- Open Manager Dashboard → Inventory and replenish that ingredient.
- Return to Customer Portal and show that the dish becomes available again.

## Step 7 — Test workstation allocation

- Dispatch multiple orders.
- Explain that the order is sent to the station with the least current Preparing workload.
- Mark an order Ready to free that station's workload.
- Dispatch the next order and observe the updated workload assignment.

## Step 8 — Test manager controls

- Add a new ingredient.
- Add a dish with a recipe using that ingredient.
- Update a price or preparation time.
- Add a third generic station.
- Change the tax percentage or Bulk threshold.
- View Analytics.

## Step 9 — Run tests

In another terminal:

```bash
python tests/test_backend.py
```

A successful run ends with all listed tests passing.

## Step 10 — Restore demo state

Use Manager Dashboard → Demo Data and confirm the reset. This restores sample stock and clears test orders before the formal presentation.
