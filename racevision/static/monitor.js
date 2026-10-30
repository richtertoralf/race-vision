"use strict";
const $=id=>document.getElementById(id), NS="http://www.w3.org/2000/svg";
const neutralConfig=()=>({version:1,areas:[],motion_window:1,min_observation:.3,max_gap:1});
let config=neutralConfig();
const wholeFrameId='whole-frame-direction';
let selected=null,vertex=null,mode=null,draft=[],drag=null,video=null,result=null,overlayTracks=[],currentCompare=null;
let lastRunState="",loadedRuns=[],imageSerial=0,selectionSerial=0,browseSerial=0,pendingSeek=null;
let overlayRun=null,overlayEpoch=0,overlayBusy=false,overlayLastRequest=0,overlaySample=null,overlayMode="file",overlayExplicitOff=false,overlayLastTarget=null;
let sessionView=false,sessionState=null,sessionEpoch=0,sessionImageKey="",sessionAvailable=false,sessionCommandPending=false,templateDeletePending=false;
const area=()=>config.areas.find(a=>a.id===selected);
const note=(text,error=false)=>{$("notice").textContent=text;$("notice").title=text;$("notice").classList.toggle("error",error);};
async function api(route,data){const r=await fetch(`/api/v1/capture/${route}`,data===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});const j=await r.json();if(!r.ok)throw Error(j.error||r.status);return j;}
const safely=fn=>async(...args)=>{try{await fn(...args);}catch(e){note(e.message,true);}};
function el(tag,text,parent){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(parent)parent.append(e);return e;}
function svg(tag,attrs){const e=document.createElementNS(NS,tag);for(const[k,v]of Object.entries(attrs))e.setAttribute(k,v);$("overlay").append(e);return e;}
function xy(e){const r=$("overlay").getBoundingClientRect();return [Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))];}
function draw(){
 fitStage();
 $("overlay").replaceChildren();
 const defs=svg("defs",{});const marker=document.createElementNS(NS,"marker");for(const[k,v]of Object.entries({id:"arrow",viewBox:"0 0 10 10",refX:8,refY:5,markerWidth:6,markerHeight:6,orient:"auto-start-reverse"}))marker.setAttribute(k,v);const tip=document.createElementNS(NS,"path");tip.setAttribute("d","M 0 0 L 10 5 L 0 10 z");tip.setAttribute("fill","#7bdeff");marker.append(tip);defs.append(marker);
 for(const a of config.areas){if(a.id!==wholeFrameId)svg("polygon",{points:a.polygon.map(p=>p.map(v=>v*1000).join(",")).join(" "),fill:a.enabled?"#2aa9a522":"#88888811",stroke:a.id===selected?"#7bdeff":"#96a8bb","stroke-width":3,"stroke-dasharray":a.enabled?"":"8 6","data-area":a.id});
  for(const kind of ["direction","line"]){if(!a[kind])continue;const[p,q]=a[kind];svg("line",{x1:p[0]*1000,y1:p[1]*1000,x2:q[0]*1000,y2:q[1]*1000,stroke:kind==="line"?"#f9c86a":"#7bdeff","stroke-width":4,"marker-end":kind==="direction"?"url(#arrow)":"","data-area":a.id});}
  if(a.direction){const[p,q]=a.direction,aspect=(video?.width||$("frame").naturalWidth)/(video?.height||$("frame").naturalHeight),dx=(q[0]-p[0])*aspect,dy=q[1]-p[1],len=Math.hypot(dx,dy);if(len){const tip=[p[0]+.82*(q[0]-p[0]),p[1]+.82*(q[1]-p[1])],back=[tip[0]-dx/len*.035/aspect,tip[1]-dy/len*.035],nx=-dy/len*.015/aspect,ny=dx/len*.015;svg("polygon",{points:[tip,[back[0]+nx,back[1]+ny],[back[0]-nx,back[1]-ny]].map(v=>v.map(n=>n*1000).join(",")).join(" "),fill:"#7bdeff","pointer-events":"none"});}}
  if(a.id===selected){for(const[k,points]of [["polygon",a.id===wholeFrameId?null:a.polygon],["direction",a.direction],["line",a.line]])if(points)points.forEach((p,i)=>svg("circle",{cx:p[0]*1000,cy:p[1]*1000,r:8,fill:k==="polygon"&&vertex===i?"#fff":"#172432",stroke:k==="line"?"#f9c86a":"#7bdeff","stroke-width":3,"data-area":a.id,"data-kind":k,"data-index":i}));}
 }
 if(draft.length)svg("polyline",{points:draft.map(p=>p.map(v=>v*1000).join(",")).join(" "),fill:"none",stroke:"#fff","stroke-width":3});
 const w=video?.width||$("frame").naturalWidth,h=video?.height||$("frame").naturalHeight;
 for(const t of overlayTracks){const[x1,y1,x2,y2]=t.bbox,d=t.decision||{},c={relevant:"#5beba8",unclear:"#ffd65d",irrelevant:"#ff8888"}[d.relevance]||"#ccc";
  svg("rect",{class:"personBox",x:x1/w*1000,y:y1/h*1000,width:(x2-x1)/w*1000,height:(y2-y1)/h*1000,fill:"none",stroke:c,"stroke-width":2,"pointer-events":"none"});
  drawTrackLabel(t,c,w,h);
  if(d.velocity&&d.point){const[p,q]=d.point,[vx,vy]=d.velocity;svg("line",{x1:p*1000,y1:q*1000,x2:(p+vx*h/w*.5)*1000,y2:(q+vy*.5)*1000,stroke:c,"stroke-width":3,"pointer-events":"none"});}
 }
}
// Label sizes are screen pixels, independent of source resolution or SVG stretching.
function drawTrackLabel(track,color,width,height){
 const stage=$('stage').getBoundingClientRect();if(!stage.width||!stage.height)return;
 const group=svg('g',{'pointer-events':'none',class:'trackAnnotation'});
 const title=document.createElementNS(NS,'title');
 const hasBib=track.bib?.leader!=null,confirmed=track.bib?.status==='plausible';
 title.textContent=`T${track.track_id} · ${hasBib?`BIB ${track.bib.leader} · ${confirmed?'plausibel (Modellregel)':'vorläufig'}`:'keine BIB'} · ${track.decision?.relevance||'Relevanz unbekannt'}`;
 const background=document.createElementNS(NS,'rect');
 for(const[k,v]of Object.entries({class:'trackLabelBackground',fill:'#101722', 'fill-opacity':.94,stroke:color,rx:4}))background.setAttribute(k,v);
 const label=document.createElementNS(NS,'text');label.setAttribute('class','trackLabel');label.setAttribute('x',5);label.setAttribute('y',hasBib?24:18);
 const bib=document.createElementNS(NS,'tspan');bib.setAttribute('class',hasBib?'trackBib':'trackMeta');bib.setAttribute('fill',color);bib.textContent=hasBib?`BIB ${track.bib.leader}`:`T${track.track_id}`;label.append(bib);
 if(hasBib){const meta=document.createElementNS(NS,'tspan');meta.setAttribute('class','trackMeta');meta.setAttribute('fill','#fff');meta.textContent=`  T${track.track_id} ${confirmed?'✓':'?'}`;label.append(meta);}
 group.append(title,background,label);
 const box=label.getBBox(),labelWidth=box.width+10,labelHeight=hasBib?32:25;
 background.setAttribute('width',labelWidth);background.setAttribute('height',labelHeight);
 const scale=Math.min(1,stage.width/labelWidth,stage.height/labelHeight);
 const x=Math.max(0,Math.min(stage.width-labelWidth*scale,track.bbox[0]/width*stage.width));
 const top=track.bbox[1]/height*stage.height;
 const y=Math.max(0,Math.min(stage.height-labelHeight*scale,top>=labelHeight*scale+3?top-labelHeight*scale-3:top));
 group.setAttribute('transform',`translate(${x/stage.width*1000} ${y/stage.height*1000}) scale(${scale*1000/stage.width} ${scale*1000/stage.height})`);
}
function sync(){const a=area();$("areas").replaceChildren();config.areas.filter(a=>a.id!==wholeFrameId).forEach(a=>{const b=el("button",`${a.enabled?"●":"○"} ${a.name}`, $("areas"));b.classList.toggle("selected",a.id===selected);b.onclick=()=>{selected=a.id;vertex=null;sync();};});$("areaForm").hidden=!a||a.id===wholeFrameId;$("directionEnabled").checked=!!a?.direction;$("finishArea").disabled=draft.length<3;$("removePoint").disabled=!a||vertex===null||a.polygon.length<=3;
 if(a){$("areaName").value=a.name;$("areaEnabled").checked=a.enabled;$("directionEnabled").checked=!!a.direction;$("angle").value=a.angle_tolerance;$("speedEnabled").checked=!!a.speed;$("speedMin").value=a.speed?.min??0;$("speedMax").value=a.speed?.max??.3;$("stationary").checked=a.stationary;$("stationaryMax").value=a.stationary_max;$("lineEnabled").checked=!!a.line;}else{for(const id of ['speedEnabled','stationary','lineEnabled'])$(id).checked=false;$('angle').value=60;$('stationaryMax').value=.02;$('speedMin').value=0;$('speedMax').value=.3;}
 $("motionWindow").value=config.motion_window;$("minObservation").value=config.min_observation;$("maxGap").value=config.max_gap;$("editHint").textContent=`${config.areas.some(a=>a.id!==wholeFrameId)?"Bereich eingerichtet":"Gesamtes Bild"} · ${config.areas.some(a=>a.direction)?"Richtungsprüfung eingerichtet":"alle Richtungen"}. Wird beim Start automatisch übernommen.`;draw();if(sessionState)showSessionStatus(sessionState);}
function arrowSpeed(a){if(a.speed&&a.direction){const[p,q]=a.direction,r=(video?.width||$("frame").naturalWidth)/(video?.height||$("frame").naturalHeight);const length=Math.hypot((q[0]-p[0])*r,q[1]-p[1]);a.speed={min:+(length*.5).toFixed(3),max:+(length*1.5).toFixed(3)};}}
$("overlay").addEventListener("pointerdown",e=>{if(!canEdit()){note("Zum Bearbeiten eine Quelle öffnen und die Erfassung pausieren.",true);return;}$("player").pause();const p=xy(e);if(mode==="polygon"){draft.push(p);sync();return;}const a=area();if(mode==="insert"&&a){let best=Infinity,index=0;a.polygon.forEach((q,i)=>{const r=a.polygon[(i+1)%a.polygon.length],dx=r[0]-q[0],dy=r[1]-q[1],f=Math.max(0,Math.min(1,((p[0]-q[0])*dx+(p[1]-q[1])*dy)/(dx*dx+dy*dy))),d=Math.hypot(p[0]-q[0]-f*dx,p[1]-q[1]-f*dy);if(d<best){best=d;index=i;}});a.polygon.splice(index+1,0,p);vertex=index+1;mode=null;sync();return;}
 const id=e.target.dataset.area;if(!id)return;selected=id;const target=area(),kind=e.target.dataset.kind,index=Number(e.target.dataset.index);vertex=kind==="polygon"?index:null;drag={kind:kind||"move",index,p,original:structuredClone(target)};$("overlay").setPointerCapture(e.pointerId);sync();});
