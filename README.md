# Smart Cloud Kitchen Management System

A beginner-to-intermediate Python project for managing a small cloud kitchen. It combines a customer ordering portal with a manager dashboard for menu setup, recipe-based inventory, priority scheduling, generic workstation allocation, ETA estimates and basic analytics.

## Project rules and design choices

- **Procedural Python only:** the project source uses functions, dictionaries, lists, tuples, loops, conditions, `heapq`, JSON file handling and Streamlit widgets. It does not define custom classes or use inheritance, `self` or polymorphism.
- **One laptop / one running application:** the customer and manager portals are selected from the sidebar.
- **Four member-owned workstreams:** two backend members and two frontend members work inside one GitHub repository.
- **Generic workstations:** any workstation can prepare any menu item. The manager controls the number and names of the stations.
- **Order priority:** Express (1), qualifying Bulk (2), Standard (3). Lower numbers are dispatched first. Arrival sequence breaks ties (FIFO).
- **Bulk rule:** if the customer did not select Express and total units in the cart meet the manager's threshold, the order is automatically classified as Bulk.
- **Pricing:** the manager can change the project tax percentage and Express surcharge. These are demonstration settings, not tax advice.
- **No expiry tracking:** ingredient expiry dates and spoilage estimates are deliberately excluded from this version.
- **Sample data:** the first launch loads an editable sample menu, inventory and two generic workstations.

## Features

### Customer portal

- Shows the entire menu, including unavailable dishes, and has a Refresh menu control to reload current inventory availability.
- Disables Add to Cart when a dish's recipe cannot be made from current stock.
- Supports multiple dishes and quantities in one cart.
- Calculates subtotal, optional Express surcharge, configurable tax and total.
- Revalidates the combined cart immediately before confirming the order.
- Displays an order ID, order tier, bill and queue-based ETA.
- Lets the customer check Pending, Preparing, Ready, Completed or Cancelled status.

### Manager dashboard

- Overview of order counts, order value, inventory value and menu availability.
- Add and edit dishes and recipes; remove dishes.
- Add ingredients, replenish stock and correct physical stock counts.
- View low-stock alerts and ingredient availability.
- Add or remove generic workstations (at least one is retained).
- Inspect the priority queue and dispatch its highest-priority order.
- Mark orders Ready and Completed; cancel Pending orders and return reserved ingredients.
- Configure tax, Express surcharge, Bulk threshold and bottleneck warning threshold.
- View popular dishes, non-cancelled billed order value by date, ingredient consumption and station workload.
- Restore the starter dataset for a clean demonstration.

## Requirements

- Python 3.10 or later
- Streamlit 1.35 or later
- No database server, paid API, JavaScript or separate frontend framework is required.

## Run locally

### Windows PowerShell

```powershell
cd smart_cloud_kitchen_procedural
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

### macOS / Linux

```bash
cd smart_cloud_kitchen_procedural
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Streamlit opens the application in a browser, normally at `http://localhost:8501`.

### Manager PIN

The classroom demonstration fallback PIN is **2468**. Change it before sharing the app:

**Option A — environment variable**

PowerShell:

```powershell
$env:KITCHEN_MANAGER_PIN="your-new-pin"
streamlit run app.py
```

macOS / Linux:

```bash
export KITCHEN_MANAGER_PIN="your-new-pin"
streamlit run app.py
```

**Option B — Streamlit secrets**

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and change `manager_pin`. The real `secrets.toml` is excluded by `.gitignore`.

The PIN is a simple classroom access gate, not production-grade authentication. Do not expose this demo directly to the public internet.

## Run the backend checks

The test script uses ordinary functions and `assert`; it does not use a testing class or an OOP test framework.

```bash
python tests/test_backend.py
```

The checks cover sample data, stock deduction, complete-cart validation, unavailable dishes, priority order, FIFO, cancellation/refund, order status transitions, recipe parsing and low-stock behaviour.

## Folder structure

```text
smart_cloud_kitchen_procedural/
│
├── app.py                       # Streamlit entry point and manager PIN gate
├── requirements.txt
├── backend/
│   ├── storage.py                # Read/write JSON files
│   ├── inventory.py              # Stock checks, replenishment and low stock
│   ├── menu.py                   # Menu, recipe parsing and availability
│   ├── orders.py                 # Cart validation, billing and order creation
│   ├── scheduler.py              # heapq, station allocation and ETA estimates
│   └── analytics.py              # Management summaries and chart data
├── ui/
│   ├── customer.py               # Customer menu, cart, checkout and tracking
│   └── manager.py                # Manager pages and controls
├── data/
│   ├── menu.json                 # Live working menu
│   ├── inventory.json            # Live working inventory
│   ├── stations.json             # Live workstations
│   ├── settings.json             # Tax, priority and sequence settings
│   ├── orders.json               # Order history
│   └── sample/                   # Reset / first-run sample data
├── tests/
│   └── test_backend.py
├── docs/
│   ├── PROJECT_ARCHITECTURE.md
│   ├── TEAM_DIVISION.md
│   ├── BUILD_AND_RUN.md
│   ├── VIVA_PREP.md
│   ├── DEMO_SCRIPT.md
│   └── GITHUB_STEPS.md
└── .streamlit/
    └── secrets.toml.example
```

## Important operating rules to understand

1. A recipe quantity is measured in the same unit used by the ingredient in Inventory. Example: if Paneer is stored in kg, a recipe quantity of `0.15` means 0.15 kg.
2. The customer menu checks every dish against current inventory. A low-stock warning does not automatically make a dish unavailable; the dish is unavailable only when its required quantity cannot be supplied.
3. Checkout checks the *combined* ingredient requirements for the complete cart. This catches cases where two individually possible dishes together need more of one ingredient than the kitchen has.
4. Stock is reserved (deducted) once the order is accepted. A manager can cancel a Pending order, which returns its reserved ingredients. Preparing, Ready and Completed orders cannot be cancelled through this simple workflow.
5. The manager dispatches pending orders. `heapq` selects the lowest priority number first, with FIFO order inside each tier.
6. ETA is a planning estimate, not a live countdown. It assumes each station works through assigned preparation minutes in sequence. A manager marks an order Ready when the kitchen has actually finished it.
7. A station's workload is the sum of its currently Preparing orders. Marking an order Ready frees that station's estimated workload.
8. The local JSON files are designed for a single-machine classroom demonstration. They are not a concurrent multi-user database.

## Reset the sample data

Open Manager Dashboard → Demo Data → tick the confirmation checkbox → Reset all demo data. This restores the original menu, stock, stations and settings and clears the order history.

## Suggested first demonstration

1. Place a Standard order from Customer Portal.
2. Place an Express order and a qualifying Bulk order.
3. Open Manager Dashboard → Orders & Kitchen and show the priority queue.
4. Dispatch the next order and show the least-loaded generic station assignment.
5. Mark the order Ready, then Completed.
6. Place another order that uses a low-stock ingredient until the menu item becomes unavailable.
7. Replenish the ingredient in Inventory and show the item become available again.
8. Open Analytics and explain the sales and workload charts.
#   F o o d - O r d e r - M a n a g e m e n t - S y s t e m  
 