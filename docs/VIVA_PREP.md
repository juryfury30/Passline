# Viva Preparation — Smart Cloud Kitchen

Use these as speaking notes. Explain the decision and the code that implements it; do not memorise definitions without understanding the project example.

## Project-level questions

### 1. What problem does the project solve?
A small cloud kitchen can face ingredient stockouts, delayed orders, unbalanced kitchen workloads and poor visibility into sales. This program connects customer ordering with recipe-based stock control and a simple kitchen dispatch queue.

### 2. What is the main novelty?
The customer menu is linked to actual ingredient stock through recipes. The customer sees every dish, but cannot select a dish whose recipe cannot be fulfilled. The same order then enters a priority queue and is allocated to the least-loaded generic workstation.

### 3. Why did you avoid OOP?
The course scope and the team's viva readiness favour procedural programming. The project can be implemented with dictionaries, lists, tuples, functions, loops, conditions and modules. This makes the data flow explicit and avoids introducing classes that the team has not studied.

### 4. Is the program a real restaurant system?
It is an academic prototype. It demonstrates the core business rules on one machine. It is not a production point-of-sale system, a payment gateway or a concurrent multi-user database.

## Python and data structure questions

### 5. Why use dictionaries?
Dictionaries store related values under meaningful keys. For example, the menu uses a Dish ID as its key, while each value stores the name, price, preparation time and recipe. Ingredient names are keys in the inventory dictionary.

### 6. What is a nested dictionary?
A dictionary whose value contains another dictionary. The menu dictionary contains a dish dictionary, and that dish contains a recipe dictionary. It keeps the recipe with the dish it describes.

### 7. Why use lists?
Lists are useful when the program needs an ordered collection, for example a list of recipe entries for a display table or a set of test functions.

### 8. Why use tuples in the priority queue?
The heap stores each queue entry as `(priority, sequence, order_id)`. The tuple groups the three values that determine the dispatch order. It is also naturally compared from left to right.

### 9. What is a function?
A named block of reusable instructions. For example, `add_stock` validates a quantity and updates inventory. The manager screen calls the function instead of copying the stock logic into the interface.

### 10. Why split code into modules?
Each file has one responsibility. Inventory logic is not mixed with Streamlit display code. This makes the project easier to test, explain and divide across four members.

### 11. What is JSON?
JSON is a text format for storing nested data. Python's `json.load` converts JSON objects into dictionaries and lists; `json.dump` writes Python dictionaries and lists back to a file.

### 12. What is `try-except` used for?
It handles expected errors such as a recipe quantity that cannot be converted into a number. The manager gets a helpful message instead of the program terminating.

## Inventory and order questions

### 13. How does the live menu know a dish is unavailable?
The program checks each ingredient in the dish's recipe against the current inventory. If any required quantity is greater than the available quantity, the dish is shown as unavailable and its Add to Cart button is disabled.

### 14. What is the difference between low stock and out of stock?
Low stock means the quantity is at or below the manager's minimum threshold. A dish can still be orderable if enough stock remains for its recipe. Out of stock means there is not enough usable quantity to make the dish.

### 15. Why check the entire cart before deducting stock?
Two different dishes may require the same ingredient. Checking each dish separately could allow both into the cart even when their combined requirements exceed stock. The program combines all recipe requirements, checks them, and only then deducts stock. This avoids partial deduction.

### 16. When is stock deducted?
When the order is successfully confirmed. The ingredients are treated as reserved for that order. If a Pending order is cancelled, the reservation is returned to inventory.

### 17. Why can only Pending orders be cancelled?
Once dispatched, the kitchen may already have started preparing the food. Returning those ingredients automatically would make inventory inaccurate. The prototype therefore only supports automatic stock return before dispatch.

## Priority queue and ETA questions

### 18. What is `heapq`?
`heapq` is a Python module that implements a min-heap. It gives the smallest entry first, which is useful when an order with a smaller priority number must be dispatched first.

