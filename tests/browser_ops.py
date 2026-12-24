"""Run with python tests/browser_ops.py. Uses disposable sample records."""
import json
import sys
from browser_support import ROOT, kitchen, shot

sys.path.insert(0, str(ROOT))
from backend.orders import place_order


def run(page, project):
    def read(name):
        return json.loads((project / "data" / f"{name}.json").read_text(encoding="utf8"))

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def wait(text):
        page.get_by_text(text, exact=False).first.wait_for()

    def tab(label, file):
        page.locator(".st-key-manager_navigation").get_by_text(label, exact=True).click()
        page.get_by_role("heading", name=label, exact=True).wait_for()
        page.locator('[data-testid="stMain"]').evaluate("el=>el.scrollTop=0")
        shot(page, f"ops-{file}")
        page.set_viewport_size({"width":390, "height":844})
        shot(page, f"ops-{file}-390")
        page.set_viewport_size({"width":1440, "height":900})
        print(file, flush=True)

    def fill(label, text):
        page.get_by_label(label, exact=True).first.fill(str(text))

    page.set_default_timeout(10000)
    data = {k: read(k) for k in ["orders", "menu", "settings", "stations", "inventory"]}
    for user, cart, tier in [("Asha", {"M103": 1}, "Standard"), ("Rohan", {"M104": 8}, "Standard"),
                             ("Ira", {"M101": 1}, "Express")]:
        assert place_order(data, user, cart, tier, "Extra chutney" if user == "Ira" else "")[0]
    for k, value in data.items():
        (project / "data" / f"{k}.json").write_text(json.dumps(value), encoding="utf8")

    button("Manager").click()
    wait("Manager sign in")
    shot(page, "ops-login")
    fill("Manager PIN", "0000")
    button("Login").click()
    wait("Incorrect PIN")
    fill("Manager PIN", "2468")
    button("Login").click()
    wait("Supply check")
    assert page.locator(".ops-facts strong").first.inner_text() == "3"
    for w, h in [(1920,1080),(1280,800),(768,1024),(390,844),(360,800),(1440,900)]:
        page.set_viewport_size({"width":w, "height":h})
        shot(page, f"ops-overview-{w}")
    tab("Orders & Kitchen", "orders")
    assert "Ira" in page.locator(".ops-ticket").first.inner_text()
    button("Dispatch next order").click()
    wait("dispatched to")
    assert read("orders")["1003"]["station"] == "Station 1"
    assert "Rohan" in page.locator(".ops-ticket").first.inner_text()
    page.get_by_text("Preparing (1)", exact=True).click()
    page.locator('.ops-ticket[data-stage="Pending"]').first.wait_for(state="detached")
    shot(page, "ops-preparing")
    button("Mark Ready").click()
    wait("is now Ready")
    wait("No tickets at this stage")
    page.get_by_text("Active", exact=True).click()
    button("Complete").click()
    wait("marked Completed")
    assert read("orders")["1003"]["status"] == "Completed"
    page.locator(".st-key-ticket_1001").get_by_text("Cancel", exact=True).click()
    button("Confirm cancellation").click()
    wait("reserved ingredients returned")
    assert read("inventory")["Potato"]["stock"] == 8
    tab("Workstations", "stations")
    fill("New workstation name", "Station 3")
    button("Add workstation").click()
    wait("Station 3 added")
    assert "Station 3" in read("stations")
    assert button("Remove workstation").is_disabled()
    page.get_by_text("Confirm removal", exact=True).click()
    button("Remove workstation").click()
    wait("removed.")
    assert len(read("stations")) == 2
    tab("Inventory", "inventory")
    page.get_by_text("New ingredient", exact=True).click()
    fill("Ingredient name", "Basil")
    button("Add ingredient").click()
    wait("Added Basil")
    wait("Out of stock")
    page.get_by_role("combobox").first.click()
    page.keyboard.type("Basil")
    page.keyboard.press("Enter")
    wait("On hand · 0 kg")
    button("Add stock").click()
    wait("Added 1 kg of Basil")
    assert read("inventory")["Basil"]["stock"] == 1
    page.get_by_text("Correct physical count", exact=True).click()
    fill("Physical count (kg)", 2)
    page.get_by_text("Replace the current quantity", exact=True).click()
    button("Save physical count").click()
    wait("Stock for Basil updated")
    assert read("inventory")["Basil"]["stock"] == 2
    tab("Menu & Recipes", "menu")
    fill("Dish ID", "M500")
    fill("Dish name", "Basil toast")
    fill("Recipe per portion", "Basil=0.1; Bread=1")
    button("Save dish").click()
    wait("Basil toast saved")
    page.get_by_role("combobox").first.click()
    page.keyboard.type("M500")
    page.keyboard.press("Enter")
    wait("Upload photo")
    fill("Recipe per portion", "Basil=0.2; Bread=2")
    fill("Dish name", "Basil toast duo")
    button("Save dish").click()
    wait("Basil toast duo saved")
    assert read("menu")["M500"]["recipe"]["Bread"] == 2
    wait("Upload photo")
    page.locator('input[type=file]').set_input_files(project / "static/dishes/M105.jpg")
    button("Save photo").click()
    wait("Photo saved")
    assert list((project / "static/dishes").glob("M500.*"))
    page.get_by_text("Remove photo", exact=True).click()
    button("Confirm photo removal").click()
    wait("Photo removed.")
    assert not list((project / "static/dishes").glob("M500.*"))
    page.get_by_text("Remove dish", exact=True).click()
    button("Confirm dish removal").click()
    wait("removed from the menu")
    assert "M500" not in read("menu")
    tab("Analytics", "analytics")
    wait("Cold Coffee")
    assert "Masala Fries" not in " ".join(page.locator(".ops-bars").all_inner_texts())
    tab("Settings", "settings")
    for i, value in enumerate([12,15,6,25]):
        page.get_by_role("spinbutton").nth(i).fill(str(value))
    button("Save settings").click()
    wait("Settings saved")
    assert read("settings")["bulk_order_threshold"] == 6
    assert read("settings")["gst_percent"] == 12
    button("Menu").click()
    page.locator(".st-key-add_to_cart_M103 button").click()
    wait("Cart (1)")
    page.locator(".st-key-nav_cart button").click()
    wait("Tax (12%)")
    wait("priority (+15%)")
    wait("6+ items")
    button("Manager").click()
    tab("Demo Data", "reset")
    assert button("Reset all demo data").is_disabled()
    page.get_by_text("I understand this cannot be undone.").click()
    button("Reset all demo data").click()
    wait("Sample data restored")
    assert not read("orders") and "M500" not in read("menu")
    assert "Basil" not in read("inventory") and read("settings")["gst_percent"] == 5
    button("Logout").click()
    wait("Manager sign in")


if __name__ == "__main__":
    with kitchen() as (page, project):
        run(page, project)
    print("Manager flow passed")


