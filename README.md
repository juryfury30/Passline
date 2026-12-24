<<<<<<< Updated upstream
[smart_cloud_kitchen_readme.md](https://github.com/user-attachments/files/36790249/smart_cloud_kitchen_readme.md)
=======
>>>>>>> Stashed changes
# 🍳 Smart Cloud Kitchen Management System

[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit 1.35+](https://img.shields.io/badge/Streamlit-1.35+-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Paradigm: Procedural](https://img.shields.io/badge/Paradigm-Procedural%20Python-success)](#design-principles--constraints)
[![Storage: Local JSON](https://img.shields.io/badge/Storage-Local%20JSON-orange)](#architecture--folder-structure)

A beginner-to-intermediate **procedural Python** application built with **Streamlit** for managing a small cloud kitchen. It unifies a **Customer Ordering Portal** and a **Manager Dashboard** into a single local application—featuring recipe-based inventory deduction, `heapq` priority scheduling, dynamic generic workstation allocation, ETA estimation, and live operational analytics.

---

## 📑 Table of Contents

- [Design Principles & Constraints](#-design-principles--constraints)
- [Key Features](#-key-features)
- [How It Works (Core Rules)](#-how-it-works-core-rules)
- [System Requirements](#-system-requirements)
- [Quick Start & Installation](#-quick-start--installation)
- [Manager PIN Configuration](#-manager-pin-configuration)
- [Running Backend Verification Checks](#-running-backend-verification-checks)
- [Architecture & Folder Structure](#-architecture--folder-structure)
- [Resetting Sample Data](#-resetting-sample-data)
- [Suggested Live Demo Flow](#-suggested-live-demo-flow)

---

## 🎯 Design Principles & Constraints

This project is deliberately engineered for academic clarity, team collaboration, and strict procedural programming discipline:

| Constraint | Implementation Choice |
| :--- | :--- |
| **Procedural Python Only** | Uses pure functions, dictionaries, lists, tuples, loops, conditionals, `heapq`, JSON I/O, and Streamlit widgets. **No custom classes, inheritance, `self`, or polymorphism.** |
| **Single-Machine Deployment** | Runs as one Streamlit app on one laptop; users switch between **Customer Portal** and **Manager Dashboard** via the sidebar. |
| **4-Member Git Workflow** | Structured for four contributors (2 Backend, 2 Frontend) collaborating inside a single GitHub repository. |
| **Zero External Infrastructure** | No database server, paid APIs, JavaScript build step, or separate frontend framework required. |
| **Scope Exclusions** | Ingredient expiry dates and spoilage tracking are intentionally excluded from this version. |
| **First-Run Bootstrapping** | Automatically initializes editable sample data (menu, inventory, settings, and two generic workstations) on first launch. |

---

## ✨ Key Features

### 🛒 Customer Ordering Portal
* **Live Menu & Availability:** Displays the complete menu (including out-of-stock dishes) with a **Refresh Menu** button to pull the latest inventory status.
* **Recipe-Aware Cart Blocking:** Automatically disables **Add to Cart** when current stock cannot fulfill a dish's recipe.
* **Multi-Item Cart & Live Billing:** Supports multiple dishes and quantities with real-time calculation of subtotal, optional Express surcharge, configurable tax, and final total.
* **Atomic Checkout Revalidation:** Re-checks the *combined* ingredient requirements of the entire cart immediately before confirming an order to prevent overbooking shared ingredients.
* **Order Receipt & Status Tracking:** Generates a unique Order ID, assigned priority tier, itemized bill, and queue-based ETA. Customers can track orders across `Pending`, `Preparing`, `Ready`, `Completed`, and `Cancelled` states.

### 🛠️ Manager Dashboard
* **Executive Overview:** Real-time metrics for total order counts, billed order value, inventory valuation, and menu availability ratio.
* **Menu & Recipe Management:** Add, edit, and remove dishes along with their exact ingredient recipes.
* **Inventory Control:** Add new ingredients, replenish stock, perform physical stock count corrections, and monitor low-stock alerts.
* **Dynamic Workstations:** Add or remove generic kitchen workstations (system enforces retaining at least one active station).
* **Priority Queue & Dispatch:** Inspect waiting orders ordered by priority and dispatch the highest-priority order to the least-loaded workstation.
* **Order Lifecycle Controls:** Transition orders to `Ready` and `Completed`, or `Cancel` pending orders to automatically refund reserved ingredients back to stock.
* **Configurable Business Rules:** Adjust tax percentage, Express surcharge, Bulk order unit threshold, and bottleneck warning threshold. *(Note: tax and pricing settings are for demonstration only, not financial/tax advice.)*
* **Operational Analytics:** Visualize popular dishes, non-cancelled billed order value by date, ingredient consumption, and live workstation workload.
* **One-Click Demo Reset:** Restore the original starter dataset at any time for clean presentations.

---

## ⚙️ How It Works (Core Rules)

### 1. Order Priority & `heapq` Scheduling
Pending orders are dispatched using Python's `heapq` min-heap, selecting the **lowest priority number first**. Arrival sequence numbers break ties (**FIFO** within the same tier).

| Priority | Tier | Rule |
| :---: | :--- | :--- |
| **`1`** | **Express** | Customer explicitly opts in and pays the configurable Express surcharge. |
| **`2`** | **Bulk** | Auto-assigned if Express is *not* selected and total cart units ≥ manager's Bulk threshold. |
| **`3`** | **Standard** | Default tier for all other orders. |

### 2. Generic Workstations & ETA Estimation
* **Generic Assignment:** Any workstation can prepare any menu item. When dispatched, an order is assigned to the station with the lowest active workload.
* **Workload Calculation:** A station's workload equals the sum of estimated preparation minutes for its currently `Preparing` orders. Marking an order `Ready` immediately frees that station's load.
* **ETA Disclaimer:** ETAs are static planning estimates based on queued prep minutes—not live countdown timers. Managers manually mark orders `Ready` when cooking finishes.

### 3. Unit Matching & Inventory Reservations
* **Strict Unit Consistency:** Recipe quantities must match the storage unit of the ingredient in Inventory (e.g., if *Paneer* is tracked in `kg`, a recipe quantity of `0.15` equals `0.15 kg`).
* **Low-Stock ≠ Unavailable:** A low-stock alert warns the manager, but a dish stays orderable until stock drops below the exact quantity needed to make it.
* **Combined Cart Validation:** Checkout validates aggregate ingredient demand across all items in the cart simultaneously.
* **Stock Reservation & Refunds:** Ingredients are deducted immediately upon order acceptance. Cancelling a `Pending` order restores those exact ingredients. Orders in `Preparing`, `Ready`, or `Completed` states cannot be cancelled in this workflow.

### 4. Local JSON Storage Notice
All live state is stored in local JSON files inside `data/`. This design is ideal for single-machine classroom demos and is **not** intended for concurrent multi-user production traffic.

---

## 💻 System Requirements

* **Python:** `3.10` or later
* **Streamlit:** `1.35` or later
* **OS:** Windows, macOS, or Linux

---

## 🚀 Quick Start & Installation

### Windows (PowerShell)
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

Once launched, Streamlit opens automatically in your browser at **`http://localhost:8501`**.

---

## 🔐 Manager PIN Configuration

The default classroom demonstration PIN is **`2468`**. You can override it before running the app using either method below:

**Option A — Environment Variable**
* **Windows (PowerShell):**
  ```powershell
  $env:KITCHEN_MANAGER_PIN="your-new-pin"
  streamlit run app.py
  ```
* **macOS / Linux:**
  ```bash
  export KITCHEN_MANAGER_PIN="your-new-pin"
  streamlit run app.py
  ```

**Option B — Streamlit Secrets**
1. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
2. Update the `manager_pin` value. *(Note: `.streamlit/secrets.toml` is already excluded by `.gitignore`.)*

> **Security Note:** This PIN is a lightweight classroom access gate, not production-grade authentication. Do not expose this demo directly to the public internet.

---

## 🧪 Running Backend Verification Checks

The test suite follows the same procedural convention—using plain functions and `assert` statements (no OOP test classes or external testing frameworks):

```bash
python tests/test_backend.py
```

**Covered Scenarios:**
* Sample data integrity & recipe parsing
* Inventory deduction & low-stock alerts
* Complete-cart combined validation & unavailable dish blocking
* Priority queue ordering (`Express` → `Bulk` → `Standard`) & FIFO tie-breaking
* Order status transitions & cancellation/ingredient refunds

---

## 📂 Architecture & Folder Structure

```text
smart_cloud_kitchen_procedural/
├── app.py                        # Streamlit entry point, sidebar routing & manager PIN gate
├── requirements.txt              # Python package dependencies
├── backend/                      # Pure procedural business logic
│   ├── storage.py                # JSON read/write persistence helpers
│   ├── inventory.py              # Stock validation, replenishment & low-stock logic
│   ├── menu.py                   # Menu CRUD, recipe parsing & dish availability
│   ├── orders.py                 # Cart validation, billing & order creation
│   ├── scheduler.py              # heapq priority queue, station allocation & ETA math
│   └── analytics.py              # KPI summaries & chart-ready aggregations
├── ui/                           # Streamlit presentation layer
│   ├── customer.py               # Customer menu, cart, checkout & status tracker
│   └── manager.py                # Manager dashboard, kitchen queue, inventory & analytics
├── data/                         # Local JSON state files
│   ├── menu.json                 # Live working menu
│   ├── inventory.json            # Live working inventory
│   ├── stations.json             # Live generic workstations
│   ├── settings.json             # Tax, surcharge, Bulk threshold & sequence counters
│   ├── orders.json               # Order history & lifecycle records
│   └── sample/                   # Immutable starter dataset for first run / resets
├── tests/
│   └── test_backend.py           # Procedural assert-based backend test suite
├── docs/                         # Project documentation & viva guides
│   ├── PROJECT_ARCHITECTURE.md
│   ├── TEAM_DIVISION.md
│   ├── BUILD_AND_RUN.md
│   ├── VIVA_PREP.md
│   ├── DEMO_SCRIPT.md
│   └── GITHUB_STEPS.md
└── .streamlit/
    └── secrets.toml.example      # Template for local Manager PIN configuration
```

---

## 🔄 Resetting Sample Data

To return the application to a clean state before a presentation or viva:

1. Open **Manager Dashboard** from the sidebar.
2. Navigate to **Demo Data**.
3. Tick the confirmation checkbox.
4. Click **Reset all demo data**.

This restores the starter menu, inventory, workstations, and settings while clearing order history.

---

## 🎤 Suggested Live Demo Flow

Follow this 8-step walkthrough to showcase every major feature smoothly:

1. **Place a Standard Order** from the Customer Portal.
2. **Place an Express Order** and a **qualifying Bulk Order** (meeting the unit threshold).
3. Open **Manager Dashboard → Orders & Kitchen** to show the `heapq`-sorted priority queue (`Express` → `Bulk` → `Standard`).
4. **Dispatch** the highest-priority order and point out the least-loaded generic workstation assignment.
5. Transition the order to **Ready**, then **Completed**, demonstrating workload release.
6. Place an order that drains a low-stock ingredient until the linked dish becomes **Unavailable** on the customer menu.
7. **Replenish** that ingredient in Inventory and refresh the menu to show the dish return to **Available**.
<<<<<<< Updated upstream
8. Open **Analytics** and walk through the popular dishes, daily revenue, ingredient consumption, and station workload charts.
=======
8. Open **Analytics** and walk through the popular dishes, daily revenue, ingredient consumption, and station workload charts.
>>>>>>> Stashed changes
