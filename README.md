# Tiffin Club · Smart Cloud Kitchen

Order food for counter pickup and run the kitchen from one procedural Python application.

[![Tiffin Club pickup menu](docs/screens/menu-1440.jpg)](docs/screens/)

## Run locally

Use Python 3.13 from the project root. These PowerShell commands create a local environment.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8577
```

On macOS or Linux use `python3` and `.venv/bin/python`. Open [Tiffin Club](http://127.0.0.1:8577/). Keep the terminal open.

**Manager access** uses the environment variable `KITCHEN_MANAGER_PIN`, followed by `manager_pin` in `.streamlit/secrets.toml`. Without either, the local demonstration PIN is **2468**. Use the example secrets file as a template and keep the real file private. This PIN gate is intended for classroom use. Log out on shared machines.

## Try it

- Search by dish or ingredient. Open Details for quantities and recipe ingredients. Review Cart and select Standard or Express, then Checkout. No online payments are processed.
- Keep the order number. Track shows the current status after refresh. Personal details and receipts stay in the ordering session. Reloading the browser starts a new session.
- Open Manager in a second tab. Dispatch the highest priority ticket, mark it Ready and complete it at pickup. A pending cancellation restores stock.
- Use Inventory for deliveries and counted corrections. Use Menu & Recipes for prices, categories, recipes and photos. Review workload and add stations in Workstations.
- Settings affect future orders. **Demo Data permanently replaces all five live JSON files**, including history, after confirmation. It leaves photos in place. Use a disposable project copy for demonstrations.

## Verify

```powershell
.venv/Scripts/python -m pip install pytest playwright
.venv/Scripts/python -m pytest tests -q -p no:cacheprovider
.venv/Scripts/python tests/browser_customer.py
.venv/Scripts/python tests/browser_ops.py
```

The browser scripts use installed Chrome, launch their own temporary servers and replace screenshots under `docs/screens`. For Playwright Chromium, run `python -m playwright install chromium` in the activated environment and set `BROWSER_CHANNEL` to an empty string. If Windows denies access to the default pytest temporary directory, append `--basetemp=.venv/pytest-run-01` with a new, unused directory name. Pytest clears that directory before use.

## Project map

- [Architecture and scheduling](docs/PROJECT_ARCHITECTURE.md)
- [Demonstration script](docs/DEMO_SCRIPT.md)
- [Redesign, research and QA](docs/UI_REDESIGN_NOTES.md)
- [Photo assets](docs/HIGGSFIELD_ASSET_PLAN.md)
- [Browser captures](docs/screens/)

Use one local Streamlit server. Keep backups of `data/` and `static/dishes/`. Separate processes cannot coordinate writes, and a system crash can interrupt a multi-file save.
