'use strict';
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE),fs=require('fs');
const [base,out]=process.argv.slice(2);fs.mkdirSync(out,{recursive:false});
const source=require('path').join(process.env.RACE_VISION_DATA||require('path').join(require('os').homedir(),'race-vision-data'),'linda/videos/finish-live/2026-10-25_08-25-45-616480.mp4');
(async()=>{const browser=await chromium.launch();const evidence={date:new Date().toISOString(),source,errors:[],runs:[]};let page;
try{
 page=await browser.newPage({viewport:{width:1366,height:768}});page.on('pageerror',e=>evidence.errors.push(e.message));
 const get=async path=>await(await page.request.get(base+'/api/v1/'+path)).json();
 const post=async(path,data)=>{const r=await page.request.post(base+'/api/v1/capture/'+path,{data});expect(r.ok(),await r.text()).toBe(true);return r.json();};
 await expect.poll(async()=>{try{return (await get('capture/status')).ready;}catch{return false;}},{timeout:60000}).toBe(true);
 for(const kind of ['file','rtsp']){
  await post('source',kind==='file'?{kind,path:source,start:1800}:{kind,url:'rtsp://127.0.0.1:18554/linda-test'});
  await expect.poll(async()=>(await get('capture/view')).image_time,{timeout:45000}).toBeGreaterThan(0);
  await page.goto(base+'/monitor');await expect(page.locator('#workflowState')).toContainText('Quelle bereit',{ignoreCase:true});
  await expect(page.locator('#frame')).toHaveAttribute('src',/^data:image\/jpeg/);
  await page.locator('#captureResume').click();
  await expect(page.locator('#overlay .personBox')).not.toHaveCount(0,{timeout:45000});
  const record={kind,active:await get('capture/session'),status:await get('capture/observe/status'),labels:await page.locator('#overlay text').allTextContents()};
  await page.locator('.imagePanel').screenshot({path:out+'/'+kind+'-active.png'});
  expect((await get('events')).events).toEqual([]);expect((await get('tracks')).tracks).toEqual([]);
  await page.locator('#capturePause').click();await expect(page.locator('#overlay .personBox')).toHaveCount(0);
  const first=await get('capture/session');await expect.poll(async()=>(await get('capture/session')).media_time).toBeGreaterThan(first.media_time);
  record.paused=await get('capture/session');expect(record.paused.connection_id).toBe(record.active.connection_id);
  const counts=(await get('capture/observe/status')).pipeline.analysis_frames;
  await page.waitForTimeout(750);expect((await get('capture/observe/status')).pipeline.analysis_frames).toBe(counts);
  await page.locator('.imagePanel').screenshot({path:out+'/'+kind+'-paused.png'});
  await page.locator('#newArea').click();await page.locator('#overlay').scrollIntoViewIfNeeded();const r=await page.locator('#overlay').boundingBox();
  for(const[x,y]of [[.02,.03],[.98,.03],[.98,.98],[.02,.98]])await page.mouse.click(r.x+x*r.width,r.y+y*r.height);
  await page.locator('#finishArea').click();await page.locator('#captureResume').click();
  await expect(page.locator('#overlay .personBox')).not.toHaveCount(0,{timeout:45000});
  record.resumed=await get('capture/session');expect(record.resumed.connection_id).toBe(record.active.connection_id);expect(record.resumed.run_id).not.toBe(record.active.run_id);
  expect(record.resumed.config_version).not.toBe(record.active.config_version);
  record.resumedStatus=await get('capture/observe/status');
  await page.locator('.imagePanel').screenshot({path:out+'/'+kind+'-resumed.png'});
  await page.locator('#sourceSummary').click();await page.locator('#disconnectSource').click();evidence.runs.push(record);
 }
 expect(evidence.errors).toEqual([]);console.log('Real Linda file + RTSP transport: automatic persons/tracks, pause with flowing image/no analysis/reconnect, polygon resume/new section, consumer fence OK');
}catch(e){evidence.failure=String(e);if(page)await page.screenshot({path:out+'/failure.png'});throw e;}
finally{fs.writeFileSync(out+'/evidence.json',JSON.stringify(evidence,null,2));await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
