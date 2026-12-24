# Final Evaluation Demonstration Script (Approx. 4–5 Minutes)

## Before the evaluation

- Start from a clean sample state using Manager Dashboard → Demo Data.
- Keep the app running and open the Customer Portal.
- Know the manager PIN: `2468` unless it has been changed.
- Ensure the sample menu and two stations are visible.

## Demonstration sequence

### 1. Introduce the problem (20 seconds)

“Our project is a Smart Cloud Kitchen Management System. A kitchen has to coordinate customer orders, ingredient stock and preparation workload. Our program connects all three, so the customer menu reflects actual inventory and the manager gets a priority-based kitchen queue.”

### 2. Show the live customer menu (40 seconds)

- Point out that the full menu is displayed.
- Explain that each dish has a recipe stored as a nested dictionary.
- Show the availability status and disabled Add to Cart button if a recipe cannot be fulfilled.
- Add one Standard dish to the cart and show the bill preview.

### 3. Place three order categories (45 seconds)

- Place a Standard order.
- Place an Express order.
- Place a Bulk order by adding enough units to meet the configured threshold.
- Explain that ingredient stock is validated as a combined cart before any stock is deducted.

### 4. Demonstrate the priority queue (45 seconds)

- Open Manager Dashboard → Orders & Kitchen.
- Show the queue with Express, Bulk and Standard priority.
- Explain the tuple `(priority, arrival_sequence, order_id)` and why the smallest tuple comes first.
- Click Dispatch next order.

### 5. Show workload allocation and order status (45 seconds)

- Point out the chosen generic workstation.
- Explain that the order is assigned to the station with the least current Preparing workload.
- Mark it Ready and then Completed.
- Explain that marking it Ready frees its estimated station workload.

### 6. Demonstrate inventory and menu refresh (45 seconds)

- Open Inventory and show current stock and low-stock threshold.
- Explain that a low-stock warning does not automatically make a dish unavailable.
- Replenish an ingredient or use a prepared low-stock test state.
- Return to Customer Portal and show availability refresh.

### 7. Show analytics and close (30 seconds)

- Open Analytics and show popular dishes, non-cancelled order value by date, ingredient consumption and station workload.
- Close with: “The system links customer choice, recipe-based stock control and kitchen dispatch in one beginner-friendly Python application.”

## If the evaluator asks for code

Open these functions in this order:

1. `backend/menu.py` — live dish availability.
2. `backend/orders.py` — complete-cart validation and stock deduction.
3. `backend/scheduler.py` — priority queue and ETA logic.
4. `backend/inventory.py` — replenishment and low-stock alerts.
5. `backend/analytics.py` — summary calculations.
6. `ui/customer.py` and `ui/manager.py` — how the interface calls backend functions.

## Demo safety note

Do not make an order so large that it unexpectedly consumes all of a key ingredient during the live presentation. Restore the sample data before each attempt. If the demo state becomes confusing, reset from Manager Dashboard → Demo Data.
