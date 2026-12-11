const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const catalog = require('../data/explore.json');
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
 try{
 const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:1});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 // Use actual Leaflet packaged locally; no need for remote map tiles for an interaction test.
 await page.route('https://unpkg.com/leaflet@1.9.4/dist/leaflet.js',r=>r.fulfill({path:require.resolve('leaflet/dist/leaflet.js'),contentType:'application/javascript'}));
 await page.route('https://unpkg.com/leaflet@1.9.4/dist/leaflet.css',r=>r.fulfill({path:require.resolve('leaflet/dist/leaflet.css'),contentType:'text/css'}));
 await page.route('https://tile.openstreetmap.org/**',r=>r.fulfill({contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+X2ioAAAAASUVORK5CYII=','base64')}));
 await page.goto('http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});
 await page.waitForFunction(()=>document.querySelectorAll('#exploreCards .clusterCard').length===9);
 assert.equal(await page.locator('#exploreCity option').count(),23);
 assert.equal(await page.locator('#exploreCount').textContent(),catalog.total.toLocaleString('zh-TW'));
 assert.equal(await page.locator('#detailWorkspace').isVisible(),false);
 assert.equal(await page.locator('#exploreCards .clusterMetric strong').first().textContent(),catalog.counties['臺北市'][0].activity.toLocaleString('zh-TW'));
 await page.locator('#exploreCards .bookmark').nth(0).click();
 await page.locator('#exploreCards .bookmark').nth(1).click();
 assert.equal(await page.locator('#exploreCompare').isVisible(),true);
 assert.equal(await page.locator('#exploreCompareTable tr').first().locator('th').count(),3);
 await page.locator('#exploreIndustry').selectOption('clothes');
 await page.locator('#exploreSort').selectOption('peers');
 const counts=await page.locator('#exploreCards .clusterCard').evaluateAll(cards=>cards.map(c=>Number(c.querySelectorAll('.clusterMetric strong')[1].textContent.replace(/,/g,''))));
 assert.deepEqual(counts,[...counts].sort((a,b)=>b-a));
 await page.locator('#exploreCity').selectOption('新北市');
 assert.equal(await page.locator('#exploreResultCount').textContent(),catalog.counties['新北市'].length+' 個候選點');
 await page.locator('#exploreSearch').fill('板橋');
 await page.waitForFunction(()=>document.querySelectorAll('#exploreCards .clusterCard').length>0);
 assert.ok((await page.locator('#exploreCards .clusterCard h3').allTextContents()).every(x=>x.includes('板橋')));
 await page.locator('#exploreCards .clusterGo').first().click();
 await page.waitForFunction(()=>document.querySelector('#status').dataset.state==='success',{},{timeout:30000});
 assert.ok((await page.locator('#resultLocation').textContent()).includes('板橋'));
 assert.ok(Number((await page.locator('#total').textContent()).replace(/,/g,''))>0);
 assert.equal(await page.locator('#districtLabel').textContent(),'新北市板橋區');
 assert.ok(await page.locator('#rows tr').count()>0);
 await page.locator('#stats .stat').first().click();
 assert.ok((await page.locator('#filterCount').textContent()).length>0);
 await page.locator('#backExplore').click();
 assert.equal(await page.locator('#exploreWorkspace').isVisible(),true);
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Mobile page overflows horizontally');
 assert.deepEqual(errors,[]);
 console.log('PASS mobile: nationwide selection, ranking, search, comparison, site analysis, filter, back navigation; no JavaScript errors');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
