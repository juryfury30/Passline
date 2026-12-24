# Tiffin Club redesign and verification

## From browsing to pickup

The [previous menu](screens/before-menu.jpg) used the first viewport for a large illustration and introduction. The [new desktop menu](screens/menu-1440.jpg) and [mobile menu](screens/menu-390.jpg) open directly on search, stock filters and ranked dishes. The three-column grid becomes two columns at 980 px and one at 620 px. The most ordered label uses actual non-cancelled unit counts. Missing photography uses a category label. A zero-result search offers Clear filters.

[Details](screens/details.jpg) shows recipe ingredients and quantity. [Cart](screens/cart.jpg) handles edits before [Checkout](screens/checkout.jpg). Stock and changes to the reviewed quote are checked before saving. [Confirmation](screens/confirmation.jpg) and [tracking](screens/tracking.jpg) share the same order record. A signed-in customer account is unnecessary. Customers need the original ordering session to see names, notes and receipts.

## Kitchen operations

[Login](screens/ops-login.jpg) leads to a [workload overview](screens/ops-overview-1440.jpg). A section rail becomes a compact mobile index. [Ranked tickets](screens/ops-orders.jpg) show assignment, notes and the relevant next action. [Workstations](screens/ops-stations.jpg) compare assigned minutes against a configurable limit. [Inventory](screens/ops-inventory.jpg) links stock to affected recipes. [Menu administration](screens/ops-menu.jpg) pairs a recipe editor with a searchable catalogue. [Analytics](screens/ops-analytics.jpg) labels values directly, with zero-history guidance. [Settings](screens/ops-settings.jpg) separates pricing from scheduling. [Reset](screens/ops-reset.jpg) requires explicit acknowledgement.

## Design system

A tilted stacked lunchbox identifies both portals. Tomato #C62F19 marks ordering actions, butter #FFDC64 highlights pickup information, lilac #E5DFFF backs missing imagery and blue #303DA1 marks operations. Ink #191927 and muted #585864 sit on white or pale grey. Status text accompanies semantic success, warning and error treatments. Borders separate flat surfaces. Elevation is reserved for overlays. Streamlit's local sans face supports tightly spaced display headings, 19–23 px dish names, 15–16 px body and 13–14 px supporting labels. Spacing follows 4, 8, 12, 16, 24 and 40 px steps. Main buttons target 44 px. Material Symbols pair with text. Focus outlines, 150 ms transitions and reduced-motion overrides are in ui/base.css.

## References and decisions

- [Swiggy](https://www.swiggy.com/city/patiala/roll-xpress-patiala-city-rest1355943) informed visible prices and direct Add. [Uber Eats](https://www.ubereats.com/store/bombay-eats-wraps-streeterville/j5V4zI3eS5-RUCkCRWXW1w) informed the popularity cue.
- [Deliveroo](https://deliveroo.co.uk/menu/london/eltham-park-and-oxleas/eltham-sushi-bar-97-westmount-road) informed category browsing and ingredient disclosure. [DoorDash pickup](https://help.doordash.com/en-us/merchants/article/what-is-doordash-pickup) helped separate the estimate from a Ready signal.
- [Toast KDS](https://pos.toasttab.com/hardware/kitchen-display-system) informed ticket hierarchy and station bottlenecks. [Square KDS](https://squareup.com/help/us/en/article/8171-complete-orders-with-square-kds) informed explicit handoffs. [Lightspeed](https://k-series-support.lightspeedhq.com/hc/en-us/articles/6686397618843-Par-levels) informed side-by-side thresholds and quantities.
- [Dribbble menu exploration](https://dribbble.com/shots/27889922--Digital-Restaurant-Menu-App-MenuVA) and [shadcn navigation](https://ui.shadcn.com/blocks/sidebar) informed image density and separation of operational navigation. All interaction code remains procedural Streamlit.

## Tools and findings

Web and image search supported reference research. ECC frontend design direction guided hierarchy and empty states. Browser QA guided isolated runs and viewport checks. Built-in imagegen, Windows System.Drawing and Pillow supported original [local images](HIGGSFIELD_ASSET_PLAN.md), extraction and upload checks. Parallel customer, operations and backend agents implemented and reviewed their areas. Python Playwright drove installed Chrome against temporary sample copies. Chrome DevTools MCP inspected the running app and Lighthouse. Streamlit AppTest and pytest covered business logic and UI state. Git and file hashes checked the working tree. The repository navigation guide referenced by the supplement was absent.

- Baseline 50 tests passed. Expanded suite 64 passed, including stale writes, rounding, invalid recipes, changed checkout prices, receipts across sessions and stock refunds.
- Customer Chrome run covered search, filtering, details, cart edits, empty state, Standard ₹483, Express ₹103.95, Bulk ₹756, order lookups, sold-out controls and combined shortage rejection.
- Manager Chrome run seeded three orders using the backend, then exercised PIN failure and success, queue rank, assignment, Ready, completion, cancellation, refund, station creation, low stock, replenishment, recipe creation and edit, upload, analytics, customer pricing after settings changes, reset and logout.
- The first review also verified physical stock corrections, guarded removal of an idle station, and deletion of a test photo and dish. Both browser scripts passed with no captured page or console errors. The five live data files matched their initial hashes in that review.
- The follow-up run passed 66 tests in 42.82 seconds. Failed first-run saves now roll back newly created files. Pricing validation rejects nonfinite strings. Add and Details count portions already in the cart, with a Chrome regression for the last portion. Shared stock across recipes is checked again at checkout.
- [Preparing tickets](screens/ops-preparing.jpg) retain the stage filter and show placement dates so managers can distinguish older orders. The review used [Square KDS](https://squareup.com/us/en/point-of-sale/restaurants/kitchen-display-system) for ticket visibility and [Uber Eats pickup](https://help.uber.com/ubereats/restaurants/article/how-to-place-an-order-for-pickup?nodeId=51b6a2ab-4b92-4f1b-ad1e-53980e47b1e1) for the order review sequence.
- Contact sheet review exposed a race between screenshot capture and lazy image loading at 1920 px. The browser helper now waits for visible images, and the [replacement capture](screens/menu-1920.jpg) shows all six visible photos.
- Menu and overview captures cover 1920×1080, 1440×900, 1280×800, 768×1024, 390×844 and 360×800. [All captures](screens/) include additional mobile views. The scripts check page overflow, broken loaded images, exceptions and console errors.
- Screenshot review led to aligned prices, tighter headings, a centered login, a smaller staff header, a corrected mobile reset label and inline cart feedback. The editor now keeps the chosen ID after a rename. Desktop menu Lighthouse snapshot accessibility improved from 98 to 100 after correcting heading order. Best practices scored 100. SEO scored 67 and agentic browsing 33. No public hosting or crawler setup was added.
- Validation used Chrome on Windows and emulated viewport sizes. Other browsers, physical touch devices and manual screen reader testing remain unverified. Automated checks sample key paths. They do not certify accessibility or cover every input combination.

See [architecture limits](PROJECT_ARCHITECTURE.md) before using with real orders. No public deployment, payment integration or external analytics service is included.
