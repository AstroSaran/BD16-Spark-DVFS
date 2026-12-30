"""Test the downloaded file without a network, API, scheduler, imports and mobile layout."""
import base64, shutil, sys, subprocess, time, urllib.request, json, gzip, os
from pathlib import Path
from playwright.sync_api import sync_playwright
folder=Path('run')
spark='--spark' in sys.argv
p=subprocess.Popen([sys.executable,*([] if spark else ['-S']),'serve.py','--port','0',*(['--spark'] if spark else [])],stdout=subprocess.PIPE,text=True)
def screenshot(page,tag):
    # Capture only the project's own deterministic test input on the hosted test runner.
    if os.environ.get('GITHUB_ACTIONS')=='true':
        data=page.screenshot(type='jpeg',quality=78)
        for offset in range(0,len(data),3000):
            print('IMAGE',tag,offset,base64.b64encode(data[offset:offset+3000]).decode())
try:
    http=p.stdout.readline().strip()
    assert http.startswith('http://127.0.0.1:')
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=shutil.which('google-chrome'),headless=True)
        for link in ([(folder/'BD16_Offline.html').resolve().as_uri(),http] if not spark else [http]):
            page=b.new_page(viewport={'width':1500,'height':1050})
            page.set_default_timeout(15000)
            errors=[]
            page.on('pageerror',lambda e: (errors.append(str(e)),print('JS ERROR',e,flush=True)))
            if link!=http:page.context.set_offline(True)
            page.goto(link)
            page.wait_for_function('run && run.count>=4')
            assert page.evaluate("run.rows.every(x=>x.answer===run.rows[0].answer)")
            assert page.evaluate("run.rows[0].slots===2&&run.rows[1].slots===4")
            if link!=http:
                page.wait_for_function('run.count>=11')
                assert page.locator('#liveTitle').inner_text()=='Browser benchmark'
                assert 'YARN' in page.locator('.scopeBar').inner_text()
                screenshot(page,'desk')
                page.set_viewport_size({'width':390,'height':844})
                page.wait_for_timeout(250)
                screenshot(page,'phone')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.set_viewport_size({'width':1440,'height':980})
                page.locator('[data-plan="4"]').click()
                page.wait_for_function('run.rows.at(-1).policy==="4" && run.rows.at(-1).slots===4')
                page.locator('#budget').fill('5')
                page.wait_for_function('run.rows.at(-1).target===5')
                page.locator('#toggle').click()
                page.wait_for_timeout(150)
                before=page.evaluate('run.count')
                page.wait_for_timeout(900)
                assert before==page.evaluate('run.count')
                page.locator('#toggle').click()
                page.wait_for_function('n=>run.count>n',arg=before)
                page.locator('#stop').click()
                page.locator('[data-plan="ml"]').click()
                page.locator('#toggle').click()
                page.wait_for_function('run.count>=3&&run.policy==="ml"')
                page.wait_for_function('document.querySelector("#decisionTitle").textContent.includes("assist")')
                page.locator('#cadence').select_option('250')
                page.locator('#compare').click()
                page.wait_for_function('run.race && run.count===12 && run.state==="Stopped"')
                assert page.evaluate("run.rows.filter(x=>x.policy==='paired'&&x.slots===2).length===5")
                assert page.locator('#race').inner_text().startswith('Comparison complete')
                page.locator('#configure').click()
                page.locator('#job').select_option('InDegree')
                page.locator('#source').select_option('file')
                page.locator('#inputFile').set_input_files({'name':'edges.csv','mimeType':'text/csv','buffer':b'source,target\n1,2\n2,1\n3,2\n0,2\n'})
                page.locator('#start').click()
                page.wait_for_function('run.job==="InDegree"&&run.count>0')
                assert page.evaluate('run.rows[0].answer')==3
                page.locator('#stop').click()
                page.locator('[data-page="history"]').click()
                page.locator('summary').first.click()
                with page.expect_download() as d:page.locator('[data-dl]').first.click()
                assert d.value.suggested_filename.endswith('.csv')
                page.locator('[data-page="live"]').click()
            else:
                page.locator('#configure').click()
                page.locator('#engine').select_option('Spark' if spark else 'Python')
                page.locator('#size').select_option('102101')
                page.locator('#start').click()
                page.wait_for_function('run.engine!=="Browser"&&run.count>=2',timeout=95000)
                page.locator('#toggle').click()
                page.wait_for_function('!run.busy',timeout=45000)
                print('CHECK server',page.evaluate('run.rows[0]'),flush=True)
                assert page.evaluate('run.rows[0].answer===39 && run.rows[1].answer===39')
                assert not spark or page.evaluate('run.rows[0].jobs.length===3')
            page.locator('[data-page="replay"]').click()
            page.wait_for_selector('#timeline button')
            assert page.locator('#delayResults tbody tr').count()==6
            assert '23.92%' in page.locator('#delayResults tbody tr').first.inner_text()
            page.locator('#dmode').select_option('unchanged plan')
            assert '-5.62%' in page.locator('#delayResults').inner_text()
            page.locator('#dmode').select_option('replanned')
            assert page.locator('#timeline button').count()==6
            page.locator('#timeline button').nth(3).click()
            page.locator('#split').select_option('Full')
            page.locator('#workload').select_option('CrossBlock')
            page.locator('#repeat').select_option('10')
            page.wait_for_function("document.querySelector('#savedStats').textContent.includes('-6.0')")
            page.locator('[data-page="yarn"]').click()
            assert page.locator('#yTiming button').count()==6
            if link!=http:screenshot(page,'yarn')
            assert 'container_' in page.locator('#yReceipt').inner_text()
            page.locator('#yTiming button').first.click()
            assert '1536' in page.locator('#yReceipt').inner_text()
            page.locator('#yPair').select_option('4')
            page.locator('#yShape').select_option(index=1)
            assert '4089.0' in page.locator('#yApp').inner_text()
            assert page.locator('#yCold tbody tr').count()==5
            page.locator('[data-page="models"]').click()
            assert page.locator('#heat tbody tr').count()==8
            page.locator('[data-page="live"]').click()
            assert not errors,errors
            print('PASS','hosted' if link==http else 'disconnected',flush=True)
            page.close()
        b.close()
finally:
    p.terminate()
    p.wait(timeout=45)
