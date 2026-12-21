"""Record the public offline benchmark and assert the live and replay outcomes."""
import base64,io,shutil,subprocess,time
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from playwright.sync_api import sync_playwright
from imageio_ffmpeg import get_ffmpeg_exe

out=Path('run')
frames=[]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path=shutil.which('google-chrome'))
    page=browser.new_page(viewport={'width':1480,'height':1036})
    page.set_default_timeout(15000)
    page.context.set_offline(True)
    page.goto((out/'BD16_Offline.html').resolve().as_uri())
    page.wait_for_function('run && run.count>=2')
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
    record(0,6)
    page.screenshot(path=str(out/'console.jpg'),quality=94)
    assert page.evaluate('run.rows.every(x=>x.answer===run.rows[0].answer)')
    pin=focus('[data-plan="4"]')
    record(1,4)
    assert page.evaluate('run.rows.at(-1).slots===4')
    clear(pin)
    ml=focus('[data-plan="ml"]')
    record(2,5)
    assert page.evaluate('run.policy==="ml"')
    clear(ml)
    page.locator('#cadence').select_option('250')
    c=focus('#compare')
    record(3,6)
    clear(c)
    page.wait_for_function('run.race && run.count===12 && run.state==="Stopped"')
    assert page.locator('#race').inner_text().startswith('Comparison complete')
    print('BENCH',page.locator('#race').inner_text())
    record(4,5)
    page.locator('[data-page="replay"]').click()
    page.wait_for_selector('#timeline button')
    page.locator('#play').click()
    record(5,5)
    page.locator('#split').select_option('Full')
    page.locator('#workload').select_option('CrossBlock')
    page.locator('#repeat').select_option('10')
    page.wait_for_function("document.querySelector('#savedStats').textContent.includes('-6.0')")
    page.screenshot(path=str(out/'replay.jpg'),quality=94)
    record(6,7)
    page.locator('[data-page="models"]').click()
    assert page.locator('#heat tbody tr').count()==8
    record(7,6)
    browser.close()
assert len(frames)==440
chapters=[
('Live graph','PageRank runs on 510,504 generated edges. Watch the latency and deadline counters update with each batch.','BROWSER WORKERS'),
('Four lanes','Pin the next batches to four workers. The board shows measured work time for each lane.','FIXED SCHEDULING'),
('ML assist','A trained Spark model provides an initial estimate. Live timings carry more weight as batches finish.','ADAPTIVE CONTROL'),
('Paired test','Compare two and four workers on the same input. After two warm-ups the order alternates for five pairs.','BROWSER BENCHMARK'),
('Read the result','Compare median latency and deadline hits. The faster setting can change on another device.','LOCAL MEASUREMENTS'),
('Spark replay','Switch to archived Spark measurements. The timeline shows the resource settings chosen at each stage.','STAGE PROFILES'),
('A late finish','CrossBlock, repeat 10. With a 1.5\u00d7 deadline, the selected policy finishes 5.98 ms late. The energy figure is an estimate.','FULL WEB GRAPH'),
('Model evidence','Eight predictors compete on held-out data. Lower error helps, but the scheduler also considers energy and missed deadlines.','FORECAST STUDY')]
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
    draw.text((x,804),'Big Data Analytics   /   Team 16',font=small,fill='#b7b3ce')
    cards.append(card)
exe=get_ffmpeg_exe()
target=str(out/'Flux.mp4')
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
print('PASS 440 frames verified, 44 seconds',Path(target).stat().st_size)