$("overlay").addEventListener("pointermove",e=>{if(!drag)return;const p=xy(e),a=area();if(drag.kind==="move"){let dx=p[0]-drag.p[0],dy=p[1]-drag.p[1];const all=[...drag.original.polygon,...(drag.original.direction||[]),...(drag.original.line||[])];dx=Math.max(-Math.min(...all.map(p=>p[0])),Math.min(1-Math.max(...all.map(p=>p[0])),dx));dy=Math.max(-Math.min(...all.map(p=>p[1])),Math.min(1-Math.max(...all.map(p=>p[1])),dy));for(const k of ["polygon","direction","line"])if(drag.original[k])a[k]=drag.original[k].map(q=>[q[0]+dx,q[1]+dy]);}else{a[drag.kind][drag.index]=p;if(drag.kind==="direction")arrowSpeed(a);}draw();});
$("overlay").addEventListener("pointerup",()=>{drag=null;sync();});$("overlay").addEventListener("pointercancel",()=>{drag=null;});
$("newArea").onclick=()=>{$("player").pause();mode="polygon";draft=[];$("finishArea").hidden=false;note("Eckpunkte im Bild anklicken, dann Polygon abschließen.");};
$("finishArea").onclick=()=>{if(draft.length<3)return;const inherited=config.areas.find(a=>a.id===wholeFrameId)?.direction;config.areas=config.areas.filter(a=>a.id!==wholeFrameId);const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("");config.areas.push({id,name:`Bereich ${config.areas.length+1}`,enabled:true,polygon:draft,direction:inherited||null,angle_tolerance:60,speed:null,stationary:false,stationary_max:.02,line:null});selected=id;draft=[];mode=null;sync();};
$('wholeImage').onclick=()=>{const direction=area()?.direction;config=neutralConfig();selected=null;if(direction){config.areas=[{id:wholeFrameId,name:'Gesamtes Bild',enabled:true,polygon:[[0,0],[1,0],[1,1],[0,1]],direction,angle_tolerance:60,speed:null,stationary:false,stationary_max:.02,line:null}];selected=wholeFrameId;}mode=null;draft=[];sync();};
$("insertPoint").onclick=()=>{if(area()){mode="insert";note("Neue Position an einer Polygonkante anklicken.");}};
$("removePoint").onclick=()=>{if(area()&&vertex!==null&&area().polygon.length>3){area().polygon.splice(vertex,1);vertex=null;sync();}};
$("deleteArea").onclick=()=>{config.areas=config.areas.filter(a=>a.id!==selected);selected=config.areas[0]?.id;sync();};
for(const id of ["areaName","areaEnabled","angle","speedMin","speedMax","stationaryMax"]){$(id).onchange=()=>{const a=area();if(!a)return;a.name=$("areaName").value;a.enabled=$("areaEnabled").checked;a.angle_tolerance=Number($("angle").value);a.stationary_max=Number($("stationaryMax").value);if(a.speed)a.speed={min:Number($("speedMin").value),max:Number($("speedMax").value)};sync();};}
function ensureWholeImageArea(){
 let a=area();
 if(!a){a={id:wholeFrameId,name:'Gesamtes Bild',enabled:true,polygon:[[0,0],[1,0],[1,1],[0,1]],direction:null,angle_tolerance:60,speed:null,stationary:false,stationary_max:.02,line:null};config.areas.push(a);selected=a.id;}
 return a;
}
$("directionEnabled").onchange=()=>{const a=ensureWholeImageArea();a.direction=$("directionEnabled").checked?[[.35,.5],[.6,.5]]:null;if(a.direction)a.stationary=false;sync();};
$("speedEnabled").onchange=()=>{const a=ensureWholeImageArea();a.speed=$("speedEnabled").checked?{min:0,max:.3}:null;if(a.speed){a.stationary=false;arrowSpeed(a);}sync();};
$("stationary").onchange=()=>{const a=ensureWholeImageArea();a.stationary=$("stationary").checked;if(a.stationary){a.direction=null;a.speed=null;}sync();};
$("lineEnabled").onchange=()=>{const a=ensureWholeImageArea();a.line=$("lineEnabled").checked?[[.3,.65],[.7,.65]]:null;sync();};
for(const[id,key]of [["motionWindow","motion_window"],["minObservation","min_observation"],["maxGap","max_gap"]])$(id).onchange=()=>{config[key]=Number($(id).value);};
async function image(url){releasePlayer();const serial=++imageSerial;const response=await fetch(url);if(!response.ok)throw Error((await response.json()).error);const blob=await response.blob();if(serial!==imageSerial)return;const old=$("frame").src;$("frame").src=URL.createObjectURL(blob);await $("frame").decode();if(old.startsWith("blob:"))URL.revokeObjectURL(old);draw();}
const groupLabels={"start-live":"Startkamera · Originalbilder","course-live":"Streckenkamera · Originalbilder","finish-live":"Zielkamera · Originalbilder","master-program":"Programmvideo · mit LPE-Grafiken, getrennte Segmente; Lücken möglich"};
function resetOverlay(){++overlayEpoch;overlayRun=null;overlayTracks=[];overlaySample=null;overlayMode="file";overlayExplicitOff=false;overlayLastRequest=0;overlayLastTarget=null;$("overlayRun").replaceChildren();el('option','Keine Analyse / nur Original',$("overlayRun")).value='';$("overlayStatus").textContent="Keine Analyse ausgewählt.";}
function matchingRuns(){return loadedRuns.filter(r=>r.path===$("sourcePath").value&&['completed','running','cancelled','interrupted','failed'].includes(r.state)&&r.source_stat?.size===video?.bytes);}
function setOverlayRun(id){++overlayEpoch;overlayRun=loadedRuns.find(r=>r.id===id&&matchingRuns().includes(r))||null;overlaySample=null;overlayTracks=[];overlayLastRequest=0;overlayLastTarget=null;$("overlayRun").value=overlayRun?.id||'';draw();}
function chooseOverlayRuns(auto=false){
 if(overlayMode!=='file')return;
 const rows=matchingRuns(),old=overlayRun?.id;$("overlayRun").replaceChildren();el('option','Keine Analyse / nur Original',$("overlayRun")).value='';
 for(const r of rows){const o=el('option',`${r.variant==='reference'?'A: Referenz':'B: konfiguriert'} · ${r.start.toFixed(1)}–${(r.start+r.duration).toFixed(1)} s · ${r.state} · ${r.id.slice(0,8)}`,$("overlayRun"));o.value=r.id;}
 if(old&&rows.some(r=>r.id===old)){overlayRun=rows.find(r=>r.id===old);$("overlayRun").value=old;}
 else if(rows.length&&(auto||!overlayExplicitOff))setOverlayRun(rows[0].id);
 else setOverlayRun('');
 updateOverlay(Number($("previewTime").value));
}
function paintOverlay(t){
 const previous=overlayTracks,r=overlayRun;overlayTracks=[];const redraw=()=>{if(previous!==overlayTracks&&(previous.length||overlayTracks.length))draw();};
 if(document.body.dataset.workspace!=="offline"){$("overlayStatus").textContent="Vorschau · Quelle öffnen, um die Erfassung einzurichten.";redraw();return;}
 if(!r){$("overlayStatus").textContent=matchingRuns().length?'Overlay ausgeschaltet.':'Für diese Datei liegen keine passenden Analyseergebnisse vor. Testlauf starten, um Personen und BIBs auszuwerten.';redraw();return;}
 const media=t+r.source_start,tolerance=Math.min(.5,1/Math.max(1,r.analysis_hz));
 if(t<r.start||t>=r.start+r.duration){$("overlayStatus").textContent=`Außerhalb des analysierten Abschnitts ${r.start.toFixed(1)}–${(r.start+r.duration).toFixed(1)} s · Lauf ${r.id.slice(0,8)}`;}
 else if(overlaySample&&Math.abs(overlaySample.media_time-media)<=tolerance){overlayTracks=overlaySample.tracks||[];$("overlayStatus").textContent=`${r.variant==='reference'?'Referenz':'Konfiguriert'} ${r.id.slice(0,8)} · Analysebild ${overlaySample.media_time.toFixed(3)} s · ${overlayTracks.length} Personen · gespeicherte OCR, keine neue Inferenz`;}
 else $("overlayStatus").textContent=`Keine zeitnahen Analysedaten an dieser Position · Lauf ${r.id.slice(0,8)}${r.state==='running'?' (wird noch verarbeitet)':''}`;
 redraw();
}
async function updateOverlay(t,force=false){
 if(overlayMode!=='file')return;
 paintOverlay(t);if(document.body.dataset.workspace!=='offline')return;const r=overlayRun;
 if(!r||t<r.start||t>=r.start+r.duration||overlayBusy)return;
 const now=performance.now(),interval=Math.max(200,1000/Math.max(1,r.analysis_hz));
 if(!force&&(now-overlayLastRequest<interval||(r.state!=="running"&&overlaySample&&overlayLastTarget!==null&&Math.abs(t-overlayLastTarget)<.001)))return;
 const epoch=overlayEpoch;overlayBusy=true;overlayLastRequest=now;overlayLastTarget=t;
 try{const sample=await api(`sample?id=${r.id}&time=${t+r.source_start}`);
  if(epoch!==overlayEpoch||overlayMode!=='file')return;
  overlaySample=sample;paintOverlay($("player").hidden?Number($("previewTime").value):$("player").currentTime);
 }catch(e){if(epoch===overlayEpoch){overlaySample=null;overlayTracks=[];draw();$("overlayStatus").textContent=`Analysedaten nicht verfügbar: ${e.message}`;}}
 finally{overlayBusy=false;if(epoch!==overlayEpoch&&overlayMode==="file"&&overlayRun)updateOverlay(Number($("previewTime").value),true);}
}
$("overlayRun").onchange=()=>{overlayExplicitOff=!$("overlayRun").value;setOverlayRun($("overlayRun").value);updateOverlay(Number($("previewTime").value),true);};
$("overlayStart").onclick=safely(async()=>{if(!overlayRun)throw Error('Zuerst einen Analyse-Lauf auswählen.');await seekVideo(overlayRun.start);});
// Render against the displayed media clock. Only one bounded-rate HTTP request may be pending.
function overlayTick(){if(!$("player").hidden&&!$("player").seeking&&pendingSeek===null)updateOverlay($("player").currentTime);requestAnimationFrame(overlayTick);}
requestAnimationFrame(overlayTick);
function releasePlayer(){pendingSeek=null;const p=$("player");p.pause();if(p.hasAttribute('src')){p.removeAttribute('src');p.load();}p.hidden=true;$("frame").hidden=false;}
function timeDisplay(t){$("previewTime").value=t.toFixed(3);$("videoSeek").value=t;$("imageTime").textContent=`Video +${t.toFixed(2)} s`;}
function playerSource(){
 if(!video||video.status!=="video")throw Error("Zuerst ein verwendbares Video auswählen.");
 const p=$("player");if(!p.hasAttribute('src')){p.src=`/api/v1/capture/video?path=${encodeURIComponent($("sourcePath").value)}`;p.load();}
 ++imageSerial;$("frame").hidden=true;p.hidden=false;updateOverlay(Number($("previewTime").value),true);return p;
}
async function seekVideo(t){if(sessionView){t=Math.max(0,Math.min((video?.duration??Infinity)-.001,t));++sessionEpoch;overlayTracks=[];draw();sessionState=await api('media',{seek:t});return;}const p=playerSource();p.pause();const target=Math.max(0,Math.min(video.duration-.001,t));
 if(p.readyState>=1)p.currentTime=target;
 else pendingSeek=target;
 timeDisplay(target);
}
$("playPause").onclick=safely(async()=>{if(sessionView){sessionState=await api('media',{paused:!sessionState?.media_paused});return;}const p=playerSource();if(p.paused){const t=Number($("previewTime").value);if(p.readyState>=1)p.currentTime=t;else pendingSeek=t;await p.play();}else p.pause();});
$("player").onplay=()=>{$("playPause").textContent="Pause";};$("player").onpause=()=>{$("playPause").textContent="Wiedergabe";};
$("player").ontimeupdate=()=>{if(!$("player").hidden&&pendingSeek===null){timeDisplay($("player").currentTime);updateOverlay($("player").currentTime);}};
$("player").onseeking=()=>{overlayTracks=[];overlaySample=null;++overlayEpoch;draw();};
$("player").onseeked=()=>{updateOverlay($("player").currentTime,true);};
$("player").onloadedmetadata=()=>{if(pendingSeek!==null){$("player").currentTime=pendingSeek;pendingSeek=null;}draw();};
$("player").onerror=()=>{if($("player").hasAttribute('src'))note("Originalvideo kann im Browser nicht abgespielt werden (Datei/Codec oder Segment beschädigt). Standbild laden bzw. anderes Segment wählen; keine automatische Umkodierung.",true);};
$("videoSeek").oninput=safely(()=>seekVideo(Number($("videoSeek").value)));
for(const[id,sign]of [["previousFrame",-1],["nextFrame",1]])$(id).onclick=safely(()=>seekVideo(Number($("previewTime").value)+sign/(video?.fps||30)));
$("useTime").onclick=()=>{$("runStart").value=$("previewTime").value;};
window.addEventListener('pagehide',releasePlayer);
async function selectVideo(path){
 setSessionView(false);$("sourceKind").value="file";$("rtspField").hidden=true;$('operationMode').value='test';
 const serial=++selectionSerial;++imageSerial;releasePlayer();result=null;resetOverlay();video=null;
 $("sourcePath").value=path;$("sourceInfo").textContent="Videospuren werden geprüft …";$("playerControls").hidden=true;$("playerHint").hidden=true;
 const info=await api(`info?path=${encodeURIComponent(path)}`);if(serial!==selectionSerial)return;
 config=neutralConfig();selected=config.areas[0]?.id;sync();
 video=info;$("sourcePath").value=info.path;chooseOverlayRuns(true);$("previewTime").value=0;$("runStart").value=0;$("videoSeek").max=video.duration;$("videoSeek").value=0;
 const usable=video.status==='video';$("preview").disabled=!usable;
 $("sourceInfo").textContent=usable?`${video.width} × ${video.height} · ${video.video_codec} · ${video.fps.toFixed(2)} Bilder/s (Mittel) · ${video.duration.toFixed(2)} s · Ton: ${video.audio.map(a=>a.codec+' '+a.channels+' Kanäle').join(', ')||'keiner'} · Original unverändert. ${video.warning}`:`${video.status==='audio_only'?'Nur Ton / keine Videobilder':'Segment nicht verwendbar'} · ${video.warning}`;
 $("playerControls").hidden=!usable;$("playerHint").hidden=!usable;
 renderWorkflow();if(usable){await preview();if(serial===selectionSerial)note("Video ausgewählt. Neutrale Einrichtung: gesamtes Bild und alle Richtungen.");}
 else{$("frame").removeAttribute('src');$("imageTime").textContent="Kein Videobild";draw();note($("sourceInfo").textContent,true);}
}
async function browse(path){
 const serial=++browseSerial,j=await api(`files?path=${encodeURIComponent(path)}`);if(serial!==browseSerial)return;
 $("directory").value=j.path;$("groupInfo").textContent=groupLabels[j.path.split('/').pop()]||"Aufnahmen einzeln auswählen. Dateinamen und Aufnahmegruppen bleiben erhalten.";
 $("up").onclick=safely(()=>browse(j.parent??"."));$("files").replaceChildren();const pending=[];
 for(const entry of j.entries){const label=`${entry.directory?"📁 ":"▶ "}${entry.name}`,b=el("button",label,$("files"));b.setAttribute('aria-label',label);b.onclick=safely(()=>entry.directory?browse(entry.path):selectVideo(entry.path));
  if(entry.directory){if(groupLabels[entry.name])el('small',groupLabels[entry.name],b);}
  else{const badge=el('span','Videospuren werden geprüft …',b);badge.className='file-status';pending.push({entry,badge});}
 }
 // Bounded metadata requests; changing folders stops scheduling old entries.
 await Promise.all(Array.from({length:Math.min(3,pending.length)},async()=>{while(pending.length&&serial===browseSerial){const {entry,badge}=pending.shift();try{const m=await api(`info?path=${encodeURIComponent(entry.path)}`);badge.textContent=m.status==='video'?`${m.duration.toFixed(1)} s · ${m.width}×${m.height} · ${m.video_codec}${m.warning?' · ⚠ Bildlücken / Tonüberhang möglich':''}`:m.status==='audio_only'?'⚠ Nur Ton / keine Videobilder':'⚠ Datei nicht verwendbar';badge.classList.toggle('segment-warning',m.status!=='video'||!!m.warning);}catch(e){badge.textContent=`⚠ ${e.message}`;}}}));
}
async function preview(){const serial=selectionSerial;if(!$("sourcePath").value)throw Error("Zuerst ein Video auswählen.");const t=Number($("previewTime").value);overlayTracks=[];await image(`/api/v1/capture/frame.jpg?path=${encodeURIComponent($("sourcePath").value)}&time=${t}`);if(serial===selectionSerial){timeDisplay(t);updateOverlay(t,true);}}
$("browse").onclick=safely(()=>browse($("directory").value));$("preview").onclick=safely(async()=>{if(sessionView)await seekVideo(Number($("previewTime").value));else await preview();});
async function configs(){const s=await api('status'),old=$("configs").value;$("configs").replaceChildren();for(const name of s.configs){const o=el('option',name,$("configs"));o.value=name;}if(s.configs.includes(old))$("configs").value=old;templateControls();return s;}
function templateControls(){
 const hasTemplate=!!$('configs').value;
 $('deleteTemplate').disabled=templateDeletePending||!hasTemplate;
 $('load').disabled=!canEdit()||!hasTemplate;
 $('save').disabled=!canEdit();
}
$('configs').onchange=templateControls;
$('deleteTemplate').onclick=safely(async()=>{
 const name=$('configs').value;if(!name||templateDeletePending)return;
 if(!window.confirm(`Vorlage „${name}“ löschen? Aktive Bereiche und frühere Ergebnisse bleiben erhalten.`))return;
 templateDeletePending=true;templateControls();
 try{await api('config/delete',{name});await configs();note(`Vorlage „${name}“ gelöscht. Aktuelle Bereiche und Ergebnisse bleiben unverändert.`);}
 finally{templateDeletePending=false;templateControls();}
});
$("save").onclick=safely(async()=>{await api('config',{name:$("configName").value,config,path:$('sourceKind').value==='file'?$('sourcePath').value:undefined});await configs();$("configs").value=$("configName").value;note("Konfiguration gespeichert.");});
$("load").onclick=safely(async()=>{config=await api(`config?name=${encodeURIComponent($("configs").value)}`);selected=config.areas[0]?.id;$("configName").value=$("configs").value;mode=null;draft=[];sync();note("Vorlage geladen. Wirksam erst beim Starten oder Fortsetzen.");});
$("start").onclick=safely(async()=>{if(sessionState?.connected&&!window.confirm("Testlauf-Vergleich starten und die interaktive Quelle beenden? Bisherige Ergebnisse bleiben erhalten."))return;setSessionView(false);$("player").pause();if(!$("sourcePath").value)throw Error("Zuerst ein Video auswählen.");await api('start',{path:$("sourcePath").value,config,mode:$("runMode").value,start:Number($("runStart").value),duration:Number($("runDuration").value)});note("Offline-Vergleich gestartet. Anschließend die Quelle ausdrücklich wieder öffnen.");});
for(const id of ['cancel'])$(id).onclick=safely(async()=>{await api(id,{});note({pause:'Live pausiert.',resume:'Live wird fortgesetzt.',cancel:'Abbruch angefordert; laufende Inferenz wird beendet.'}[id]);});
function table(parent,headers,rows){const t=el('table',undefined,parent),head=el('tr',undefined,t);headers.forEach(h=>el('th',h,head));for(const row of rows){const tr=el('tr',undefined,t);row.forEach(v=>el('td',v===null?'—':String(v),tr));}}
function metricRows(r){const m=r.metrics||{};return [['Status',r.state],['Variante',r.variant],['Tracks',m.tracks],['Analysebilder',m.frames],['OCR ausgeführt',m.ocr_executed],['Basisaufträge vermieden',m.avoided_base],['Laufzeit s',m.wall_s?.toFixed(2)],['Prozess-CPU s',m.process_cpu_s?.toFixed(2)],['CPU-Auslastung (100 % = ein Kern)',m.process_cpu_percent?.toFixed(1)],['Kindprozess-CPU s',m.child_cpu_s?.toFixed(2)],['RAM Prozess (Stichprobe MiB)',m.sampled_peak_rss_bytes?(m.sampled_peak_rss_bytes/1048576).toFixed(1):null],['RAM mit Kindprozessen (Stichprobe MiB)',m.sampled_process_tree_peak_rss_bytes?(m.sampled_process_tree_peak_rss_bytes/1048576).toFixed(1):null],['Queue Maximum',m.max_queue],['Queue Wartezeit p95 s',m.queue_wait_wall_s?.p95?.toFixed(3)],['Bild → OCR p95 s',m.capture_to_ocr_wall_s?.p95?.toFixed(3)],['Geprüfte Meldungen',JSON.stringify(r.quality_counts||{})],['Tracks innerhalb / außerhalb',`${m.classification_tracks?.inside??0} / ${m.classification_tracks?.outside??0}`],['Tracks relevant / irrelevant / unklar',`${m.classification_tracks?.relevant??0} / ${m.classification_tracks?.irrelevant??0} / ${m.classification_tracks?.unclear??0}`],['Personendetektion s',m.pipeline?.detect_seconds?.toFixed(3)],['Tracking s',m.pipeline?.track_seconds?.toFixed(3)],['Bildauswahl / Sicherung s',m.selection_s?.toFixed(3)],['OCR s',m.ocr_s?.toFixed(3)],['Queue am Ende',JSON.stringify(m.pending_end||{})],['Auftragsausgänge',JSON.stringify(m.job_outcomes||{})],['Verdrängte Reserven',m.reserve_evicted],['Fehler',r.error||'—']];}
async function runs(){const j=await api('runs');loadedRuns=j.runs.sort((a,b)=>b.created_at.localeCompare(a.created_at));for(const id of ['runA','runB']){const old=$(id).value;$(id).replaceChildren();for(const r of loadedRuns){const o=el('option',`${r.created_at} · ${r.variant} · ${r.state} · ${r.id.slice(0,8)}`,$(id));o.value=r.id;}if(loadedRuns.some(r=>r.id===old))$(id).value=old;}if(!$("runB").value&&loadedRuns[1])$("runB").value=loadedRuns[1].id;chooseOverlayRuns();}
async function resultFrame(t){if(!result)return;const serial=selectionSerial,id=result.id;++overlayEpoch;const s=await api(`sample?id=${id}&time=${t}`);if(serial!==selectionSerial||result?.id!==id)return;overlayTracks=s.tracks||[];overlaySample=s;if(s.media_time!==undefined){await image(`/api/v1/capture/frame.jpg?path=${encodeURIComponent(result.path)}&time=${Math.max(0,s.media_time-result.source_start)}`);if(serial!==selectionSerial||result?.id!==id)return;$("imageTime").textContent=`Medienzeit ${s.media_time.toFixed(3)} s · ${result.variant}`;$("previewTime").value=Math.max(0,s.media_time-result.source_start);$("videoSeek").value=$("previewTime").value;$("overlayStatus").textContent=`Gespeicherter Lauf ${result.id.slice(0,8)} · ${result.variant} · Analysebild ${s.media_time.toFixed(3)} s`;}}
async function showRun(id){setSessionView(false);const serial=++selectionSerial;resetOverlay();releasePlayer();const next=await api(`result?id=${id}`);if(serial!==selectionSerial)return;const info=await api(`info?path=${encodeURIComponent(next.path)}`);if(serial!==selectionSerial)return;result=next;video=info;config=structuredClone(result.comparison_config);selected=config.areas[0]?.id;sync();$("sourcePath").value=result.path;chooseOverlayRuns();setOverlayRun(result.id);$("playerControls").hidden=false;$("playerHint").hidden=false;$("preview").disabled=false;$("videoSeek").max=video.duration;$("previewTime").value=result.start;$("runStart").value=result.start;$("runDuration").value=result.duration;$("metrics").replaceChildren();table($("metrics"),['Kennzahl','Wert'],metricRows(result));$("tracks").replaceChildren();table($("tracks"),['Track','Bereich','Relevanz im Verlauf','Linienereignisse'],Object.values(result.tracks).map(t=>[t.track_id,`${t.inside?'innen ':''}${t.outside?'außen':''}`,t.states.join(', '),t.crossings.length]));$("resultTime").min=result.source_start+result.start;$("resultTime").max=Number($("resultTime").min)+result.duration;$("resultTime").value=$("resultTime").min;renderMessages();await resultFrame(Number($("resultTime").value));}
function renderMessages(){$("messages").replaceChildren();for(const e of result.messages){const d=el('div',undefined,$("messages"));d.className='message';el('strong',`BIB ${e.number} · Track ${e.track_id} · ${e.media_time.toFixed(3)} s`,d);const see=el('button','Bild ansehen',d);see.onclick=safely(()=>resultFrame(e.media_time));const verdict=el('select',undefined,d);for(const[value,label]of [['unclear','Unklar / ungeprüft'],['correct','Visuell korrekt und richtige Person'],['false','Visuell falsch']]){const o=el('option',label,verdict);o.value=value;}verdict.value=result.reviews?.[e.id]?.verdict||'unclear';const input=el('input',undefined,d);input.placeholder='Sichtbeleg: Nummer, Trägerperson, Zeit / Unsicherheit';input.value=result.reviews?.[e.id]?.note||'';const save=el('button','Prüfurteil speichern',d);save.onclick=safely(async()=>{await api('review',{run_id:result.id,event_id:e.id,verdict:verdict.value,reviewer:$("reviewer").value,note:input.value});note('Prüfurteil mit Herkunft gespeichert. Keine automatische Gesamtquote.');});}}
$("resultTime").onchange=safely(()=>resultFrame(Number($("resultTime").value)));$("refreshRuns").onclick=safely(runs);$("showRun").onclick=safely(()=>showRun($("runA").value));
$("compare").onclick=safely(async()=>{currentCompare=await api(`compare?a=${$("runA").value}&b=${$("runB").value}`);$("comparison").replaceChildren();el('p',currentCompare.warning,$("comparison"));const a=metricRows(currentCompare.a),b=metricRows(currentCompare.b);table($("comparison"),['Kennzahl','A','B'],a.map((r,i)=>[r[0],r[1],b[i][1]]));table($("comparison"),['In B zeitlich nicht wiedergefunden','Referenzurteil','Einordnung'],currentCompare.missing_candidates.map(e=>[`${e.number} / T${e.track_id} / ${e.media_time.toFixed(2)} s`,e.reference_review?.verdict||'unklar','Verlustkandidat: physische Zuordnung visuell prüfen']));
 el('p',`Visuell bestätigte verlorene richtige Meldungen: ${currentCompare.verified_lost_correct_messages}`, $('comparison'));
 for(const e of currentCompare.a.messages){if(currentCompare.a.reviews[e.id]?.verdict!=='correct')continue;
 const d=el('div',undefined,$('comparison'));d.className='message';el('strong',`Richtige Referenz: ${e.number} / T${e.track_id} / ${e.media_time.toFixed(2)} s`,d);
 const verdict=el('select',undefined,d);for(const[v,label]of [['unclear','Vergleich unklar'],['lost','Richtige Meldung in B verloren'],['retained','Richtige Meldung in B erhalten']]){const o=el('option',label,verdict);o.value=v;}verdict.value=currentCompare.loss_reviews[e.id]?.verdict||'unclear';
 const evidence=el('input',undefined,d);evidence.placeholder='Visueller Abgleich derselben Person in beiden Läufen';evidence.value=currentCompare.loss_reviews[e.id]?.note||'';
 const save=el('button','Vergleichsurteil speichern',d);save.onclick=safely(async()=>{await api('review_loss',{a:currentCompare.a.id,b:currentCompare.b.id,event_id:e.id,verdict:verdict.value,reviewer:$('reviewer').value,note:evidence.value});note('Vergleichsurteil gespeichert; Vergleich neu laden aktualisiert die Zählung.');});
 }
});
$("download").onclick=()=>{if(!result)return;const a=el('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(currentCompare||result,null,2)],{type:'application/json'}));a.download='race-vision-ergebnis.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);};
async function poll(){try{const s=await api('status'),r=s.current;$("jobStatus").textContent=r?`${r.state} · ${r.variant||''} · ${r.frames??0} Bilder · ${r.ocr??0} OCR ${r.error||r.message||''}`:`Kein Vergleichsauftrag · ${s.ready?'Modelle bereit':'Modelle werden bereitgestellt'}`;$("progress").value=r?.progress||0;$("start").disabled=video?.status!=="video"||s.busy||!!r&&['running','queued'].includes(r.state);const key=`${r?.id}/${r?.state}`;if(key!==lastRunState){lastRunState=key;await runs();}}catch(e){$("jobStatus").textContent=`Verbindung: ${e.message}`;}setTimeout(poll,1000);}
window.addEventListener('resize',draw);safely(async()=>{const s=await configs();for(const root of s.video_roots||[s.video_root]){const o=el('option',root,$('videoRoots'));o.value=root;} $('videoRoots').onchange=safely(()=>browse($('videoRoots').value));config=structuredClone(s.active);selected=config.areas[0]?.id;sync();try{await browse('.');}catch(e){note(`Videoverzeichnis noch nicht verfügbar: ${e.message}`,true);}await runs();poll();})();


