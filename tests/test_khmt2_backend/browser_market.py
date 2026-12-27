"""UI smoke for a server with recent prices."""
import os
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page=browser.new_page(viewport={"width":375,"height":812},is_mobile=True,has_touch=True)
    errors=[]
    page.on("pageerror",lambda exc: errors.append(str(exc)))
    page.goto(os.getenv("TEST_BASE_URL","http://127.0.0.1:8001"))
    page.locator('a[href="/market"]').click()
    expect(page.locator("#price")).to_contain_text("đ")
    page.get_by_role("button",name="B",exact=True).click()
    expect(page.locator("#deduct")).to_contain_text("hạng B")
    assert page.evaluate("document.body.scrollWidth<=innerWidth")
    page.locator("#search").fill("c21y")
    expect(page.locator("#name")).to_contain_text("C21Y")
    page.locator("#search").fill("no such model")
    expect(page.locator("#hero")).to_be_hidden()
    page.locator("#search").fill("")
    page.locator("#ready").click()
    assert all('Chưa đủ' not in name for name in page.locator("option").all_text_contents())
    page.locator("#observations summary").click()
    page.locator("#observations input").fill("Pixel")
    expect(page.locator("#observations")).to_contain_text("Google Pixel")
    assert page.evaluate('document.body.scrollWidth<=innerWidth')
    assert not errors,errors
    print("PASS market UI")
    browser.close()
