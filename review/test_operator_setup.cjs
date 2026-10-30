'use strict';
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE);
const fs=require('fs');const base=process.argv[2];fs.mkdirSync('debug/issue65',{recursive:true});
(async()=>{const browser=await chromium.launch();try{
 const page=await browser.newPage({viewport:{width:1366,height:768}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 const status=async()=>await(await page.request.get(base+'/api/v1/capture/session')).json();
 await page.goto(base+'/monitor');await expect(page.locator('#workflowState')).toContainText('QUELLE BEREIT');
 await expect(page.locator('#overlayStatus')).toContainText('Quelle bereit');
 const connection=(await status()).connection_id;
 for(const viewport of [{width:1366,height:768},{width:1920,height:1080}]){
  await page.setViewportSize(viewport);await page.locator('#sourceChooser').evaluate(e=>e.open=true);
  const r=await page.evaluate(()=>{const start=document.querySelector('#captureResume').getBoundingClientRect(),mode=document.querySelector('#operationMode').getBoundingClientRect(),left=document.querySelector('#setupPanel').getBoundingClientRect();return {startBottom:start.bottom,modeBottom:mode.bottom,left:start.left,right:start.right,panelRight:left.right,header:!!document.querySelector('#sessionControls #captureResume'),height:document.documentElement.scrollHeight};});
  expect(r.startBottom).toBeLessThanOrEqual(viewport.height);expect(r.modeBottom).toBeLessThanOrEqual(viewport.height);expect(r.right).toBeLessThanOrEqual(r.panelRight);expect(r.header).toBe(false);expect(r.height).toBeLessThanOrEqual(viewport.height);await page.screenshot({path:`debug/issue65/setup-${viewport.width}.png`});
 }
 await page.locator('#resetSetup').click();await expect(page.locator('#operationMode')).toHaveValue('test');expect((await status()).connection_id).toBe(connection);
 await page.locator('#directionEnabled').check();await expect(page.locator('circle[data-kind=direction]')).toHaveCount(2);await expect(page.locator('polygon[data-area]')).toHaveCount(0);
 await page.locator('#resetSetup').click();await expect(page.locator('circle[data-kind=direction]')).toHaveCount(0);
 await page.locator('#expertSettings').evaluate(e=>e.open=true);await page.locator('#advancedRules').evaluate(e=>e.open=true);
 await page.locator('#stationary').check();await expect(page.locator('#editHint')).toContainText('Gesamtes Bild');
 await page.locator('#resetSetup').click();await expect(page.locator('#stationary')).not.toBeChecked();
 await page.locator('#expertSettings').evaluate(e=>e.open=false);
 await page.locator('#operationMode').selectOption('production');await page.locator('#captureResume').click();await expect(page.locator('#workflowState')).toHaveText('LIVE / PRODUKTIV – API-Freigabe aktiv');
 await expect.poll(async()=>(await(await page.request.get(base+'/api/v1/events')).json()).events.length).toBeGreaterThan(0);
 const before=await status();page.once('dialog',d=>d.dismiss());await page.locator('#resetSetup').click();expect((await status()).run_id).toBe(before.run_id);expect((await status()).capture_enabled).toBe(true);
 page.once('dialog',d=>d.accept());await page.locator('#resetSetup').click();await expect(page.locator('#workflowState')).toContainText('QUELLE BEREIT');await expect(page.locator('#operationMode')).toHaveValue('test');
 expect((await status()).connection_id).toBe(connection);expect((await status()).active.areas).toEqual([]);
 await page.locator('#captureResume').click();await expect(page.locator('#workflowState')).toHaveText('TESTBETRIEB – keine API-Ausgabe');
 await expect.poll(async()=>(await status()).run_id).not.toBe(before.run_id);const testRun=(await status()).run_id;
 await expect(page.locator('#overlay .personBox')).toHaveCount(1);
 const publicEvents=(await(await page.request.get(base+'/api/v1/events')).json()).events;expect(publicEvents.every(e=>e.run_id!==testRun)).toBe(true);
 await page.locator('#editRegions').click();await expect(page.locator('#workflowState')).toContainText('ERFASSUNG PAUSIERT');await page.locator('#resetSetup').click();
 await expect(page.locator('#operationMode')).toHaveValue('test');await expect(page.locator('#workflowState')).toContainText('QUELLE BEREIT');expect((await status()).connection_id).toBe(connection);
 expect(errors).toEqual([]);console.log('Operator setup: fixed left actions, direction without polygon, reset ready/running/paused, confirmation, mode and API fence OK');
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1)});