function setSessionView(enabled){
 sessionView=enabled;++sessionEpoch;sessionImageKey='';
 if(enabled){releasePlayer();overlayMode='session';++overlayEpoch;overlayTracks=[];draw();}
 else if(overlayMode==='session'){overlayMode='file';overlayTracks=[];draw();}
 $('archiveOverlayControls').hidden=enabled;$('archiveOverlayHint').hidden=enabled;renderWorkflow();
}
function showSessionStatus(s){
 sessionState=s;
 if(s.connected&&s.capture_enabled)$('operationMode').value=s.mode;
 if(sessionView&&s.capture_enabled&&s.connected&&JSON.stringify(config)!==JSON.stringify(s.active)){config=structuredClone(s.active);selected=config.areas[0]?.id;sync();}
 const state=s.pending_source?'Quelle wird geöffnet':!s.connected?'Quelle getrennt':s.capture_enabled?'Erfassung aktiv':'Erfassung pausiert · Bild läuft weiter';
 $('sessionStatus').textContent=`${state} · ${s.mode==='test'?'TEST – keine Consumer-Freigabe':'PRODUKTIV'} · ${s.source.kind==='file'?'Datei':'RTSP'}: ${s.source.value}${s.config_version?' · Regeln '+s.config_version.slice(0,8):''}${s.error?' · '+s.error:''}`;
 $('captureResume').disabled=sessionCommandPending||s.busy||(!s.pending_source&&s.connected&&s.capture_enabled);
 $('capturePause').disabled=sessionCommandPending||s.busy||!s.connected||!s.capture_enabled;$('editRegions').disabled=$('capturePause').disabled;$('openSource').disabled=s.busy;
 $('disconnectSource').disabled=sessionCommandPending||s.busy;$('operationMode').disabled=sessionCommandPending||s.connected&&s.capture_enabled;
 const editingLocked=!canEdit();
 templateControls();
 $('newArea').disabled=editingLocked;$('finishArea').disabled=editingLocked||draft.length<3;
 for(const id of ['insertPoint','deleteArea'])$(id).disabled=editingLocked||!area();
 $('removePoint').disabled=editingLocked||!area()||vertex===null||area().polygon.length<=3;
 $('directionEnabled').disabled=editingLocked;$('wholeImage').disabled=editingLocked;$('resetSetup').disabled=sessionCommandPending||s.busy||!s.connected;
 for(const element of document.querySelectorAll('#regionEditor input,#expertSettings input'))element.disabled=editingLocked;
 if(sessionView){$('playerControls').hidden=s.source.kind!=='file';$('playerHint').hidden=true;$('playPause').textContent=s.media_paused?'Video fortsetzen':'Video pausieren';}
 renderWorkflow();
}
async function openSession(restore){
 const kind=$('sourceKind').value;
 const request=kind==='file'?{kind,path:$('sourcePath').value,start:Number($('previewTime').value)}:{kind,url:$('rtspUrl').value};
 const response=await api('source',request);
 if(restore){config=neutralConfig();selected=config.areas[0]?.id;sync();}
 if(kind==='file'&&video)$('videoSeek').max=video.duration;
 setSessionView(true);showSessionStatus(response);$('operationMode').value='test';return response;
}
$('sourceKind').onchange=()=>{$('rtspField').hidden=$('sourceKind').value!=='rtsp';$('operationMode').value='test';renderWorkflow();};
$('openSource').onclick=safely(()=>openSession(true));
// Ignore older poll responses while an acquisition command is awaiting acknowledgement.
async function acquisitionCommand(action){
 if(sessionCommandPending)return;
 sessionCommandPending=true;++sessionEpoch;showSessionStatus(sessionState);
 try{await action();}
 finally{sessionCommandPending=false;++sessionEpoch;showSessionStatus(sessionState);}
}
$('captureResume').onclick=safely(()=>acquisitionCommand(async()=>{
 if(draft.length)throw Error('Zuerst das angefangene Polygon abschließen.');
 const draftConfig=structuredClone(config),mode=$('operationMode').value;
 if(!sessionState?.connected)await openSession(false);
 const response=await api('acquisition/resume',{config:draftConfig,mode});
 setSessionView(true);showSessionStatus(response);$('operationMode').value=mode;note('Einstellungen übernommen. Neuer Erfassungsabschnitt; Ergebnisse erscheinen automatisch im Bild.');
}));
async function pauseAcquisition(edit){
 await acquisitionCommand(async()=>{
  const response=await api('acquisition/pause',{});
  if(response.capture_enabled)throw Error('Erfassungspause wurde nicht bestätigt. Bitte erneut versuchen.');
  if(edit){config=structuredClone(response.active);selected=config.areas.some(a=>a.id===selected)?selected:config.areas[0]?.id;draft=[];mode=null;drag=null;}
  setSessionView(true);showSessionStatus(response);$('operationMode').value=response.mode;
  if(edit){document.body.dataset.workspace='capture';sync();}
  note('Erfassung pausiert. Bild läuft weiter. Bereich bearbeiten, dann „Übernehmen & Erfassung fortsetzen“.');
 });
 if(edit){$('setupPanel').scrollTop=$('regionPanel').offsetTop-$('setupPanel').offsetTop;$('newArea').focus({preventScroll:true});}
}
$('capturePause').onclick=safely(()=>pauseAcquisition(false));
$('editRegions').onclick=safely(()=>pauseAcquisition(true));
$('resetSetup').onclick=safely(async()=>{
 if(sessionState?.capture_enabled&&!window.confirm('Laufende Erfassung beenden und neu einrichten? Bisherige Ergebnisse bleiben erhalten.'))return;
 await acquisitionCommand(async()=>{
  const response=await api('acquisition/reset',{});
  config=neutralConfig();selected=null;vertex=null;mode=null;draft=[];drag=null;
  setSessionView(true);showSessionStatus(response);$('operationMode').value='test';sync();
  note('Neu eingerichtet: gesamtes Bild, alle Richtungen, Testmodus. Quelle und Videoposition bleiben erhalten.');
 });
});
$('disconnectSource').onclick=safely(async()=>{++sessionEpoch;showSessionStatus(await api('disconnect',{}));overlayTracks=[];draw();note('Quelle geschlossen. Bisherige Abschnitte bleiben erhalten.');});
$('returnSession').onclick=()=>{if(sessionState){config=structuredClone(sessionState.active);selected=config.areas[0]?.id;sync();}setSessionView(true);};
async function sessionPoll(){
 const epoch=sessionEpoch;
 try{
  const packet=await api(sessionView?'view':'session');sessionAvailable=true;
  if(epoch!==sessionEpoch||sessionCommandPending)return;
  showSessionStatus(packet);
  document.dispatchEvent(new CustomEvent("capture-observations", {detail:packet}));
  if(sessionView&&packet.image){
   const key=`${packet.connection_id}/${packet.image_time}/${packet.image_run_id}`;
   video={...(video||{}),width:packet.width,height:packet.height,status:'video'};
   if(packet.source.kind==='file'){$('sourcePath').value=packet.source.value;video.duration=packet.source.duration;video.fps=packet.source.fps;$('videoSeek').max=video.duration;}
   $('player').hidden=true;$('frame').hidden=false;
   if(key!==sessionImageKey){$('frame').src='data:image/jpeg;base64,'+packet.image;await $('frame').decode();if(epoch!==sessionEpoch)return;sessionImageKey=key;}
   overlayTracks=packet.tracks||[];timeDisplay(packet.image_position??packet.image_time);$('imageTime').textContent+=` · Medienzeit ${packet.image_time.toFixed(2)} s`;draw();
   $('overlayStatus').textContent=packet.capture_enabled?`${packet.image_kind==='analysis'?'Aktuelle Erkennung':'Warte auf erstes Analysebild'} · Abschnitt ${packet.image_run_id?.slice(0,8)||'—'} · ${overlayTracks.length} Personen · Bildrückstand ${Math.max(0,(packet.media_time||0)-packet.image_time).toFixed(2)} s · ${packet.mode==='test'?'Test':'Produktiv'}`:packet.config_version?'Erfassung pausiert · aktuelle Vorschau ohne alte Track-/BIB-Overlays':'Quelle bereit · aktuelle Vorschau, Erfassung noch nicht gestartet';
  }else if(sessionView){overlayTracks=[];draw();$('overlayStatus').textContent=packet.error||'Warte auf Quellbild';}
 }catch(e){$('sessionStatus').textContent=`Erfassungssteuerung nicht verfügbar: ${e.message}`;for(const id of ['openSource','captureResume','capturePause','editRegions','disconnectSource'])$(id).disabled=true;$('workflowState').textContent='Dienst nicht erreichbar';$('nextAction').textContent='Verbindung wird erneut geprüft. Keine Aktion wurde freigegeben.';}
 finally{setTimeout(sessionPoll,sessionView?250:1000);}
}
// Join an already running interactive source without changing its mode or configuration.
safely(async()=>{try{const s=await api('session');sessionAvailable=true;showSessionStatus(s);if(s.source_open&&!s.busy){$('sourceKind').value=s.source.kind;$('rtspField').hidden=s.source.kind!=='rtsp';$('operationMode').value=s.mode;config=structuredClone(s.active);selected=config.areas[0]?.id;sync();setSessionView(true);}}catch{}sessionPoll();})();


