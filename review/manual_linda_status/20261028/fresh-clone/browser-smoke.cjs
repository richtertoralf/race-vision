const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const fs=require('fs');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try {
 const page=await browser.newPage({viewport:{width:1920,height:1080}}),errors=[];
 page.on('pageerror',e=>errors.push(String(e)));
 await page.goto('http://127.0.0.1:18782/monitor');
 await page.request.post('http://127.0.0.1:18782/api/v1/capture/source',{data:{kind:'file',path:process.cwd()+'/debug/dev/videos/test.mp4'}});
 await page.locator('#captureResume').waitFor({state:'visible'});
 await page.locator('#captureResume').click();
 await page.waitForFunction(()=>document.body.dataset.captureState==='running');
 const running=await page.locator('#workflowState').innerText();
 await page.locator('#capturePause').click();
 await page.waitForFunction(()=>document.body.dataset.captureState==='paused');
 const paused=await page.locator('#workflowState').innerText();
 const geometry=await page.evaluate(()=>({width:innerWidth,height:innerHeight,pageHeight:document.documentElement.scrollHeight,canDraw:!document.querySelector('#newArea').disabled}));
 await page.screenshot({path:'debug/handoff/monitor-smoke.png'});
 if(errors.length||geometry.pageHeight>geometry.height||!geometry.canDraw)throw Error(JSON.stringify({errors,geometry}));
 fs.writeFileSync('debug/handoff/browser-smoke.json',JSON.stringify({viewport:{width:1920,height:1080},running,paused,geometry,errors,result:'passed'},null,2));
 console.log(JSON.stringify({running,paused,geometry,errors,result:'passed'}));
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
