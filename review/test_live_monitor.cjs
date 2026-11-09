'use strict';
// Browser regression for the single monitor: diagnostics reuse one event cursor/history.
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE),fs=require('fs'),path=require('path');
const base=process.argv[2],out=process.env.GUI_TEST_OUTPUT||path.resolve(__dirname,'../debug/gui-workflow');fs.mkdirSync(out,{recursive:true});
(async()=>{const browser=await chromium.launch();try{
 const page=await browser.newPage({viewport:{width:1920,height:1080}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 const jpeg=await(await page.request.get(base+'/api/v1/monitor/frame.jpg')).body();
 let phase='none',kind='rtsp',epoch='e1',run='r1',offline=false,events=[],batchSize=2,trackOverrides=null;
 let pauseGate=null,pauseError=false,resumeError=false,pauseCalls=0,resumeRequest=null,captureMode='test',viewTracks=null;
 const config={version:1,areas:[],motion_window:1,min_observation:.3,max_gap:1};
 const session=()=>({source:{kind,value:kind==='rtsp'?'rtsp://camera/live':'/videos/linda.mp4',id:'course',duration:100,fps:25},connected:phase!=='none',source_open:phase!=='none',capture_enabled:phase==='running',mode:captureMode,generation:1,config_version:['running','paused'].includes(phase)?'version1':null,active:config,run_id:['running','paused'].includes(phase)?run:null,media_paused:false,media_time:2,busy:false,pending_source:false,error:null,connection_id:'connection1'});
 await page.route('**/api/v1/capture/status',r=>r.fulfill({json:{active:config,configs:[],video_root:'/videos',video_roots:['/videos'],ready:true,paused:true,busy:false,current:null}}));
 await page.route('**/api/v1/capture/files?**',r=>r.fulfill({json:{path:'/videos',entries:[],parent:null}}));
 await page.route('**/api/v1/capture/runs',r=>r.fulfill({json:{runs:[]}}));
 await page.route('**/api/v1/capture/session',r=>offline?r.abort():r.fulfill({json:session()}));
 await page.route('**/api/v1/capture/view',r=>offline?r.abort():r.fulfill({json:{...session(),image:phase==='none'?null:jpeg.toString('base64'),width:320,height:180,image_time:1.5,image_position:1.5,image_run_id:phase==='running'?run:null,image_kind:phase==='running'?'analysis':'preview',tracks:phase==='running'?(viewTracks||[{track_id:1,bbox:[30,30,180,170],bib:{leader:'507',status:'plausible'}}]):[]}}));
 await page.route('**/api/v1/capture/source',r=>{phase='ready';return r.fulfill({json:{...session(),suggested_config:config}});});
 await page.route('**/api/v1/capture/acquisition/resume',r=>{resumeRequest=r.request().postDataJSON();if(resumeError)return r.fulfill({status:400,json:{error:'Resume rejected for test'}});Object.assign(config,resumeRequest.config);captureMode=resumeRequest.mode;phase='running';return r.fulfill({json:session()});});
 await page.route('**/api/v1/capture/acquisition/pause',async r=>{pauseCalls++;if(pauseGate)await pauseGate;if(pauseError)return r.fulfill({status:503,json:{error:'Pause rejected for test'}});phase='paused';return r.fulfill({json:session()});});
 await page.route('**/api/v1/capture/disconnect',r=>{phase='none';return r.fulfill({json:session()});});
 await page.route('**/api/v1/capture/acquisition/reset',r=>{phase='ready';captureMode='test';config.areas=[];return r.fulfill({json:session()});});
 const event=(sequence,type,fields={})=>({sequence,type,source_id:'course',run_id:run,mode:'test',track_id:1,media_time:1.5,known_at:3.5,recorded_at:'2026-10-28T10:00:03.500Z',...fields});
 const reading=(n,number,score=.96)=>event(n,'bib_reading',{number,score,producer:'test-reader',reason:'query_person',query_track_id:1});
 const changed=(n,leader,status)=>event(n,'bib_candidates_changed',{leader,status,candidates:[[leader,2,1.8]]});
 await page.route('**/api/v1/capture/observe/status',r=>offline?r.abort():r.fulfill({json:{version:'test',profile:'course01',now:new Date().toISOString(),source:{id:'course',kind,url:kind==='rtsp'?'rtsp://private-user:***@video.local:8554/course-live':'/videos/linda.mp4',stream:'course-live',server:'video.local',port:8554,rtsp_transport:'tcp',state:phase==='none'?'unreachable':'connected',connected:phase!=='none',run_id:run,reconnects:0,last_connected_at:phase==='none'?null:'2026-10-28T10:00:00Z',last_frame_at:null,error:null},resources:{sampled_at:Date.now()/1000,host:{cpu_percent:27.5,memory_used_bytes:4*1024**3,memory_total_bytes:16*1024**3,memory_percent:25,cpu_temperature_c:53.5},process:{cpu_percent:174.5,memory_rss_bytes:1.5*1024**3,memory_percent:9.4}},monitoring:{enabled:false},telemetry:{run_id:run,analysis:{fps:2.5,lag_s:.4},source:{fps_received:25},jobs:{oldest_pending_s:3.2,pending:{base:2,follow_up:1}}}}}));
 await page.route('**/api/v1/capture/observe/runs',r=>r.fulfill({json:{current_run:run,runs:[{run_id:run,source_id:'course',config_version:'version1'}]}}));
 await page.route('**/api/v1/capture/observe/tracks?*',r=>{
  const ids=[...new Set(events.filter(e=>e.run_id===run&&e.track_id!=null).map(e=>e.track_id))];
  const tracks=trackOverrides || ids.map(id=>({run_id:run,track_id:id,last_seen:1.5,readings:0,bib:null,capture:{media_time:1.5,relevance:'relevant'}}));
  return offline?r.abort():r.fulfill({json:{current_run:run,tracks}});
 });
 await page.route('**/api/v1/capture/observe/events?*',r=>{
  if(offline)return r.abort();const since=new URL(r.request().url()).searchParams.get('since'),reset=!!since&&!since.startsWith(epoch+':'),after=reset||!since?0:Number(since.split(':')[1]),oldest=events[0]?.sequence??1,rows=events.filter(e=>e.sequence>after).slice(0,batchSize),last=rows.at(-1)?.sequence??after;
  return r.fulfill({json:{epoch,events:rows,next:`${epoch}:${last}`,reset,gap:!!since&&!reset&&after+1<oldest,oldest_sequence:oldest,more:last<(events.at(-1)?.sequence??0)}});
 });
 // A persisted last-run polygon must not appear on the empty startup screen.
 const savedArea={id:'saved',name:'Saved area',enabled:true,polygon:[[.1,.1],[.9,.1],[.9,.9],[.1,.9]],direction:[[.3,.5],[.6,.5]],angle_tolerance:60,speed:null,stationary:false,stationary_max:.02,line:null};
 config.areas=[savedArea];
 await page.goto(base+'/monitor');await expect(page.locator('#workflowState')).toHaveText('QUELLE GETRENNT');
 await expect(page.locator('#overlay')).toBeHidden();expect(config.areas).toEqual([savedArea]);
 // Opening the source makes its geometry visible and editable, without deleting it.
 await page.locator('#sourceKind').selectOption('rtsp');await page.locator('#openSource').click();
 await expect(page.locator('#overlay')).toBeVisible();await expect(page.locator('#overlay polygon[data-area="saved"]')).toHaveCount(0);
 await page.locator('#sourceSummary').click();await page.locator('#disconnectSource').click();
 await expect(page.locator('#workflowState')).toHaveText('QUELLE GETRENNT');await expect(page.locator('#overlay')).toBeHidden();expect(config.areas).toEqual([savedArea]);
 config.areas=[];

 await page.locator('#sourceKind').selectOption('rtsp');await page.locator('#openSource').click();await expect(page.locator('#workflowState')).toHaveText('QUELLE BEREIT – Erfassung noch nicht gestartet');
 await page.locator('#captureResume').click();await expect(page.locator('#overlay text')).toContainText('BIB 507');
 events=[reading(1,'107',.7),changed(2,'107','unresolved'),reading(3,'507'),changed(4,'507','plausible'),event(5,'bib_plausible',{bib:'507'})];
 await expect(page.locator('#recentObservations')).toContainText('BIB 507');
 await page.locator('[data-track-id="1"] .bibInspect').click();
 await expect(page.locator('#bibReview')).toBeVisible();await expect(page.locator('#bibReviewCanvas')).toBeVisible();
 await expect(page.locator('#bibReviewState')).toContainText('plausible');
 await expect(page.locator('#bibReviewReading option')).toHaveCount(2);
 await page.locator('#bibReviewReading').selectOption('0');await expect(page.locator('#bibReviewInfo')).toContainText('Original-Lesung 107');
 await expect(page.locator('#bibReviewInfo')).toContainText('Personenbox dieses Bilds');
 await page.screenshot({path:out+'/bib-inspection.png'});
 await page.locator('#closeBibReview').click();await expect(page.locator('#workflowState')).toHaveText('TESTBETRIEB – keine API-Ausgabe');
 await page.locator('#openDiagnostics').click();
 await expect(page.locator('#session-observations')).toContainText('Korrektur 107 → 507');await expect(page.locator('#session-observations')).toContainText('OCR-Score 0.96');await expect(page.locator('#session-observations li')).toHaveCount(5);
 await expect(page.locator('#session-resources')).toContainText('174.50 %');await expect(page.locator('#session-configuration')).not.toContainText('private-user');
 await expect(page.locator('#session-configuration')).toContainText('RTSP über TCP');
 run='r2';events.push(reading(6,'88'),changed(7,'88','unresolved'));await expect(page.locator('#session-observations')).toContainText('BIB 88');await expect(page.locator('#session-observations')).not.toContainText('Korrektur 507 → 88');
 offline=true;await expect(page.locator('#session-connection')).toContainText('Dienst nicht erreichbar');await expect(page.locator('#session-observations')).toContainText('Lesung 107');offline=false;
 events=[reading(20,'123')];await expect(page.locator('#session-history-notice')).toContainText('Historienlücke');
 epoch='e2';run='r3';events=[reading(1,'99')];await expect(page.locator('#session-history-notice')).toContainText('Dienst neu gestartet');await expect(page.locator('#session-observations')).toContainText('Lesung 99');
 batchSize=1000;events.push(...Array.from({length:1000},(_,i)=>({...reading(i+2,String(2000+i)),track_id:i+2})));
 await expect(page.locator('#session-page-count')).toContainText('1009');await expect(page.locator('#session-observations li')).toHaveCount(9);
 await page.locator('#session-previous').click();await expect(page.locator('#session-observations li')).toHaveCount(50);
 const download=page.waitForEvent('download');await page.locator('#session-export').click();await(await download).saveAs(out+'/observations.json');
 const exported=JSON.parse(fs.readFileSync(out+'/observations.json'));expect(exported.observations.filter(e=>e.number==='107')).toHaveLength(1);expect(exported.observations.filter(e=>e.number==='99')).toHaveLength(1);
 await page.locator('#closeDiagnostics').click();
 const layouts=[];
 for(const viewport of [{width:1920,height:1080},{width:1366,height:768}]){
  await page.setViewportSize(viewport);
  for(const sourceKind of ['file','rtsp']){
   kind=sourceKind;await page.locator('#sourceKind').evaluate((e,v)=>{e.value=v;e.dispatchEvent(new Event('change'));},kind);
   for(const state of ['none','ready','running','paused']){
    phase=state;
    await expect(page.locator('body')).toHaveAttribute('data-capture-state',state);
    if(state!=='none'){await page.locator('#returnSession').evaluate(e=>{if(!e.hidden)e.click();});await expect(page.locator('#frame')).toHaveAttribute('src',/^data:image\/jpeg/);}
    const primary={none:'openSource',ready:'captureResume',running:'editRegions',paused:'captureResume'}[state];await expect(page.locator('#'+primary)).toBeVisible();
    if(state==='running'){await expect(page.locator('#regionEditor')).toBeHidden();await expect(page.locator('#overlay .personBox')).toHaveCount(1);expect((await page.locator('#overlay text').boundingBox()).height).toBeGreaterThan(10);}
    else await expect(page.locator('#overlay .personBox')).toHaveCount(0);
    const geometry=await page.evaluate(()=>{
     const ids=['sessionControls','videoSpace','stage','observationPanel','setupPanel','workflowState'];
     return {height:document.documentElement.scrollHeight,width:document.documentElement.scrollWidth,rects:Object.fromEntries(ids.map(id=>{const r=document.getElementById(id).getBoundingClientRect();return [id,{x:r.x,y:r.y,width:r.width,height:r.height,bottom:r.bottom,right:r.right}];})),recentRows:document.querySelectorAll('#recentObservations li').length};
    });
    expect(geometry.height).toBeLessThanOrEqual(viewport.height+1);expect(geometry.width).toBeLessThanOrEqual(viewport.width+1);
    for(const r of Object.values(geometry.rects)){expect(r.y).toBeGreaterThanOrEqual(0);expect(r.bottom).toBeLessThanOrEqual(viewport.height+1);expect(r.right).toBeLessThanOrEqual(viewport.width+1);}
    expect(geometry.rects.stage.height).toBeGreaterThan(230);expect(geometry.recentRows).toBeLessThanOrEqual(30);
    await page.locator('#recentObservations').evaluate(e=>e.scrollTop=e.scrollHeight);expect(await page.evaluate(()=>scrollY)).toBe(0);
    await page.screenshot({path:`${out}/${viewport.width}-${kind}-${state}.png`});layouts.push({viewport,kind,state,...geometry});
   }
  }
 }
 // The same direct-edit action must wait for acknowledgement for either source kind.
 for(const sourceKind of ['rtsp','file']){
  kind=sourceKind;phase='running';captureMode='production';
  config.areas=[{id:'edit',name:'Strecke',enabled:true,polygon:[[.1,.1],[.9,.1],[.9,.9],[.1,.9]],direction:[[.2,.8],[.8,.2]],angle_tolerance:60,speed:null,stationary:false,stationary_max:.02,line:null}];
  await expect(page.locator('#editRegions')).toBeVisible();
  pauseError=true;await page.locator('#editRegions').click();
  await expect(page.locator('#notice')).toContainText('Pause rejected');
  await expect(page.locator('#regionEditor')).toBeHidden();await expect(page.locator('#newArea')).toBeDisabled();
  pauseError=false;let release;pauseGate=new Promise(resolve=>release=resolve);const calls=pauseCalls;
  await page.locator('#editRegions').click();await expect.poll(()=>pauseCalls).toBe(calls+1);
  await expect(page.locator('#editRegions')).toBeDisabled();await expect(page.locator('#regionEditor')).toBeHidden();
  release();pauseGate=null;await expect(page.locator('#regionEditor')).toBeVisible();
  await expect(page.locator('#newArea')).toBeEnabled();await expect(page.locator('#captureResume')).toHaveText('Übernehmen & Erfassung fortsetzen');
  await expect(page.locator('#operationMode')).toHaveValue('production');
  await page.locator('#expertSettings').evaluate(e=>e.open=true);await page.locator('#advancedRules').evaluate(e=>e.open=true);
  await page.locator('#angle').fill('70');await page.locator('#angle').press('Tab');
  resumeError=true;await page.locator('#captureResume').click();await expect(page.locator('#notice')).toContainText('Resume rejected');
  await expect(page.locator('#angle')).toHaveValue('70');await expect(page.locator('#regionEditor')).toBeVisible();expect(config.areas[0].angle_tolerance).toBe(60);
  resumeError=false;await page.locator('#captureResume').click();await expect(page.locator('#regionEditor')).toBeHidden();
  expect(resumeRequest.mode).toBe('production');expect(resumeRequest.config.areas[0].angle_tolerance).toBe(70);
  await page.locator('#advancedRules').evaluate(e=>e.open=false);
 }
 captureMode='test';config.areas=[];
 // BIBs stay legible and bounded at all image edges; short and unconfirmed numbers remain visible.
 viewTracks=[{track_id:1,bbox:[-5,-5,80,100],decision:{relevance:'relevant'},bib:{leader:'7',status:'unresolved'}},
  {track_id:2,bbox:[310,0,330,180],decision:{relevance:'irrelevant'},bib:{leader:'53',status:'plausible'}},
  {track_id:3,bbox:[300,175,340,200],decision:{relevance:'unclear'},bib:{leader:'3221',status:'plausible'}},
  {track_id:4,bbox:[-5,170,80,200],bib:null}];
 for(const viewport of [{width:1920,height:1080},{width:1366,height:768}]){
  await page.setViewportSize(viewport);await expect(page.locator('.trackAnnotation')).toHaveCount(4);
  const measurements=await page.evaluate(()=>{
   const frame=document.querySelector('#stage').getBoundingClientRect();
   return [...document.querySelectorAll('.trackAnnotation')].map(g=>{const r=g.getBoundingClientRect(),bib=g.querySelector('.trackBib'),meta=g.querySelector('.trackMeta');return {inside:r.left>=frame.left-.5&&r.top>=frame.top-.5&&r.right<=frame.right+.5&&r.bottom<=frame.bottom+.5,bibHeight:bib?.getBoundingClientRect().height,metaHeight:meta.getBoundingClientRect().height,fill:g.querySelector('rect').getAttribute('fill')};});
  });
  for(const m of measurements){expect(m.inside).toBe(true);expect(m.fill).toBe('#101722');if(m.bibHeight){expect(m.bibHeight).toBeGreaterThan(20);expect(m.bibHeight).toBeGreaterThan(m.metaHeight);}}
  await expect(page.locator('.trackLabel').nth(0)).toContainText('BIB 7');await expect(page.locator('.trackLabel').nth(0)).toContainText('?');
  await expect(page.locator('.trackLabel').nth(1)).toContainText('✓');
  await page.screenshot({path:`${out}/${viewport.width}-bib-labels.png`});
 }
 viewTracks=null;
 await page.locator('#recentMore').click();await expect(page.locator('#recentObservations li')).toHaveCount(60);
 // Each combination uses documented capture decisions at the evidence time.
 phase='running';run='filters';config.areas=[{id:'test-area',name:'Testbereich',enabled:true,polygon:[[0,0],[1,0],[1,1],[0,1]]}];
 let sequence=1002;
 const add=(id,type,fields={})=>events.push(event(sequence++,type,{track_id:id,...fields}));
 trackOverrides=[1,2,3,4,5,6,7].map(id=>({run_id:run,track_id:id,last_seen:1.5,readings:0,bib:null,
  capture:id===6?null:{media_time:1.5,relevance:id===4?'irrelevant':id===5?'unclear':'relevant'}}));
 events=[];
 add(1,'track_started');add(1,'bib_candidates_changed',{leader:null,status:'no_reading',candidates:[]});
 for(const [id,number,status] of [[2,'7','unresolved'],[3,'88','plausible'],[4,'03','unresolved'],[5,'91','plausible'],[6,'9','unresolved'],[7,'12','unresolved']]){
  add(id,'bib_reading',{number,score:.9});
  add(id,'bib_candidates_changed',{leader:id===7?null:number,status,candidates:[[number,1,.9]]});
 }
 await expect(page.locator('#recentScope')).toContainText('filters');
 const ids=async()=>page.locator('#recentObservations li').evaluateAll(rows=>rows.map(r=>Number(r.dataset.trackId)).sort((a,b)=>a-b));
 await expect(page.locator('#bibFilter')).toHaveValue('read');await expect(page.locator('#relevantOnly')).toBeChecked();
 const combinations=[];
 for(const relevant of [true,false]){
  await page.locator('#relevantOnly').setChecked(relevant);
  for(const [filter,expected] of Object.entries(relevant?{read:[2,3,7],plausible:[3],all:[1,2,3,7]}:{read:[2,3,4,5,6,7],plausible:[3,5],all:[1,2,3,4,5,6,7]})){
   await page.locator('#bibFilter').selectOption(filter);await expect.poll(ids).toEqual(expected);combinations.push({relevant,filter,ids:await ids()});
  }
 }
 await expect(page.locator('[data-track-id="4"]')).toContainText('BIB 03');
 await expect(page.locator('[data-track-id="6"]')).toContainText('Relevanz nicht dokumentiert');
 await expect(page.locator('[data-track-id="7"]')).toContainText('BIB 12');
 // A newer irrelevant position must not rewrite relevance of the earlier reading.
 trackOverrides[1].capture={media_time:2,relevance:'irrelevant'};
 await page.locator('#relevantOnly').check();await page.locator('#bibFilter').selectOption('plausible');
 add(2,'bib_plausible',{bib:'7',known_at:9});
 await expect.poll(ids).toEqual([2,3]);await expect(page.locator('#recentObservations li').first()).toHaveAttribute('data-track-id','2');
 await expect(page.locator('[data-track-id="2"]')).toContainText('plausibel');
 // Revoked status and competing OCR must remain distinct from confirmation.
 add(3,'bib_candidates_changed',{leader:null,status:'unresolved',candidates:[['88',2,1.8]],known_at:10});
 await expect.poll(ids).toEqual([2]);await page.locator('#bibFilter').selectOption('read');await expect.poll(ids).toEqual([2,3,7]);
 add(2,'bib_reading',{number:'71',score:.8,known_at:11,media_time:2});
 await expect(page.locator('[data-track-id="2"]')).toContainText('Letzte OCR-Lesung: 71');
 await expect(page.locator('[data-track-id="2"] strong')).toContainText('BIB 7');
 // A reset creates a new evidence phase; old observations are still in diagnostics.
 add(2,'track_identity_reset',{media_time:3,known_at:12});
 await expect.poll(ids).toEqual([3,7]);
 add(2,'bib_reading',{number:'7',media_time:1.5,known_at:13});
 await page.locator('#openDiagnostics').click();
 await page.locator('#session-follow').check();
 await expect(page.locator('#session-page-count')).toContainText(String(1009+events.length));
 await expect(page.locator('#session-observations')).toContainText('Trackidentität zurückgesetzt');
 await expect(page.locator('#session-observations')).toContainText('Lesung 71');
 const filterDownload=page.waitForEvent('download');await page.locator('#session-export').click();await(await filterDownload).saveAs(out+'/filter-observations.json');
 const history=JSON.parse(fs.readFileSync(out+'/filter-observations.json')).observations;
 expect(history.filter(e=>e.run_id==='filters')).toHaveLength(events.length);
 await page.locator('#closeDiagnostics').click();await expect.poll(ids).toEqual([3,7]);
 // Tracks without retained BIB events can be hydrated from existing track summaries.
 trackOverrides.push({run_id:run,track_id:8,last_seen:4,readings:2,capture:{media_time:4,relevance:'relevant'},
  bib:{leader:'8',status:'plausible',known_at:14,candidates:[{number:'8',last_media_time:4}]}});
 await page.locator('#bibFilter').selectOption('plausible');await expect.poll(ids).toEqual([8]);
 await page.screenshot({path:out+'/bib-filters.png'});
 fs.writeFileSync(out+'/filter-results.json',JSON.stringify({combinations,historyEvents:events.length,checks:['late confirmation','revoked confirmation','competing OCR','identity reset','late old reading','exact-time relevance','retained-track hydration']},null,2));
 for(const sourceKind of ['file','rtsp']){
  kind=sourceKind;phase='running';captureMode='production';
  await expect(page.locator('#workflowState')).toContainText('LIVE / PRODUKTIV');
  page.once('dialog',d=>d.dismiss());await page.locator('#resetSetup').click();expect(phase).toBe('running');
  page.once('dialog',d=>d.accept());await page.locator('#resetSetup').click();
  await expect(page.locator('#workflowState')).toContainText('QUELLE BEREIT');await expect(page.locator('#operationMode')).toHaveValue('test');
  await page.locator('#resetSetup').click();expect(phase).toBe('ready');
  phase='paused';await expect(page.locator('#workflowState')).toContainText('ERFASSUNG PAUSIERT');
  await page.locator('#resetSetup').click();await expect(page.locator('#workflowState')).toContainText('QUELLE BEREIT');
 }
 await expect(page.locator('#observationPanel')).toBeVisible();await expect(page.locator('#offlinePanel')).toBeHidden();
 await page.setViewportSize({width:620,height:900});expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(621);
 await page.goto(base+'/testlauf');await expect(page.locator('#offlinePanel')).toBeVisible();await expect(page.locator('#stage')).toBeVisible();
 await expect(page.locator('#observationPanel')).toBeHidden();await expect(page.locator('#sessionControls')).toBeHidden();await expect(page.locator('#openDiagnostics')).toBeHidden();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(621);
 fs.writeFileSync(out+'/layout-results.json',JSON.stringify(layouts,null,2));expect(errors).toEqual([]);
 console.log('Monitor: four states × file/RTSP × 1920x1080/1366x768, long history, cursor/gaps/restart, source-scoped compact observations, diagnostics and export OK');
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});