// Presentation is derived from the existing session; no duplicate acquisition state.
function canEdit(){
 const s=sessionState;
 return !sessionCommandPending&&!s?.busy&&!(s?.connected&&s.capture_enabled)&&
  (s?.connected||(document.body.dataset.workspace==='offline'&&video?.status==='video'));
}
function fitStage(){
 const space=$('videoSpace'),stage=$('stage');if(!space)return;
 const ratio=(video?.width||$('frame').naturalWidth||1280)/(video?.height||$('frame').naturalHeight||720);
 const width=Math.max(1,Math.min(space.clientWidth,space.clientHeight*ratio));
 stage.style.width=width+'px';stage.style.height=width/ratio+'px';
}
function renderWorkflow(){
 const s=sessionState,offline=document.body.dataset.workspace==='offline';
 const state=!s?.connected?'none':s.capture_enabled?'running':s.config_version?'paused':'ready';
 const previous=document.body.dataset.captureState;document.body.dataset.captureState=state;
 const connecting=!!s&&(s.pending_source||(s.source_open&&!s.connected&&!s.error));
 const labels={none:['Keine Quelle','Links eine Quelle auswählen und öffnen.'],ready:['Quelle bereit','Bereich und Richtung einrichten, Modus wählen und Erfassung starten.'],running:['Erfassung läuft','Personen und Startnummern beobachten. „Bereich bearbeiten“ pausiert die KI und öffnet den Editor.'],paused:['Erfassung pausiert','Bereich bearbeiten, dann übernehmen und fortsetzen. Das Bild läuft weiter.']};
 $('sessionControls').dataset.operating=state==='running'?(s.mode==='production'?'production':'test'):state;
 const operating={none:'QUELLE GETRENNT',ready:'QUELLE BEREIT – Erfassung noch nicht gestartet',paused:'ERFASSUNG PAUSIERT – keine neuen Beobachtungen',running:s?.mode==='production'?'LIVE / PRODUKTIV – API-Freigabe aktiv':'TESTBETRIEB – keine API-Ausgabe'};
 $('workflowState').textContent=s?.busy?'Offline-Vergleich läuft':connecting?'Quelle wird geöffnet …':operating[state];
 $('operatingBadge').hidden=state!=='running';$('operatingBadge').textContent=s?.mode==='production'?'PRODUKTIV':'TEST · keine Weitergabe';$('operatingBadge').classList.toggle('production',s?.mode==='production');
 $('nextAction').textContent=s?.error&&s?.source_open?'Quelle nicht verfügbar. Adresse oder Datei prüfen; Einzelheiten unter Diagnose.':s?.busy?'Fortschritt und Ergebnisse unter Offline-Vergleich.':labels[state][1];
 $('nextAction').title=$('nextAction').textContent;
 $('openSource').hidden=state!=='none'||offline;$('openSource').disabled=sessionCommandPending||!!s?.busy||connecting||($('sourceKind').value==='file'&&!$('sourcePath').value);
 $('captureResume').hidden=!['ready','paused'].includes(state)||offline;
 $('captureResume').textContent=state==='paused'?'Übernehmen & Erfassung fortsetzen':'Erfassung starten';
 $('capturePause').hidden=state!=='running';$('editRegions').hidden=state!=='running'||offline;
 $('returnSession').hidden=!s?.connected||sessionView;
 $('disconnectSource').hidden=!s?.source_open&&!s?.connected;
 $('sourceChangeHint').hidden=!s?.connected;
 const sourceLocked=!!s?.connected&&!offline;
 for(const control of document.querySelectorAll('#sourceChooser input:not([readonly]),#sourceChooser select,#files button,#browse,#up'))control.disabled=sourceLocked;
 if(sourceLocked)$('sourceKind').value=s.source.kind;
 // Persisted geometry is meaningful only on an open source or an offline video.
 $('overlay').toggleAttribute('hidden',!s?.connected&&!(offline&&video?.status==='video'));
 $('regionPanel').hidden=state==='none'&&!offline;
 $('regionLocked').hidden=state!=='running';$('regionEditor').hidden=state==='running';
 $('modePanel').hidden=offline;$('resetSetup').hidden=state==='none'||offline;$('directionPanel').hidden=state==='none'&&!offline;
 $('captureResume').classList.toggle('primary',true);
 $('filePicker').hidden=$('sourceKind').value!=='file';$('rtspField').hidden=$('sourceKind').value!=='rtsp';
 $('finishArea').hidden=mode!=='polygon';
 $('mediaOptions').hidden=!(video?.status==='video')||sessionView&&s?.source.kind!=='file';
 $('emptyVideo').hidden=(s?.connected||!sessionView)&&(!!video||$('frame').src.startsWith('blob:')||$('frame').src.startsWith('data:image/jpeg'));
 if(previous!==state){$('sourceChooser').open=state==='none';note(labels[state][1]);}
 $('sourceSummary').textContent=s?.connected?`${s.source.kind==='file'?s.source.value.split('/').pop():'RTSP-Kamera'} · Quelle ändern`:'Quelle auswählen';
 $('observationPanel').hidden=offline;$('offlinePanel').hidden=!offline;
 $('captureWorkspace').setAttribute('aria-pressed',String(!offline));$('offlineWorkspace').setAttribute('aria-pressed',String(offline));
 fitStage();
}
function workspace(name){
 document.body.dataset.workspace=name;++overlayEpoch;
 if(overlayMode==='file')updateOverlay(Number($('previewTime').value),true);
 if(name==='capture'&&sessionState?.connected&&!sessionView)$('returnSession').click();
 if(sessionState)showSessionStatus(sessionState);else renderWorkflow();
}
$('captureWorkspace').onclick=()=>workspace('capture');$('offlineWorkspace').onclick=()=>workspace('offline');
$('openDiagnostics').onclick=()=>$('diagnosticDialog').showModal();$('closeDiagnostics').onclick=()=>$('diagnosticDialog').close();
$('frame').addEventListener('load',()=>{fitStage();renderWorkflow();});
new ResizeObserver(fitStage).observe($('videoSpace'));
renderWorkflow();