### 19. Why are priority values 1, 2 and 3?
Lower numbers mean higher priority: Express is 1, Bulk is 2, Standard is 3. The value is an intentional rule chosen for the project.

### 20. How does FIFO work inside one tier?
Each order receives an increasing sequence number when it is created. For two orders with the same priority, the smaller (earlier) sequence number is removed from the heap first.

### 21. How is a Bulk order identified?
If the customer chooses Standard and the total quantity of food units reaches the threshold set by the manager, the order is classified as Bulk. Express remains the highest tier.

### 22. How does the program assign a workstation?
It calculates the total preparation minutes of orders currently marked Preparing at each station. It chooses the station with the smallest total. Station name is used to break equal-workload ties consistently.

### 23. How is ETA calculated?
For an assigned order, ETA is the current workload on the chosen station plus the new order's preparation minutes. For pending orders, the program simulates the pending queue in priority order, assigning each one to the currently least-loaded projected station.

### 24. Is ETA exact?
No. It is a planning estimate based on entered preparation times and the current queue. It does not know whether a chef is delayed, whether equipment fails or whether two dishes can be prepared simultaneously.

### 25. Why do you use the sum of preparation time × quantity?
It is a conservative and easy-to-explain estimate that assumes one station handles the order's items sequentially. A more advanced version could model parallel preparation, but that would require additional scheduling rules and data.

## Pricing and analytics questions

### 26. How is the final bill calculated?
The program adds dish price multiplied by quantity to get subtotal. Express orders may add a configurable surcharge. The configured tax percentage is applied to subtotal plus surcharge. The final bill is their sum.

### 27. Are your tax values legally authoritative?
No. The percentage is a configurable project input for demonstrating arithmetic. Actual rates depend on the real business and applicable rules.

### 28. What do the analytics show?
They summarise order counts and order value, count units sold by dish, group order value by order date, total ingredient quantities reserved by orders and show current Preparing workload by station.

### 29. Why is cancelled order demand excluded from popular dishes?
A cancelled order should not be treated as a completed sale or valid demand in this simple sales summary. The analytics skip cancelled orders.

## Frontend, storage and limitations

### 30. What is Streamlit?
Streamlit is a Python library for building interactive browser-based data applications. The project uses Streamlit widgets such as buttons, inputs, forms, metrics and charts.

### 31. What is `st.session_state` used for?
Streamlit reruns the script when a user interacts with a widget. Session state keeps temporary customer data such as the cart and last order ID across those reruns.

### 32. Why is the manager PIN not full security?
The PIN is a simple classroom access gate. A production system would need proper user accounts, secure password hashing, access control, HTTPS and server-side protection.

### 33. Why use JSON instead of a database?
JSON is easy to inspect and maps directly to dictionaries. It avoids installing and explaining a database server for this beginner-level project. It is suitable for the single-machine demonstration, not simultaneous multi-user writes.

### 34. What happens if two customers submit orders at exactly the same time from two devices?
This version is designed for one running local demonstration. JSON file storage does not provide safe multi-user transaction locking. A production system would use a database and transaction controls.

### 35. What are the limitations and future scope?
Limitations include simple manager PIN access, one-machine JSON persistence, generic workstations, estimated rather than live ETAs, no expiry-batch management and no payment gateway. Future improvements could include a database, multiple user accounts, station specialisation, live timing and supplier/replenishment reports.

## Function-to-concept map

| Function | Concept to explain |
|---|---|
| `load_all_data` | JSON file handling, dictionaries |
| `check_recipe_stock` | loops, conditions, nested dictionaries |
| `parse_recipe_text` | strings, split, conversion, validation |
| `place_order` | functions, loops, dictionaries, transactional validation |
| `calculate_bill` | arithmetic, conditions, percentages |
| `get_pending_heap` | tuples and `heapq` |
| `estimate_pending_etas` | loops, sorting priority, workload calculations |
| `dispatch_next_order` | min-heap, least-loaded choice, dictionary updates |
| `get_popular_dishes` | loops and dictionary counting |
