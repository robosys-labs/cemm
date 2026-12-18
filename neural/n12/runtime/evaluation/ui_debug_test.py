"""Optional offline browser integration checks. Requires Playwright and Chromium."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

base=Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    page=browser.new_page(viewport={'width':1360,'height':910})
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto((base/'TRACES.html').as_uri())
    def shot(name):
        if len(sys.argv)>1:
            page.screenshot(path=str(Path(sys.argv[1])/(name+'.png')))
    def click(key):
        page.locator(key).first.click(timeout=2400)
    def has(s):
        assert s in page.locator('body').inner_text(),s
    shot('u10-debug')
    assert not errors,errors
    has('Alias path recovered')
    click('[data-tab="7"]')
    has('Where native meaning reaches the answer')
    shot('u10-efficiency')
    click('[data-tab="0"]')
    click('[data-tab="6"]')
    has('Conditional paths'.upper())
    click('[data-ref="ENTITY/12"]')
    has('ENTITY/12')
    click('[data-tab="3"]')
    click('[data-pool="answer"]')
    click('[data-bind]')
    has('PREFIX IDENTICAL')
    shot('u10-atom')
    click('[data-pair]')
    click('[data-tab="0"]')
    has('Direct type reused')
    for i in range(16):
        page.select_option('#picker',str(i))
        for j in range(7):
            click('[data-tab="'+str(j)+'"]')
            assert page.locator('#body .panel').count()>0
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(i,j)
            assert not errors,(i,j,errors)
            if j==1:
                click('[data-mode="binding"]')
            if j==3:
                click('[data-pool="span"]')
                page.fill('#filter','x')
            if j==4:
                assert 'AUDIT DIFFERS' not in page.locator('body').inner_text()
    page.set_viewport_size({'width':390,'height':844})
    page.select_option('#picker','0')
    shot('u10-mobile')
    for j in range(8):
        click('[data-tab="'+str(j)+'"]')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),j
    assert not errors,errors
    browser.close()
    print('16 cases x 7 views, mobile, bindings, navigation and filtering passed')