(()=>{
"use strict";

// A read-only view of the existing event log. No recognition state is inferred here.
const prefix="session-";
const MAX_HISTORY = 100000;
const PAGE_SIZE = 50;
const state = { cursor: null, epoch: null, sequence: 0, history: [], leaders: new Map(),
  page: 0, latest: null, notices: new Set(), trackSnapshots: new Map(), relevance: new Map(), unrestrictedRuns: new Map(), runContexts: new Map(), reviewFrames: new Map(), recentLimit: 30 };
const el = id => document.getElementById(prefix+id);
const value = (number, suffix = "") => Number.isFinite(number) ? `${number.toFixed(2)}${suffix}` : "—";
const messages = { starting: "Warte auf Stream", unreachable: "Warte auf Stream", disconnected: "Stream unterbrochen · Warte auf Stream", connected: "Quelle verbunden" };
const memory = bytes => Number.isFinite(bytes) ? `${(bytes / 1024 ** 3).toFixed(2)} GiB` : "—";

function renderValues(id, rows) {
  const fragment = document.createDocumentFragment();
  for (const [label, text] of rows) {
    const cell = document.createElement("div");
    if (label === "RTSP-Quelladresse") cell.className = "address";
    if (label === "Letzte Verbindung (UTC)") cell.className = "connection-time";
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = label; dd.textContent = text;
    cell.append(dt, dd); fragment.appendChild(cell);
  }
  el(id).replaceChildren(fragment);
}

function renderConfiguration(status) {
  const source = status.source;
  // The API already masks passwords. Also hide the username in the operator display.
  let address = source.url || "—", protocol = "RTSP";
  try {
    if(source.kind==="file")throw new Error("local file");
    const parsed = new URL(address);
    if (parsed.username) parsed.username = "***";
    if (parsed.password) parsed.password = "***";
    if (!parsed.port) parsed.port = String(source.port || 554);
    protocol = parsed.protocol.slice(0, -1).toUpperCase();
    address = parsed.href;
  } catch { address = source.kind==="file"?source.url:"Nicht verfügbar";protocol=source.kind==="file"?"DATEI":protocol; }
  el("config-summary").textContent = `Wirksame Konfiguration · ${status.profile || "kein Profil"} · ${source.stream || source.id}`;
  renderValues("configuration", [
    ["Aktives Profil", status.profile || "Kein Profil (direkte Quelle)"],
    ["Quellstream", source.stream || "—"],
    ["RTSP-Quelladresse", address],
    ["Server / Port", `${source.server || "—"} : ${source.port || "—"}`],
    ["Transport", `${protocol} über ${(source.rtsp_transport || "—").toUpperCase()}`],
    ["Verbindungsstatus", messages[source.state] || source.state],
    ["Letzte Verbindung (UTC)", source.last_connected_at || "Noch keine Verbindung"],
    ["Race-Vision-Version", status.version || "—"]
  ]);
}

function renderResources(status) {
  const resources = status.resources;
  if (!resources || (Date.parse(status.now) / 1000 - resources.sampled_at) > 5) {
    el("resources").textContent = "Auslastung noch nicht verfügbar oder Messwerte veraltet.";
    return;
  }
  const host = resources.host, process = resources.process;
  const rows = [
    ["Rechner CPU", value(host.cpu_percent, " %")],
    ["Rechner RAM", `${memory(host.memory_used_bytes)} / ${memory(host.memory_total_bytes)} · ${value(host.memory_percent, " %")}`],
    ["Race Vision CPU", value(process.cpu_percent, " %")],
    ["Race Vision RAM", `${memory(process.memory_rss_bytes)} · ${value(process.memory_percent, " %")}`]
  ];
  if (Number.isFinite(host.cpu_temperature_c)) rows.push(["CPU-Temperatur", value(host.cpu_temperature_c, " °C")]);
  renderValues("resources", rows);
}

async function get(path) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    path=path.replace("/api/v1/","/api/v1/capture/observe/");
    const response = await fetch(path, { cache: "no-store", signal: controller.signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return await response.json();
  } finally { clearTimeout(timer); }
}

function notice(text) {
  state.notices.add(text);
  el("history-notice").hidden = false;
  el("history-notice").textContent = [...state.notices].join(" · ");
}

function accept(packet) {
  if (state.epoch && packet.epoch !== state.epoch) {
    notice("Dienst neu gestartet. Frühere Browserbeobachtungen bleiben erhalten; neuer Ereignis-Cursor.");
    state.leaders.clear();
    state.trackSnapshots.clear();
    state.relevance.clear();
    state.unrestrictedRuns.clear();
    state.runContexts.clear();
    state.reviewFrames.clear();
  }
  if (packet.gap || ((!state.cursor || packet.reset) && packet.oldest_sequence > 1)) {
    notice("Historienlücke: ältere Ereignisse sind nicht mehr in der API. Vollständige Laufdaten liegen in events.jsonl.");
    state.leaders.clear();
  }
  if (packet.epoch !== state.epoch) state.sequence = 0;
  state.epoch = packet.epoch;
  for (const event of packet.events) {
    if (event.sequence <= state.sequence) continue;
    state.sequence = event.sequence;
    if (!["bib_reading", "bib_candidates_changed", "bib_plausible", "run_ended", "track_started", "track_ended", "track_identity_reset"].includes(event.type)) continue;
    const key = JSON.stringify([packet.epoch, event.run_id, event.track_id]);
    let title;
    if (event.type === "track_started") title = "Track begonnen";
    if (event.type === "track_ended") title = "Track beendet";
    if (event.type === "track_identity_reset") {
      title = "Trackidentität zurückgesetzt · frühere Lesungen bleiben in der Historie";
      state.leaders.delete(key);
    }
    if (event.type === "bib_reading") title = `Lesung ${event.number}`;
    if (event.type === "bib_plausible") title = `BIB ${event.bib} · plausible (Modellregel)`;
    if (event.type === "run_ended") title = `Erfassungsabschnitt beendet · ${event.reason}`;
    if (event.type === "bib_candidates_changed") {
      const previous = state.leaders.get(key);
      title = previous && previous.leader !== event.leader
        ? `Korrektur ${previous.leader ?? "—"} → ${event.leader ?? "—"} · ${event.status}`
        : `BIB ${event.leader ?? "—"} · ${event.status}`;
      if (previous && previous.leader === event.leader && previous.status !== event.status) {
        title += ` · Status ${previous.status} → ${event.status}`;
      }
      state.leaders.set(key, { leader: event.leader, status: event.status });
      if (state.leaders.size > MAX_HISTORY) state.leaders.delete(state.leaders.keys().next().value);
    }
    state.history.push({ ...event, epoch: packet.epoch, title: `${event.mode==="test"?"[TEST] ":""}${title}` });
  }
  if (state.history.length > MAX_HISTORY) {
    state.history.splice(0, state.history.length - MAX_HISTORY);
    notice(`Browserhistorie auf ${MAX_HISTORY} Einträge begrenzt. Frühere Meldungen liegen in den Laufdaten.`);
  }
  state.cursor = packet.next;
}

// This projection never changes API events or recognition decisions. Capture decisions
// may only classify the same media instant (the event API rounds to milliseconds).
const trackKey = (run, id) => JSON.stringify([run, id]);
const relevanceKey = (run, id, time) => JSON.stringify([run, id, Math.round(time * 1000)]);
function rememberRelevance(run, id, decision) {
  if (!run || !Number.isFinite(decision?.media_time)) return;
  state.relevance.set(relevanceKey(run, id, decision.media_time), decision.relevance);
  if (state.relevance.size > MAX_HISTORY) state.relevance.delete(state.relevance.keys().next().value);
}
document.addEventListener("capture-observations", ({detail: packet}) => {
  if (packet.image_kind === "analysis" && packet.image && Number.isFinite(packet.image_time)) {
    state.reviewFrames.set(JSON.stringify([packet.image_run_id,Math.round(packet.image_time*1000)]),
      {image:packet.image,tracks:packet.tracks});
    // Reuse received analysis pictures; do not start another decoder or inference.
    let bytes = [...state.reviewFrames.values()].reduce((sum, frame) => sum + frame.image.length, 0);
    while (state.reviewFrames.size > 32 || bytes > 16*1024*1024) {
      const oldest=state.reviewFrames.keys().next().value;
      bytes-=state.reviewFrames.get(oldest).image.length; state.reviewFrames.delete(oldest);
    }
  }
  for (const row of packet.tracks || []) rememberRelevance(packet.image_run_id, row.track_id, row.decision);
});

async function pollTrackSnapshots() {
  const run = sessionState?.config_version ? sessionState.run_id : null;
  if (!run) return;
  if (!state.runContexts.has(run)) {
    const runs = await get("/api/v1/runs");
    const context = runs.runs.find(row => row.run_id === run);
    if (context) state.runContexts.set(run, context);
    if (state.runContexts.size > MAX_HISTORY) state.runContexts.delete(state.runContexts.keys().next().value);
  }
  const context = state.runContexts.get(run);
  // During resume/source changes the session can briefly retain the old run ID.
  if (!context || context.source_id !== sessionState?.source.id || context.config_version !== sessionState?.config_version) return;
  if (Array.isArray(sessionState.active?.areas) && !sessionState.active.areas.some(a => a.enabled))
    state.unrestrictedRuns.set(run, context.config_version);
  if (state.unrestrictedRuns.size > MAX_HISTORY) state.unrestrictedRuns.delete(state.unrestrictedRuns.keys().next().value);
  const packet = await get(`/api/v1/tracks?run_id=${encodeURIComponent(run)}`);
  if (sessionState?.run_id !== run) return;
  for (const row of packet.tracks) {
    if (row.run_id !== run) continue;
    state.trackSnapshots.set(trackKey(run, row.track_id), row);
    rememberRelevance(run, row.track_id, row.capture);
  }
  while (state.trackSnapshots.size > MAX_HISTORY) state.trackSnapshots.delete(state.trackSnapshots.keys().next().value);
}

function recentTracks(run) {
  const tracks = new Map();
  const ensure = id => {
    if (!tracks.has(id)) tracks.set(id, {track_id:id, reading:null, decision:null, sequence:0, updated:0, resetAt:-Infinity});
    return tracks.get(id);
  };
  for (const snapshot of state.trackSnapshots.values()) {
    if (snapshot.run_id === run && state.runContexts.get(run)?.source_id === sessionState?.source.id) ensure(snapshot.track_id).snapshot = snapshot;
  }
  for (const event of state.history) {
    if (event.epoch !== state.epoch || event.source_id !== sessionState?.source.id || event.run_id !== run || event.track_id == null) continue;
    const row = ensure(event.track_id);
    row.mode = event.mode;
    row.sequence = event.sequence;
    row.updated = event.known_at ?? row.updated;
    if (event.type === "track_identity_reset") {
      row.reading = null; row.decision = null; row.resetAt = event.media_time;
    }
    // Late work from an earlier identity remains auditable, but cannot label this identity.
    if (Number.isFinite(event.media_time) && event.media_time < row.resetAt) continue;
    if (event.type === "bib_reading" && event.number != null && String(event.number) !== "") row.reading = event;
    if (event.type === "bib_candidates_changed") row.decision = event;
    if (event.type === "bib_plausible") row.decision = {...event, leader:event.bib, status:"plausible"};
  }
  for (const row of tracks.values()) {
    const snapshot = row.snapshot;
    const bib = snapshot?.bib;
    // Hydrate retained tracks when the browser joined after their events left the ring.
    if (bib && bib.known_at != null && bib.known_at >= row.resetAt &&
        (!row.decision || bib.known_at > row.decision.known_at)) {
      const candidate = bib.candidates?.find(c => c.number === bib.leader);
      row.decision = {...bib, media_time:candidate?.last_media_time};
      row.updated = Math.max(row.updated, bib.known_at);
    }
    const decision = row.decision;
    row.number = decision?.leader ?? row.reading?.number;
    row.status = decision?.status ?? (row.reading ? "reading_only" : "no_attempt");
    row.hasReading = !!row.reading || (decision?.status === "plausible" && decision?.leader != null) || !!decision?.candidates?.length ||
      (snapshot?.readings > 0 && (bib?.known_at ?? -Infinity) >= row.resetAt);
    row.plausible = row.status === "plausible" && decision?.leader != null;
    row.time = decision?.leader != null ? decision.media_time : row.reading?.media_time;
    if (!row.hasReading) row.time = snapshot?.capture?.media_time;
    row.relevance = Number.isFinite(row.time) ? state.relevance.get(relevanceKey(run, row.track_id, row.time)) : null;
    if (!row.relevance && state.unrestrictedRuns.has(run)) row.relevance = "relevant";
    row.updated ||= snapshot?.last_seen ?? 0;
    row.mode ??= sessionState?.mode;
  }
  return [...tracks.values()].sort((a,b) => b.updated-a.updated || b.sequence-a.sequence || a.track_id-b.track_id);
}

function renderRecent() {
  const list = document.getElementById("recentObservations");
  const run = sessionState?.config_version ? sessionState.run_id : null;
  const rows = run ? recentTracks(run) : [];
  const mode = document.getElementById("bibFilter").value;
  const relevantOnly = document.getElementById("relevantOnly").checked;
  const filtered = rows.filter(row => (mode === "all" || (mode === "plausible" ? row.plausible : row.hasReading)) &&
    (!relevantOnly || row.relevance === "relevant"));
  const expanded=new Set([...list.querySelectorAll("li")].filter(li=>li.querySelector("details[open]")).map(li=>li.dataset.trackId));
  const fragment = document.createDocumentFragment();
  for (const row of filtered.slice(0, state.recentLimit)) {
    const item = document.createElement("li"), title = document.createElement("strong"), detail = document.createElement("small");
    item.dataset.trackId = row.track_id;
    title.textContent = `${row.mode === "test" ? "TEST · " : ""}${row.number != null ? `BIB ${row.number}` : row.hasReading ? "Nummer gelesen" : "Keine Nummer gelesen"}`;
    const status = row.plausible ? "plausibel" : row.status === "unresolved" ? "vorläufig (unresolved)" : row.status === "reading_only" ? "Lesung · BIB-Status noch nicht verfügbar" : row.status;
    const relevance = {relevant:"relevant", irrelevant:"irrelevant", unclear:"Relevanz unklar"}[row.relevance] || "Relevanz nicht dokumentiert";
    detail.textContent = `Track T${row.track_id} · ${status} · Bild ${value(row.time, " s")} · ${relevance}`;
    if (row.hasReading) {
      const inspect=document.createElement("button");inspect.className="bibInspect";
      inspect.textContent=title.textContent;inspect.setAttribute("aria-label",`BIB ${row.number ?? "Lesung"} von Track T${row.track_id} prüfen`);
      inspect.onclick=()=>inspectBib(run,row);title.replaceChildren(inspect);
    }
    item.append(title, detail);
    const diagnostic=document.createElement('details'),summary=document.createElement('summary'),explanation=document.createElement('small');
    summary.textContent='OCR-Diagnose';diagnostic.open=expanded.has(String(row.track_id));
    const attempts=row.snapshot?.attempts;
    explanation.textContent=row.hasReading?(row.plausible?'Zahlenlesung vorhanden · plausibel nach Modellregel':'Zahlenlesung vorhanden, noch nicht plausibel'):
      attempts===0?'Kein OCR-Versuch dokumentiert':Number.isFinite(attempts)?`OCR versucht (${attempts}), keine zugeordnete Lesung`:'OCR-Versuche für diesen Track nicht dokumentiert';
    diagnostic.append(summary,explanation);item.append(diagnostic);
    if (row.reading && row.reading.number !== row.decision?.leader) {
      const reading = document.createElement("small");
      reading.textContent = `Letzte OCR-Lesung: ${row.reading.number} · Bild ${value(row.reading.media_time, " s")} · Score ${value(row.reading.score)}`;
      item.append(reading);
    }
    fragment.append(item);
  }
  const scrollTop = list.scrollTop;
  list.replaceChildren(fragment);
  if (!filtered.length) list.textContent = "Keine Tracks für diese Filter. „Alle“ und ohne Relevanzfilter zeigen auch unklare Beobachtungen.";
  list.scrollTop = scrollTop;
  document.getElementById("recentMore").hidden = filtered.length <= state.recentLimit;
  document.getElementById("recentScope").textContent = run ? `${sessionState?.connected&&sessionState?.capture_enabled ? "Aktueller" : "Historie · letzter"} Abschnitt ${run.slice(0,8)}` : "Noch keine Erfassung.";
  const unknown = rows.filter(row => !row.relevance || row.relevance === "unclear").length;
  document.getElementById("recentFilterInfo").textContent = `${Math.min(filtered.length,state.recentLimit)} von ${filtered.length} passenden Tracks · ${rows.length} insgesamt${unknown ? ` · ${unknown} mit unklarer/fehlender Relevanz` : ""}`;
}
for (const id of ["bibFilter", "relevantOnly"]) document.getElementById(id).addEventListener("change", () => {
  state.recentLimit = 30; renderRecent();
});
document.getElementById("recentMore").addEventListener("click", () => {state.recentLimit += 30; renderRecent();});

let reviewRequest = 0;
document.getElementById("closeBibReview").onclick=()=>document.getElementById("bibReview").close();
document.getElementById("bibReview").addEventListener("close",()=>{++reviewRequest;});
async function inspectBib(run, row) {
  const dialog=document.getElementById("bibReview"),select=document.getElementById("bibReviewReading");
  const source=structuredClone(sessionState.source), request=++reviewRequest;
  const events=state.history.filter(e=>e.epoch===state.epoch && e.run_id===run && e.track_id===row.track_id && e.media_time>=row.resetAt);
  let readings=events.filter(e=>e.type==="bib_reading");
  const info=document.getElementById("bibReviewInfo"),canvas=document.getElementById("bibReviewCanvas");
  canvas.hidden=true;select.replaceChildren();info.textContent="Lesungen werden geladen …";
  document.getElementById("bibReviewTitle").textContent=`BIB ${row.number ?? "—"} · Track T${row.track_id} prüfen`;
  const confirmations=events.filter(e=>e.type==="bib_plausible");
  document.getElementById("bibReviewState").textContent=`${row.snapshot?.active===false?"Letzter gespeicherter":"Beim Öffnen bekannter"} BIB-Stand: ${row.decision?.leader ?? "—"} · ${row.status} · bekannt ab ${value(row.decision?.known_at," s")}. ${confirmations.length?"Bestätigung(en): "+confirmations.map(e=>`${e.bib} ab ${value(e.known_at," s")}`).join("; "):"Keine separate Bestätigung im verfügbaren Ereignisverlauf."}`;
  if(!dialog.open)dialog.showModal();
  if(!readings.length){
    try{const detail=await get(`/api/v1/tracks/${row.track_id}?run_id=${encodeURIComponent(run)}`);readings=(detail.readings||[]).filter(r=>r.media_time>=row.resetAt);}
    catch{ /* An expired track is explicit below, never replaced by current evidence. */ }
  }
  if(request!==reviewRequest||!dialog.open)return;
  if(!readings.length){info.textContent="Keine ursprüngliche OCR-Lesung mehr abrufbar. Historie/Export bzw. gespeicherte Laufdaten prüfen.";return;}
  for(const [index,reading] of readings.entries()){
    const option=document.createElement("option");option.value=index;
    option.textContent=`${reading.number} · Bild ${value(reading.media_time," s")} · OCR ${value(reading.score)}`;select.append(option);
  }
  let selected=readings.findLastIndex(r=>r.number===row.number);select.value=String(selected<0?readings.length-1:selected);
  select.onchange=async()=>{
    const token=++reviewRequest,reading=readings[Number(select.value)];canvas.hidden=true;info.textContent="Originalbild wird geladen …";
    const cached=state.reviewFrames.get(JSON.stringify([run,Math.round(reading.media_time*1000)]));
    let objectUrl=null;
    try{
      let imageUrl, sourceWidth, sourceHeight;
      if(cached)imageUrl="data:image/jpeg;base64,"+cached.image;
      else if(source.kind==="file"){
        const metadata=await api(`info?path=${encodeURIComponent(source.value)}`);
        sourceWidth=metadata.width;sourceHeight=metadata.height;
        const time=reading.media_time-(source.pts_offset||0);
        if(!Number.isFinite(time)||time<0)throw Error("Ungültiger Originalzeitpunkt.");
        const response=await fetch(`/api/v1/capture/frame.jpg?path=${encodeURIComponent(source.value)}&time=${time}`);
        if(!response.ok)throw Error("Originalbild nicht abrufbar (Datei fehlt oder Bildlücke).");
        objectUrl=URL.createObjectURL(await response.blob());imageUrl=objectUrl;
      }else throw Error("Kein gespeichertes Analysebild dieses RTSP-Zeitpunkts vorhanden. Eine Livequelle ist nicht rückspulbar; vorhandene Aufzeichnung verwenden.");
      const picture=new Image();picture.src=imageUrl;await picture.decode();
      if(token!==reviewRequest||!dialog.open)return;
      canvas.width=picture.naturalWidth;canvas.height=picture.naturalHeight;
      const ctx=canvas.getContext("2d");ctx.drawImage(picture,0,0);
      // File previews are scaled to 1280 px; evidence coordinates refer to source pixels.
      const width=cached?picture.naturalWidth:(sourceWidth||picture.naturalWidth);
      const height=cached?picture.naturalHeight:(sourceHeight||picture.naturalHeight);
      const box=(bbox,color,label)=>{
        if(!Array.isArray(bbox)||bbox.length!==4||!bbox.every(Number.isFinite))return;
        const [x1,y1,x2,y2]=bbox,x=canvas.width/width,y=canvas.height/height;
        ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=3;ctx.font="18px sans-serif";
        ctx.strokeRect(x1*x,y1*y,(x2-x1)*x,(y2-y1)*y);ctx.fillText(label,x1*x,Math.max(20,y1*y-5));
      };
      const person=cached?.tracks?.find(t=>t.track_id===row.track_id);
      if(person)box(person.bbox,"#5beba8",`T${row.track_id}`);
      box(reading.region,"#ffb64d",`OCR ${reading.number} → T${row.track_id}`);
      canvas.hidden=false;
      info.textContent=`Original-Lesung ${reading.number} · Bild ${value(reading.media_time," s")} · bekannt ${value(reading.known_at," s")} · Zuordnung ${reading.reason||"nicht dokumentiert"}. ${cached?"Empfangenes Analysebild.":"Originaldatei am OCR-Zeitpunkt (Seek, nicht garantiert bildgenau)."} ${person?"Personenbox dieses Bilds markiert.":"Keine historische Personenbox verfügbar; nur dokumentierte OCR-Fläche markiert, sofern vorhanden."}`;
    }catch(error){if(token===reviewRequest)info.textContent=error.message;}
    finally{if(objectUrl)URL.revokeObjectURL(objectUrl);}
  };
  await select.onchange();
}

function renderHistory() {
  const list = el("observations");
  const scrollTop = list.scrollTop;
  const history=state.history.filter(row=>row.source_id===state.latest?.source.id);
  const total = history.length;
  const lastPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);
  state.page = el("follow").checked ? lastPage : Math.min(state.page, lastPage);
  const first = state.page * PAGE_SIZE;
  el("previous").disabled = state.page === 0;
  el("next").disabled = state.page >= lastPage;
  el("page-count").textContent = total ? `${first + 1}–${Math.min(first + PAGE_SIZE, total)} von ${total}` : "0 Beobachtungen";
  if (!total){list.textContent="Noch keine BIB-Beobachtungen für diese Quelle.";return;}
  const fragment = document.createDocumentFragment();
  for (const row of history.slice(first, first + PAGE_SIZE)) {
    const item = document.createElement("li");
    item.className = row.type;
    const title = document.createElement("strong");
    title.textContent = row.title;
    item.appendChild(title);
    const candidates = (row.candidates || []).map(c => `${c[0]}: ${c[1]} Bilder, Stütze ${value(c[2])}`).join("; ");
    const lines = [
      `${row.recorded_at} · ${row.track_id === null ? "Laufende" : `Track T${row.track_id}`} · #${row.sequence}`,
      `Bild ${value(row.media_time, " s")} · bekannt ${value(row.known_at, " s")}`,
      row.type === "bib_reading" ? `OCR-Score ${value(row.score)} · ${row.producer} · Zuordnung ${row.reason} (Query T${row.query_track_id})` : candidates,
      `Run ${row.run_id} · Instanz ${row.epoch}`
    ];
    for (const line of lines.filter(Boolean)) {
      const text = document.createElement("small");
      text.textContent = line;
      item.appendChild(text);
    }
    fragment.appendChild(item);
  }
  list.replaceChildren(fragment);
  list.scrollTop = el("follow").checked ? list.scrollHeight : scrollTop;
}

function renderStatus(status) {
  state.latest = status;
  const source = status.source;
  const telemetry = status.telemetry;
  // A retained telemetry row from an ended run is not current throughput.
  const current = source.connected && telemetry?.run_id === source.run_id ? telemetry : null;
  const jobs = current?.jobs;
  el("version").textContent = `v${status.version}`;
  el("connection").textContent = `${messages[source.state] || source.state} · ${source.id}`;
  el("source-error").hidden = !source.error;
  el("source-error").textContent = source.error || "";
  renderConfiguration(status);
  renderResources(status);
  const metrics = [
    ["Analyse", value(current?.analysis?.fps, " Bilder/s")],
    ["Quelle", value(current?.source?.fps_received, " Bilder/s")],
    ["Analyseabstand", value(current?.analysis?.lag_s, " s")],
    ["OCR-Rückstand", value(jobs?.oldest_pending_s, " s")],
    ["Wartende Aufträge", jobs ? String(Object.values(jobs.pending).reduce((a, b) => a + b, 0)) : "—"],
    ["Neuverbindungen", String(source.reconnects)],
    ["Letzter Frame (UTC)", source.last_frame_at || "—"],
    ["Lauf", source.run_id || "Noch kein Lauf"],
    ["RTSP-Monitor", status.monitoring.enabled ? status.monitoring.state || "startet" : "ausgeschaltet"]
  ];
  renderValues("metrics", metrics);
  const essential=document.getElementById("essentialStatus");essential.replaceChildren();
  for(const [label,text] of [["Analyse",sessionState?.capture_enabled&&sessionState?.connected?value(current?.analysis?.fps," Bilder/s"):"pausiert"],["OCR wartet",jobs?String(Object.values(jobs.pending).reduce((a,b)=>a+b,0)):"—"]]){const cell=document.createElement("div"),dt=document.createElement("dt"),dd=document.createElement("dd");dt.textContent=label;dd.textContent=text;cell.append(dt,dd);essential.append(cell);}
}

async function poll() {
  try {
    const status = await get("/api/v1/status");
    renderStatus(status);
  } catch {
    el("connection").textContent = "Dienst nicht erreichbar · erneuter Versuch folgt";
    el("resources").textContent = "Keine aktuellen Messwerte · Dienst nicht erreichbar";
    el("metrics").textContent = "Keine aktuelle Analysetelemetrie";
  }
  try { await pollTrackSnapshots(); }
  catch { notice("Trackdetails vorübergehend nicht erreichbar; fehlende Relevanz wird nicht geschätzt."); }
  try {
    // Bound each polling turn, while still draining bursts without losing the cursor.
    for (let page = 0; page < 10; page++) {
      const packet = await get(`/api/v1/events?limit=1000${state.cursor ? `&since=${encodeURIComponent(state.cursor)}` : ""}`);
      accept(packet);
      if (!packet.more) break;
    }
    el("event-error").hidden = true;
    renderHistory();renderRecent();
  } catch {
    el("event-error").hidden = false;
    el("event-error").textContent = "Ereignisse vorübergehend nicht erreichbar. Der nächste Abruf setzt am letzten Cursor fort.";
  }
  setTimeout(poll, 1000);
}

el("previous").addEventListener("click", () => { el("follow").checked = false; state.page--; renderHistory(); });
el("next").addEventListener("click", () => { el("follow").checked = false; state.page++; renderHistory(); });
el("follow").addEventListener("change", renderHistory);
el("export").addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify({ cursor: state.cursor, notices: [...state.notices], observations: state.history, track_snapshots: [...state.trackSnapshots.values()], run_contexts: [...state.runContexts.values()], unrestricted_runs: [...state.unrestrictedRuns].map(([run_id, config_version]) => ({run_id, config_version})), observed_relevance: [...state.relevance].map(([key, relevance]) => { const [run_id, track_id, milliseconds] = JSON.parse(key); return {run_id, track_id, media_time:milliseconds / 1000, relevance}; }) }, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url; link.download = "race-vision-beobachtungen.json"; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
poll();

})();
