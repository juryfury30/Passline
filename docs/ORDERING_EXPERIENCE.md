# Ordering experience

Run python -m streamlit run app.py from the project root. Set
KITCHEN_MANAGER_PIN or Streamlit's manager_pin before sharing. The
fallback PIN is for local demonstrations.

## Architecture

Streamlit reruns app.py on interaction. Session state holds portal selection,
manager authentication, cart and tracking defaults. Both portals call Python
functions directly. There is no separate HTTP API or trained ML model.
The priority heap, station loads and preparation minutes drive estimates.
Popularity counts units on non-cancelled orders by dish name. Menu order
breaks ties.

Menu recipes reference inventory keys. Checkout validates aggregate demand,
reserves ingredients and records order snapshots, service, tax and time.
Dispatch assigns a workstation. Pending cancellations restore ingredients.
Manager sections cover overview, recipes and media, stock, orders,
workstations, settings, analytics and demo reset.

## Priorities from the audit

1. Keep one checkout and bill preview to avoid conflicting form state.
2. Provide direct paths to the menu, cart and tracking.
3. Let customers correct quantities without rebuilding the cart.
4. Search names, recipes and descriptions with a clear recovery action.
5. Surface in-stock picks and popular categories using actual order counts.
6. Show ingredients in a dialog reachable from each card on small screens.
7. Show locally generated food photos for all ten sample dishes.
8. Improve contrast, focus visibility and responsive navigation across portals.
9. Confirm the order number and provide an explicit status refresh.
10. Limit exposure of personal details and constrain uploaded photo paths.

## Deployment limits

JSON files are replaced individually. A process-local lock and snapshot
check guard against stale writes. Use transactional storage across multiple
servers. Order numbers still allow status lookup. Use authenticated
receipts for private tracking and individual manager accounts for public
deployment. Status updates require a refresh.
