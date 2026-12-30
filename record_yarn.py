"""Record only the public project benchmark, without any user browser data."""
import base64,io,shutil,subprocess,time
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from playwright.sync_api import sync_playwright
from imageio_ffmpeg import get_ffmpeg_exe

out=Path('supplement')
out.mkdir(exist_ok=True)
frames=[]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path=shutil.which('google-chrome'))
    page=browser.new_page(viewport={'width':1480,'height':1036})
    page.set_default_timeout(15000)
    page.context.set_offline(True)
    page.goto(Path('BD16_Live.html').resolve().as_uri())
    page.wait_for_function("document.getElementById('workers').children.length>=2")
    page.wait_for_function("/^Batch [1-9]/.test(document.getElementById('phase').textContent) || document.getElementById('phase').textContent.includes('batches')")
    def record(section,seconds):
        start=time.perf_counter()
        for k in range(seconds*10):
            t=start+k/10
            remaining=t-time.perf_counter()
            if remaining>0:time.sleep(remaining)
            if remaining<-.12 and k:
                frames.append(frames[-1])
            else:
                frames.append((section,page.screenshot(type='jpeg',quality=91)))
    def focus(selector,click=True):
        loc=page.locator(selector).first
        loc.evaluate("e=>e.style.outline='3px solid #7ce7d4'")
        if click:loc.click()
        else:loc.hover()
        return loc
    def clear(loc):
        loc.evaluate("e=>e.style.outline=''")
        page.mouse.move(1,1)
    def centre(selector):
        page.locator(selector).evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
        page.wait_for_timeout(180)
    record(0,5)
    page.locator('#toggle').click()
    page.locator('[data-page=yarn]').click()
    assert '1024' in page.locator('#yReceipt').inner_text()
    record(1,5)
    centre('#dagPanel')
    assert 'Job 57' in page.locator('#dagSummary').inner_text()
    for item in (0,1,2):
        stage=page.locator('#dagCards button').nth(item)
        stage.click()
        assert 'Stage '+str(65+item) in page.locator('#dagDetail').inner_text()
        assert ('1024' if item==1 else '1536') in page.locator('#dagContainers').inner_text()
        if item==1:
            page.locator('#dagPanel').screenshot(path=str(out/'job57.png'))
        record(2+item,5)
    page.locator('#dagPath').select_option('LLL')
    assert 'Job 56' in page.locator('#dagSummary').inner_text()
    assert '6528' in page.locator('#dagFoot').inner_text()
    record(5,6)
    page.locator('[data-page=replay]').click()
    centre('#stress')
    page.locator('#dmode').select_option('unchanged plan')
    assert '-5.62%' in page.locator('#delayResults').inner_text()
    record(6,6)
    page.locator('#dmode').select_option('replanned')
    assert '17.93%' in page.locator('#delayResults').inner_text()
    record(7,6)
    browser.close()
assert len(frames)==430
chapters=[
('Local timing','PageRank runs on browser workers. These counters measure local computation on a generated graph.','LIVE BROWSER TEST'),
('YARN records','Switch to recorded Spark jobs. The driver selected a smaller executor for the narrow middle action.','TWO LOGICAL NODES'),
('One Spark job','Job 57 starts with 16 tasks on a large executor. The first shuffle groups edges by source vertex.','STAGE 65   /   LARGE'),
('A smaller pool','Stage 66 uses one vcore and 1,024 MiB in a different container. It groups vertices by out-degree.','STAGE 66   /   SMALL'),
('Back to large','Eight tasks collect the histogram on the original large executor. All 102,101 edges are accounted for.','STAGE 67   /   LARGE'),
('What changed?','Job 56 stayed large. Both paths retained the same application allocation after each job. We measured no physical energy.','WARM EXECUTOR POOLS'),
('A costly switch','In a separate simulation, charging 200 ms per resize while keeping the old plan made all 80 jobs late.','SIMULATED ENERGY'),
('Plan again','At the same 200 ms cost, replanning cut misses to five. The 17.93% saving is a model estimate.','SIMULATED ENERGY')]
def face(n,bold=False):
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf',n)
title,label,body,small=face(31,1),face(17,1),face(22),face(16)
cards=[]
for idx,(name,txt,tag) in enumerate(chapters):
    card=Image.new('RGB',(1600,900),'#0b0b14')
    draw=ImageDraw.Draw(card)
    x=1250
    draw.line((1228,48,1228,849),'#363349',2)
    draw.text((x,55),'FLUX    /    BD-16',font=label,fill='#c5b6ff')
    draw.text((x,184),'%02d   /   08'%(idx+1),font=label,fill='#72e6ce')
    draw.text((x,230),name,font=title,fill='white')
    y=306
    line=''
    for word in txt.split()+['']:
        if not word or draw.textlength((line+' '+word).strip(),font=body)>318:
            draw.text((x,y),line,font=body,fill='#e1dfed')
            y+=33
            line=''
        line=(line+' '+word).strip()
    draw.text((x,739),tag,font=label,fill='#72e6ce')
    draw.text((x,804),'Spark on YARN   /   One VM',font=small,fill='#b7b3ce')
    cards.append(card)
exe=get_ffmpeg_exe()
target=str(out/'BD16_YARN_Demo.mp4')
proc=subprocess.Popen([exe,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1600x900','-r','10','-i','-','-an','-c:v','libx264','-preset','medium','-crf','21','-pix_fmt','yuv420p','-movflags','+faststart',target],stdin=subprocess.PIPE)
for k,(idx,b) in enumerate(frames):
    frame=cards[idx].copy()
    pic=Image.open(io.BytesIO(b)).resize((1200,840),Image.Resampling.LANCZOS)
    frame.paste(pic,(8,24))
    draw=ImageDraw.Draw(frame)
    draw.line((10,878,10+int(1578*(k+1)/len(frames)),878),'#ab92ff',4)
    proc.stdin.write(frame.tobytes())
proc.stdin.close()
assert proc.wait()==0
subprocess.run([exe,'-v','error','-xerror','-i',target,'-f','null','-'],check=True)
print('PASS 430 frames verified, 43 seconds',Path(target).stat().st_size)
