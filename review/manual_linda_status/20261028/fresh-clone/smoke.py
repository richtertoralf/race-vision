import json,time,urllib.request,pathlib,datetime
root=pathlib.Path.cwd();base='http://127.0.0.1:18782';out=root/'debug/handoff/runtime-smoke.json'
def req(path,data=None):
    r=urllib.request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(r,timeout=15) as response:return json.load(response)
def view():
    v=req('/api/v1/capture/view');v['image_present']=bool(v.pop('image',None));return v
r={'started_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source':'debug/dev/videos/test.mp4','prior_attempts':'Two smoke-client attempts used GET for acquisition/pause; server correctly returned HTTP400. Corrected to POST with {}. Application unchanged.'}
try:
    r['open']=req('/api/v1/capture/source',{'kind':'file','path':str(root/'debug/dev/videos/test.mp4')})
    r['resume']=req('/api/v1/capture/acquisition/resume',{'mode':'test','config':{'version':1,'areas':[]}})
    for i in range(40):
        v=view()
        if v.get('image_kind')=='analysis':r['analysis_view']=v;break
        time.sleep(.25)
    r['status']=req('/api/v1/status');r['pause']=req('/api/v1/capture/acquisition/pause',{})
    time.sleep(.4);r['paused_view']=view();time.sleep(.6);r['paused_view_later']=view()
    r['resume2']=req('/api/v1/capture/acquisition/resume',{'mode':'test','config':{'version':1,'areas':[]}})
    for _ in range(30):
        v=view()
        if v.get('image_kind')=='analysis' and v.get('run_id')!=r.get('analysis_view',{}).get('run_id'):r['new_section_view']=v;break
        time.sleep(.25)
    assert r['analysis_view']['image_present']
    assert r['paused_view_later']['image_present'] and r['paused_view_later']['image_time']>r['paused_view']['image_time']
    assert not r['paused_view']['capture_enabled']
    assert r['new_section_view']['image_present'] and r['new_section_view']['mode']=='test'
    r['assertions']='passed'
finally:out.write_text(json.dumps(r,indent=2))
print(json.dumps({'assertions':r.get('assertions'),'analysis_frames':r['status']['pipeline']['analysis_frames'],'run':r['analysis_view']['run_id'],'paused_times':[r[k]['image_time'] for k in ('paused_view','paused_view_later')],'new_run':r['new_section_view']['run_id']},indent=2))
