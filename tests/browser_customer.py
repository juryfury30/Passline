"""Run with python tests/browser_customer.py using Playwright and Chrome."""
import json

from playwright.sync_api import expect

from browser_support import kitchen, shot


def exercise(page, project):
    page.set_default_timeout(8000)

    def click(key):
        page.locator(f".st-key-{key} button").click()
        page.wait_for_timeout(400)

    def button(label):
        page.get_by_role("button", name=label, exact=True).click()
        page.wait_for_timeout(400)

    def change(key, value):
        field = page.locator(f".st-key-{key} input")
        field.fill(str(value))
        field.press("Enter")
        page.wait_for_timeout(450)

    def check(value):
        expect(page.locator("body")).to_contain_text(value)

    def read(name):
        return json.loads((project / f"data/{name}.json").read_text(encoding="utf8"))

    def update(name, data):
        (project / f"data/{name}.json").write_text(json.dumps(data), encoding="utf8")

    def capture(name):
        page.evaluate("document.querySelector('[data-testid=stMain]').scrollTop=0")
        shot(page, name)

    check("Paneer Tikka Wrap")
    for width, height in [(1920,1080),(1280,800),(768,1024),(390,844),(360,800),(1440,900)]:
        page.set_viewport_size({"width":width,"height":height})
        capture(f"menu-{width}")

    click("nav_cart")
    check("Your cart is empty")
    button("Browse menu")
    change("dish_search", "mint sauce")
    expect(page.locator(".plate")).to_have_count(1)
    change("dish_search", "")
    page.get_by_text("Burgers", exact=True).first.click()
    expect(page.locator(".plate")).to_have_count(1)
    button("Clear filters")
    click("details_M101")
    check("Recipe ingredients")
    shot(page, "details")
    button("Add to cart")
    check("Cart (1)")
    check("1 in cart")
    click("add_to_cart_M102")
    click("add_to_cart_M103")
    click("nav_cart")
    change("edit_M101", 3)
    check("Cart (5)")
    change("edit_M101", 2)
    click("remove_M103")
    check("483.00")
    capture("cart")
    click("nav_customer_portal")
    click("nav_cart")
    check("483.00")

    for number, tier, total in [(1001,"Standard",483),(1002,"Express",103.95),(1003,"Bulk",756)]:
        if number > 1001:
            click("nav_customer_portal")
            click("add_to_cart_M103")
            click("nav_cart")
            if tier == "Bulk":
                change("edit_M103", 8)
            else:
                page.get_by_text("Express", exact=True).first.click()
                check("Express surcharge")
        click("checkout")
        check(f"{total:.2f}")
        if number == 1001:
            button("Confirm and place order")
            check("Enter a customer name")
        change("checkout_customer_name", "Asha")
        if number == 1001:
            capture("checkout")
        button("Confirm and place order")
        check(f"Order #{number} confirmed")
        order = read("orders")[str(number)]
        assert order["tier"] == tier and order["total"] == total
        check("Pending")
        expect(page.locator('.pickup-status [aria-current="step"]')).to_have_text("Pending")
        if number == 1001:
            capture("confirmation")
        click("refresh_tracking")
        check(tier)
        if number == 1003:
            capture("tracking")
    page.set_viewport_size({"width":390,"height":844})
    click("recent_1002")
    expect(page.locator(".pickup-status")).to_contain_text("Express")
    change("track_order_id", 1001)
    check("Standard")
    capture("tracking-mobile")
    click("nav_customer_portal")
    inventory = read("inventory")
    inventory["Paneer"]["stock"] = 0
    inventory["Cheese Slice"]["stock"] = 1
    update("inventory", inventory)
    settings = read("settings")
    settings["gst_percent"] = 12
    update("settings", settings)
    click("refresh_menu")
    check("Sold out")
    expect(page.locator(".st-key-add_to_cart_M101 button")).to_have_count(1)
    expect(page.locator(".st-key-add_to_cart_M101 button")).to_be_disabled()
    page.get_by_text("In stock only", exact=True).click()
    expect(page.locator(".st-key-add_to_cart_M101")).to_have_count(0)
    click("add_to_cart_M102")
    expect(page.locator(".st-key-add_to_cart_M102 button")).to_be_disabled()
    click("details_M102")
    check("Your cart already contains all available portions")
    page.keyboard.press("Escape")
    inventory["Cheese Slice"]["stock"] = 6
    update("inventory", inventory)
    click("refresh_menu")
    click("add_to_cart_M105")
    click("nav_cart")
    change("edit_M102", 4)
    change("edit_M105", 4)
    check("Tax (12%)")
    capture("cart-mobile")
    click("checkout")
    change("checkout_customer_name", "Noor")
    capture("checkout-mobile")
    button("Confirm and place order")
    check("Cheese Slice")
    assert read("inventory") == inventory and len(read("orders")) == 3


if __name__ == "__main__":
    with kitchen() as (page, project):
        exercise(page, project)
    print("Customer journey passed")
