"""Open the one-file public demonstration with network access disabled."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright
with sync_playwright() as browser:
    engine=browser.chromium.launch(executable_path=shutil.which('google-chrome'),headless=True)
    for width,height in [(1440,970),(390,844)]:
        page=engine.new_page(viewport={'width':width,'height':height})
        failures=[]
        page.on('pageerror',lambda exc: failures.append(str(exc)))
        page.on('request',lambda r:failures.append('web request') if r.url.startswith(('http:','https:')) else None)
        page.context.set_offline(True)
        page.goto(Path('BD16_Live.html').resolve().as_uri())
        page.wait_for_function("document.getElementById('workers').children.length>=2")
        page.wait_for_function("/^Batch [1-9]/.test(document.getElementById('phase').textContent) || document.getElementById('phase').textContent.includes('batches')")
        page.locator('#toggle').click()
        page.locator('[data-page=yarn]').click()
        assert page.locator('#yTiming button').count()==6
        assert '1024' in page.locator('#yReceipt').inner_text()
        page.locator('#yShape').select_option(index=1)
        assert '1536' in page.locator('#yReceipt').inner_text()
        page.locator('#yPair').select_option('4')
        assert page.locator('#dagCards button').count()==3
        assert '1024' in page.locator('#dagContainers').inner_text()
        page.locator('#dagPair').select_option('7')
        page.locator('#dagPath').select_option('LLL')
        assert '1536' in page.locator('#dagContainers').inner_text()
        page.locator('#dagCards button').first.click()
        assert 'shuffle written' in page.locator('#dagDetail').inner_text()
        assert 'container_' in page.locator('#yReceipt').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.locator('[data-page=replay]').click()
        page.wait_for_selector('#timeline button')
        assert page.locator('#delayResults tbody tr').count()==6
        page.locator('#dmode').select_option('unchanged plan')
        assert '-5.62%' in page.locator('#delayResults').inner_text()
        page.locator('[data-page=models]').click()
        assert page.locator('#heat tbody tr').count()==8
        assert not failures,failures
        print('PASS standalone offline',width,height)
        page.close()
    engine.close()
