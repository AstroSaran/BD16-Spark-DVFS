"""Browser smoke test for the standalone file and the local inference server."""
from playwright.sync_api import sync_playwright
import shutil,sys,subprocess,time,urllib.request
from pathlib import Path
run=Path(sys.argv[1] if len(sys.argv)>1 else 'run')
http='http://127.0.0.1:8616'
p=subprocess.Popen([sys.executable,'-S','serve.py','--out',str(run)])
try:
    for _ in range(45):
        try:
            with urllib.request.urlopen(http+'/api/model',timeout=1) as r: assert r.status==200
            break
        except OSError: time.sleep(1)
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=shutil.which('google-chrome'),headless=True)
        for link in [(run/'BD16_Offline.html').resolve().as_uri(),http]:
            page=b.new_page(viewport={'width':1350,'height':940})
            err=[]
            page.on('pageerror',lambda exc:err.append(str(exc)))
            if link.startswith('file'):page.context.set_offline(True)
            page.goto(link)
            page.wait_for_selector('#stages button',timeout=8000)
            assert len(page.locator('#stages button').all())==6
            print('Mode',page.locator('#mode').inner_text())
            if link==http:assert 'Local inference' in page.locator('#mode').text_content()
            page.locator('#stages button').nth(2).click()
            assert '3 / 6' in page.locator('#position').text_content()
            page.locator('#split').select_option('Unseen')
            page.locator('#job').select_option('InHistogram')
            page.locator('#beta').select_option('2.0')
            page.locator('#policy').select_option('Margin')
            page.wait_for_function("document.querySelector('#stepTitle').textContent.includes('InHistogram')")
            page.locator('#bench').click()
            assert page.locator('#scores tbody tr').count()==8
            page.locator('#twin').click()
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not err,err
            page.close()
        b.close()
    print('Standalone replay and local inference passed.')
finally:
    p.terminate()
    p.wait(timeout=10)
