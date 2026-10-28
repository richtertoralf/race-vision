'use strict';
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE),fs=require('fs');
const [base,out]=process.argv.slice(2);
(async()=>{const browser=await chromium.launch();const evidence={date:new Date().toISOString(),errors:[]};try{
 const page=await browser.newPage({viewport:{width:1500,height:1100}});page.on('pageerror',e=>evidence.errors.push(e.message));
 evidence.before=await(await page.request.get(base+'/api/v1/capture/status')).json();
 for(const path of ['/', '/monitor']){await page.goto(base+path);await expect(page).toHaveURL(base+'/monitor');await expect(page.locator('#workflowState')).toHaveText('Keine Quelle');await expect(page.locator('#session-version')).not.toBeEmpty();}
 await page.getByRole('button',{name:'📁 finish-live',exact:true}).click();
 await page.getByRole('button',{name:'▶ 2026-10-25_08-25-45-616480.mp4',exact:true}).click();
 await expect(page.locator('#sourceInfo')).toContainText('1280 × 720');
 await page.waitForFunction(()=>{const f=document.querySelector('#frame');return f.src.startsWith('blob:')&&f.complete&&f.naturalWidth>0;});
 await expect(page.locator('#openSource')).toBeVisible();await expect(page.locator('#openSource')).toBeEnabled();
 await page.locator('#sessionControls').screenshot({path:out+'/development-controls.png'});
 for(const viewport of [{width:1920,height:1080},{width:1366,height:768}]){
  await page.setViewportSize(viewport);await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollHeight)).toBeLessThanOrEqual(viewport.height+1);
  await page.screenshot({path:out+`/development-linda-${viewport.width}.png`});
 }
 evidence.after=await(await page.request.get(base+'/api/v1/capture/status')).json();
 expect(evidence.after.active).toEqual(evidence.before.active);expect(evidence.after.paused).toBe(true);expect(evidence.after.busy).toBe(false);expect(evidence.errors).toEqual([]);
 console.log('Development 8781: common aliases, diagnostics, real Linda selection/preview; stored config and capture state unchanged');
}finally{fs.writeFileSync(out+'/development-browser.json',JSON.stringify(evidence,null,2));await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});
