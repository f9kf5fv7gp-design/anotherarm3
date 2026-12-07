"""Optional browser smoke test. Requires Playwright and local Chromium."""
from playwright.sync_api import sync_playwright
from server import make_server
import threading,tempfile, shutil
with tempfile.TemporaryDirectory() as d:
 s=make_server('127.0.0.1',0,d+'/db.sqlite3','test-password-very-long')
 t=threading.Thread(target=s.serve_forever,daemon=True); t.start()
 url=f'http://127.0.0.1:{s.server_port}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
   page=browser.new_page()
   errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(url+'/#compass')
   page.locator('#fictional').check()
   page.get_by_role('button',name='Begin fictional session ↗').click()
   page.get_by_role('button',name='Unsafe →',exact=True).click()
   page.get_by_role('button',name='Medical →',exact=True).click()
   page.get_by_role('button',name='Not now →',exact=True).click()
   page.get_by_text('Session completed.').wait_for()
   page.goto(url+'/#report')
   page.locator('#fictional').check()
   page.get_by_role('button',name='Submit test report ↗').click()
   page.locator('output').filter(has_text='Private test receipt:').wait_for()
   code=page.locator('output').inner_text().split()[3]
   page.goto(url+'/#track')
   page.locator('#code').fill(code)
   page.get_by_role('button',name='Look up status ↗').click()
   page.locator('output').filter(has_text='pending').wait_for()
   page.goto(url+'/admin')
   page.locator('#password').fill('test-password-very-long')
   page.get_by_role('button',name='Sign in ↗').click()
   page.get_by_text('Unsafe / Medical / Not now').wait_for()
   page.get_by_role('button',name='approved',exact=True).click()
   page.locator('.record').filter(has_text='approved').wait_for()
   page.goto(url+'/#track')
   page.locator('#code').fill(code)
   page.get_by_role('button',name='Look up status ↗').click()
   page.locator('output').filter(has_text='approved').wait_for()
   page.goto(url+'/#petitions')
   page.get_by_role('button',name='Submit for moderation ↗').click()
   page.goto(url+'/admin')
   page.locator('.record').filter(has_text='Improve access to support services').get_by_role('button',name='Open for voting').click()
   page.goto(url+'/#petitions')
   page.locator('.record').filter(has_text='Improve access to support services').get_by_role('button',name='Vote ↗').click()
   page.locator('.record').filter(has_text='Improve access to support services').locator('.number').filter(has_text='1').wait_for()
   assert not errors,errors
   print('Browser flow passed: Compass, report, admin review, tracking, petition and vote.')
   browser.close()
 finally:
  s.shutdown(); s.server_close(); t.join()
