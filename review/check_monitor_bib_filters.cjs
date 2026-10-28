'use strict';
// Read-only check of the installed development UI; no capture commands.
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE),fs=require('fs');
const [base,out]=process.argv.slice(2);
(async()=>{const browser=await chromium.launch();try{
 const page=await browser.newPage({viewport:{width:1366,height:768}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 const session=async()=>await(await page.request.get(base+'/api/v1/capture/session')).json();
 const before=await session();await page.goto(base+'/monitor');
 await expect(page.locator('#bibFilter option')).toHaveText(['Erkannt','Plausibel','Alle']);
 await expect(page.locator('#bibFilter')).toHaveValue('read');await expect(page.locator('#relevantOnly')).toBeChecked();
 await expect(page.locator('#recentFilterInfo')).toContainText('Tracks');
 await page.locator('#bibFilter').selectOption('all');await page.locator('#relevantOnly').uncheck();
 await expect(page.locator('#stage')).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollHeight)).toBeLessThanOrEqual(769);
 await page.screenshot({path:out+'/filters-development.png'});
 const after=await session();
 for(const key of ['active','config_version','generation','connection_id','run_id','capture_enabled','mode','source'])expect(after[key]).toEqual(before[key]);
 expect(errors).toEqual([]);fs.writeFileSync(out+'/filters-development.json',JSON.stringify({before,after,errors},null,2));
 console.log('Development monitor: filter choices/defaults, independent controls, fixed viewport, capture configuration and state unchanged');
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});
