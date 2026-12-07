"""Optional real browser tests: install Playwright and its Chromium browser locally."""
from playwright.sync_api import sync_playwright
from server import make_server
import tempfile, threading

ROUTES=['help','compass','report','reports','track','map','circle/BLR-012',
        'explore','dossiers','dossier/BLR-042','analysis','transparency',
        'academy','action','petitions','accountability','learn','simulator',
        'medical','rights','resources','method','about','admin']
with tempfile.TemporaryDirectory() as d:
    s=make_server('127.0.0.1',0,d+'/test.sqlite3','test-password-very-long')
    t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    url=f'http://127.0.0.1:{s.server_port}'
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            phone=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=3,is_mobile=True,has_touch=True)
            desktop=browser.new_page(viewport={'width':1440,'height':900})
            errors=[]
            for page in (phone,desktop):
                page.on('pageerror',lambda e:errors.append(str(e)))
            for route in ROUTES:
                phone.goto(url+'/#'+route)
                phone.locator('h1').wait_for()
                assert phone.locator('html.arm-phone').count(),route
                assert phone.locator('.phone-tabs').is_visible(),route
                assert not phone.locator('.site-head').is_visible(),route
                assert phone.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),route
                assert 'Unable to load' not in phone.locator('h1').inner_text(),route
            phone.goto(url+'/#dossiers')
            phone.locator('#phone-circle-search').fill('Hebbal')
            assert phone.locator('.index-link:visible').count()==1
            phone.goto(url+'/#map')
            phone.get_by_role('button',name='Zoom in').click()
            assert phone.locator('.map-panel.phone-zoom-2').count()==1
            assert phone.locator('.phone-tabs a').count()==4
            phone.locator('[data-phone-tab="action"]').click()
            phone.locator('.phone-section-hub').wait_for()
            assert phone.locator('[data-phone-tab="action"]').get_attribute('aria-current')=='page'
            phone.locator('.phone-section-hub').get_by_role('link',name='Track a receipt').click()
            phone.locator('#code').wait_for()
            assert phone.locator('[data-phone-tab="action"]').get_attribute('aria-current')=='page'
            phone.goto(url+'/#report')
            phone.locator('#fictional').check()
            phone.get_by_role('button',name='Submit test report ↗').click()
            phone.locator('output').filter(has_text='Private test receipt:').wait_for()
            receipt=phone.locator('output').inner_text().split()[3]
            desktop.goto(url+'/#track')
            assert not desktop.locator('html.arm-phone').count()
            assert desktop.locator('.site-head').is_visible()
            assert not desktop.locator('.phone-tabs').is_visible()
            desktop.locator('#code').fill(receipt)
            desktop.get_by_role('button',name='Look up status ↗').click()
            desktop.locator('output').filter(has_text='pending').wait_for()
            # Rotate/resize without restarting the application or losing a typed receipt.
            phone.goto(url+'/#track')
            phone.locator('#code').fill(receipt)
            phone.set_viewport_size({'width':844,'height':390})
            assert phone.locator('html.arm-phone').count()
            assert phone.locator('#code').input_value()==receipt
            phone.set_viewport_size({'width':320,'height':568})
            assert phone.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
            assert not errors,errors
            browser.close()
            print('Phone routes, navigation, directory search, map zoom, cross-device tracking, landscape and compact viewport passed.')
    finally:
        s.shutdown();s.server_close();t.join()
