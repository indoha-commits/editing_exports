import argparse, csv, json, os, shutil, subprocess, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'output'
def load(name): return json.loads((ROOT/name).read_text())
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(data,indent=2,ensure_ascii=False))
def run(args): subprocess.run(args,check=True)
def stock(count):
    import requests
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env'); key=os.getenv('PEXELS_API_KEY')
    if not key: raise SystemExit('Set PEXELS_API_KEY in .env or use the manual search links in storyboard.json.')
    rows=[]; errors=[]; used=set()
    for s in load('storyboard.json'):
        if s['type'] not in ('photo','video'): continue
        kind=s['type']; url='https://api.pexels.com/v1/'+('search' if kind=='photo' else 'videos/search')
        try:
            r=requests.get(url,headers={'Authorization':key},params={'query':s['query'],'orientation':'landscape','per_page':12},timeout=30); r.raise_for_status()
            items=r.json().get('photos' if kind=='photo' else 'videos',[]); n=0
            for a in items:
                if (kind,a['id']) in used: continue
                if kind=='photo': link=a['src']['large2x']; creator=a['photographer']; ext='jpg'
                else:
                    files=[f for f in a['video_files'] if f.get('file_type')=='video/mp4' and (f.get('width') or 0)>=960 and (f.get('width') or 0)>(f.get('height') or 0)]
                    if not files or a['duration']<s['end']-s['start']: continue
                    link=min(files,key=lambda f:abs(f['width']-1920))['link']; creator=a['user']['name']; ext='mp4'
                p=OUT/'stock'/f"{s['id']}_{a['id']}.{ext}"; p.parent.mkdir(parents=True,exist_ok=True)
                if not p.exists():
                    with requests.get(link,stream=True,timeout=90) as dl:
                        dl.raise_for_status()
                        with p.with_suffix('.part').open('wb') as f:
                            for chunk in dl.iter_content(1024*256): f.write(chunk)
                    p.with_suffix('.part').replace(p)
                rows.append(dict(scene=s['id'],path=str(p.relative_to(ROOT)),creator=creator,source=a['url'],provider='Pexels',query=s['query'],license='https://www.pexels.com/license/'))
                used.add((kind,a['id'])); n+=1
                if n>=count: break
            if not n: errors.append({'scene':s['id'],'error':'No eligible assets'})
        except requests.RequestException as e:
            errors.append({'scene':s['id'],'error':type(e).__name__,'status':getattr(getattr(e,'response',None),'status_code',None)})
            if getattr(getattr(e,'response',None),'status_code',None) in (401,403,429): break
    save(OUT/'stock_manifest.json',rows); save(OUT/'stock_errors.json',errors)
    (OUT/'credits.txt').write_text('Media provided by Pexels: https://www.pexels.com/\n'+'\n'.join(f"{r['creator']} — {r['source']}" for r in rows))
    print(f'{len(rows)} candidates; {len(errors)} errors. Review before editing.')
def record():
    from playwright.sync_api import sync_playwright
    dest=OUT/'products'; dest.mkdir(parents=True,exist_ok=True); results=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for name, spec in load('sites.json').items():
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    ctx=browser.new_context(viewport={'width':1440,'height':900},record_video_dir=tmp,record_video_size={'width':1440,'height':900},device_scale_factor=1)
                    page=ctx.new_page(); video=page.video
                    try:
                        response=page.goto(spec['url'],wait_until='domcontentloaded',timeout=45000)
                        if response and response.status>=400: raise RuntimeError(f'HTTP {response.status}')
                        page.wait_for_timeout(1800)
                        page.screenshot(path=str(dest/f'{name}.png'))
                        for y in spec['scroll']:
                            page.evaluate('(y)=>window.scrollTo({top:y,behavior:"smooth"})',y); page.wait_for_timeout(2300)
                    finally: ctx.close()
                    raw=video.path(); target=dest/f'{name}.mp4'
                    run(['ffmpeg','-y','-loglevel','error','-i',str(raw),'-an','-vf','fps=30','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(target)])
                    results.append({'site':name,'url':spec['url'],'path':str(target.relative_to(ROOT)),'status':'recorded; review and trim loading frames'})
            except Exception as e: results.append({'site':name,'status':'failed','error':str(e)})
        browser.close()
    save(OUT/'product_manifest.json',results)
def transcribe(files,model):
    from faster_whisper import WhisperModel
    OUT.mkdir(exist_ok=True); merged=OUT/'narration.mp4'
    # Normalize each clip to a common format before concatenating.
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp); paths=[]
        for i,f in enumerate(files):
            p=tmp/f'{i}.mp4'; run(['ffmpeg','-y','-loglevel','error','-i',f,'-vf','scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30,setsar=1','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','2',str(p)]); paths.append(p)
        lst=tmp/'list.txt'; lst.write_text('\n'.join(f"file '{p}'" for p in paths)); run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(lst),'-c','copy',str(merged)])
    m=WhisperModel(model,device='cpu',compute_type='int8'); segments,_=m.transcribe(str(merged),language='en',word_timestamps=True)
    data=[{'start':s.start,'end':s.end,'text':s.text.strip(),'words':[{'start':w.start,'end':w.end,'word':w.word} for w in (s.words or [])]} for s in segments]; save(OUT/'transcript.json',data)
    def ts(t):
        ms=round(t*1000); return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
    (OUT/'transcript.srt').write_text('\n\n'.join(f"{i}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text']}" for i,s in enumerate(data,1))+'\n')
def plan():
    scenes=load('storyboard.json'); OUT.mkdir(exist_ok=True)
    with (OUT/'edit_timeline.csv').open('w',newline='') as f:
        fields=['id','start','end','cue','type','query','asset','timing_status','search_url']; w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows({k:s.get(k,'') for k in fields} for s in scenes)
    print('Draft timeline exported. Align against transcript.srt manually; timestamps are estimates.')
if __name__=='__main__':
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('stock'); a.add_argument('--count',type=int,choices=range(1,6),default=3)
    sub.add_parser('record'); sub.add_parser('plan'); a=sub.add_parser('transcribe'); a.add_argument('files',nargs='+'); a.add_argument('--model',default='small')
    a=p.parse_args(); {'stock':lambda:stock(a.count),'record':record,'plan':plan,'transcribe':lambda:transcribe(a.files,a.model)}[a.cmd]()
