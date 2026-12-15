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
 await page.waitForFunction(()=>!document.querySelector('#recRun').disabled,{},{timeout:45000});
 assert.equal(await page.locator('#recommendWorkspace').isVisible(),true);
 assert.equal(await page.locator('#exploreWorkspace').isVisible(),false);
 for(const [width,height] of [[320,568],[360,740],[390,844],[430,932],[844,390]]){
   await page.setViewportSize({width,height});
   const v=await page.evaluate(()=>({w:innerWidth,doc:document.documentElement.scrollWidth,button:document.querySelector('#recRun').getBoundingClientRect().height}));
   assert.ok(v.doc<=width+1&&v.button>=44,'Recommendation layout '+JSON.stringify(v));
 }
 await page.setViewportSize({width:390,height:844});
 await page.locator('#recRun').click();
 assert.equal(await page.locator('#recCards .recCard').count(),10);
 await page.locator('#decisionMapBtn').click();
 await page.waitForFunction(()=>document.querySelectorAll('#decisionMap .decisionMarker').length===10);
 assert.equal(await page.locator('#decisionMapList .decisionMapRow').count(),10);
 await page.locator('#decisionMapList .decisionMapRow').first().click();
 assert.equal(await page.locator('#decisionMap .leaflet-popup').count(),1);
 await page.locator('#recCards .decisionPick').nth(0).click();
 await page.locator('#recCards .decisionPick').nth(1).click();
 await page.locator('#decisionCompareBtn').click();
 assert.equal(await page.locator('#decisionCompareTable tr').first().locator('th').count(),3);
 assert.equal(await page.locator('#decisionRadar .radarLegend').count(),2);
 await page.locator('#decisionClear').click();
 assert.equal(await page.locator('#decisionCompareTable tr').count(),0);
 await page.locator('#decisionQuality summary').click();
 assert.equal(await page.locator('#qualityRows .qualityRow').count(),6);
 await page.locator('#decisionQuadBtn').click();
 console.log('PASS decision map, candidate comparison, radar and data completeness');

 assert.equal(await page.locator('#quadChart svg circle').count(),catalog.total);
 assert.equal(await page.locator('#quadGroups .quadGroup').count(),4);
 await page.locator('#quadChart .quadPick').selectOption('0');
 assert.equal(await page.locator('#quadOpen').isEnabled(),true);
 await page.locator('#recProfit').click();
 for(const [id,v] of Object.entries({profitRent:'50000',profitLabor:'120000',profitFixed:'30000',profitMargin:'55',profitVariable:'5',profitAov:'1500',profitDays:'30',profitTarget:'100000'}))await page.locator('#'+id).fill(v);
 await page.locator('#profitCalc').click();
 assert.equal(await page.locator('#profitBreakEven').textContent(),'400,000 元');
 assert.equal(await page.locator('#profitOrders').textContent(),'9 筆');
 assert.equal(await page.locator('#profitTargetRevenue').textContent(),'600,000 元');
 await page.locator('#profitVariable').fill('55');
 await page.locator('#profitCalc').click();
 assert.equal(await page.locator('#profitResults').isVisible(),false);
 await page.locator('#profitClose').click();
 console.log('PASS quadrants and break-even simulator');

 const scores=await page.locator('#recCards .recScore strong').allTextContents();
 assert.deepEqual(scores.map(Number),scores.map(Number).sort((a,b)=>b-a));
 await page.locator('#recRegion').selectOption('臺北市');
 await page.locator('#recRun').click();
 assert.ok((await page.locator('#recCards .rankLabel').allTextContents()).every(t=>t.includes('臺北市')));
 await page.locator('#recBudget').selectOption('100000');
 await page.locator('#recRun').click();
 assert.ok((await page.locator('#recSummary').textContent()).includes('租金待確認'));
 await page.locator('#recBudget').selectOption('0');
 await page.locator('#recRun').click();
 await page.locator('#recCards .clusterGo').first().click();
 await page.waitForFunction(()=>document.querySelector('#status').dataset.state==='success',{},{timeout:30000});
 assert.equal(await page.locator('#industry').inputValue(),'shoes');
 await page.locator('#backExplore').click();
 assert.equal(await page.locator('#recommendWorkspace').isVisible(),true);
 console.log('PASS recommendation: mobile layout, ranking, region, budget, drill-down, return');
 // A controlled Photon response tests the integration without consuming public geocoder quota.
 await page.route('https://photon.komoot.io/api/**',r=>r.fulfill({contentType:'application/json',body:JSON.stringify({features:[{properties:{name:'台北101',countrycode:'TW',street:'市府路',housenumber:'45'},geometry:{type:'Point',coordinates:[121.56447,25.03396]}},{properties:{name:'outside Taiwan',countrycode:'JP'},geometry:{type:'Point',coordinates:[139.7,35.6]}}]})}));
 await page.locator('#modeDetail').click();
 await page.locator('#addressQuery').fill('臺北市信義區市府路45號');
 await page.locator('#addressSearch').click();
 await page.waitForFunction(()=>document.querySelectorAll('#addressResults .addressResult').length===1);
 await page.locator('#addressResults .addressResult').click();
 assert.equal(await page.locator('#districtPick').inputValue(),'臺北市信義區');
 assert.ok((await page.locator('#coords').textContent()).includes('25.03396'));
 await page.locator('#run').click();
 await page.waitForFunction(()=>document.querySelector('#status').dataset.state==='success',{},{timeout:30000});
 assert.ok((await page.locator('#resultLocation').textContent()).includes('台北101'));
 await page.locator('#coordinateEntry summary').click();
 await page.locator('#coordinateQuery').fill('0,0');
 await page.locator('#coordinateGo').click();
 assert.ok((await page.locator('#coords').textContent()).includes('25.03396'));
 await page.locator('#coordinateQuery').fill('25.052, 121.521');
 await page.locator('#coordinateGo').click();
 assert.ok((await page.locator('#coords').textContent()).includes('25.05200'));
 assert.equal(await page.locator('#districtPick').inputValue(),'臺北市中山區');
 console.log('PASS storefront address selection (mocked Photon), district synchronization, analysis and coordinate validation');
 await page.locator('#modeRecommend').click();
 await page.locator('#recMall').click();
 await page.waitForFunction(()=>document.querySelectorAll('#mallPick option').length>20,{},{timeout:30000});
 assert.equal(await page.locator('#mallMode').inputValue(),'curated');
 assert.ok((await page.locator('#mallStatus').textContent()).includes(String(require('../data/mall-curated.json').total)));
 await page.locator('#mallMode').selectOption('osm');
 await page.waitForFunction(()=>document.querySelectorAll('#mallPick option').length>50);
 await page.locator('#mallMode').selectOption('curated');
 await page.locator('#mallCity').selectOption('新竹縣');
 await page.locator('#mallSearch').fill('遠東百貨');
 await page.waitForFunction(()=>document.querySelectorAll('#mallPick option').length===2);
 assert.ok((await page.locator('#mallSelection').textContent()).includes('竹北'));
 await page.locator('#mallCounter').click();
 for(const [id,v] of Object.entries({counterSales:'600000',counterMargin:'60',counterRate:'25',counterMinimum:'120000',counterLabor:'100000',counterFixed:'20000',counterFitout:'360000',counterMonths:'36',counterVariable:'5',counterAov:'1500',counterDays:'30'}))await page.locator('#'+id).fill(v);
 await page.locator('#counterCalc').click();
 assert.equal(await page.locator('#counterFee').textContent(),'150,000 元');
 assert.equal(await page.locator('#counterProfit').textContent(),'50,000 元');
 assert.equal(await page.locator('#counterBreakEven').textContent(),'454,546 元');
 await page.locator('#counterClose').click();
 await page.locator('#mallCompareAdd').click();
 await page.locator('#mallCity').selectOption('臺北市');
 await page.locator('#mallSearch').fill('A13');
 await page.waitForFunction(()=>document.querySelectorAll('#mallPick option').length===2);
 await page.locator('#mallCompareAdd').click();
 assert.equal(await page.locator('#mallCompareTable tr').first().locator('th').count(),3);
 assert.ok((await page.locator('#mallCompareTable').textContent()).includes('遠百竹北'));
 await page.locator('#mallCompareClear').click();
 await page.locator('#mallSalesPanel summary').click();
 await page.locator('#mallSalesYear').selectOption('2024');
 assert.ok((await page.locator('#mallSalesRows').textContent()).includes('173 億元'));
 assert.ok((await page.locator('#mallSalesRows').textContent()).includes('含新竹SOGO'));
 await page.locator('#mallCity').selectOption('新竹縣');
 await page.locator('#mallSearch').fill('遠東百貨');
 await page.waitForFunction(()=>document.querySelectorAll('#mallPick option').length===2);
 console.log('PASS curated mall comparison and sourced performance scope');

 await page.locator('#mallAnalyze').click();
 await page.waitForFunction(()=>document.querySelector('#status').dataset.state==='success',{},{timeout:30000});
 assert.equal(await page.locator('#districtPick').inputValue(),'新竹縣竹北市');
 assert.ok((await page.locator('#resultLocation').textContent()).includes('遠百竹北'));
 await page.locator('#mallPanel summary').click();
 console.log('PASS mall catalogue, county and name filtering, direct analysis');


 await page.locator('#modeExplore').click();
 await page.waitForFunction(()=>document.querySelectorAll('#exploreCards .clusterCard').length===9);
 assert.equal(await page.locator('#exploreCity option').count(),23);
 assert.equal(await page.locator('#exploreCount').textContent(),catalog.total.toLocaleString('zh-TW'));
 assert.equal(await page.locator('#detailWorkspace').isVisible(),false);
 const layout=[];
 for(const [width,height] of [[320,568],[360,740],[390,844],[430,932],[844,390]]){
   await page.setViewportSize({width,height});
   await page.evaluate(()=>window.scrollTo(0,0));
   const v=await page.evaluate(()=>{
     const box=id=>document.querySelector(id).getBoundingClientRect();
     const button=box('#exploreCards .clusterGo'),card=box('#exploreCards .clusterCard');
     const overflow=[...document.querySelectorAll('#exploreWorkspace .welcomeMetrics>div,#exploreCards .clusterMetric,#exploreCards .clusterCard,#exploreWorkspace .exploreFilters label')].filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.className||e.tagName);
     return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,cardTop:Math.round(card.top),actionBottom:Math.round(button.bottom),actionHeight:Math.round(button.height),overflow};
   });
   assert.ok(v.documentWidth<=width+1,'Page overflow '+JSON.stringify(v));
   assert.deepEqual(v.overflow,[],'Content clipping '+JSON.stringify(v));
   assert.ok(v.actionHeight>=44,'Main button touch target too small');
   if(width<600){assert.ok(v.cardTop<height,'First card not visible '+JSON.stringify(v));if(height>=844)assert.ok(v.actionBottom<=height+80,'First action too far below fold '+JSON.stringify(v))}
   layout.push(v);
 }
 console.log('Mobile layout measurements',JSON.stringify(layout));
 await page.setViewportSize({width:390,height:844});
 await page.evaluate(()=>window.scrollTo(0,0));

 assert.equal(await page.locator('#exploreCards .clusterMetric strong').first().textContent(),catalog.counties['臺北市'][0].activity.toLocaleString('zh-TW'));
 await page.locator('#exploreCards .bookmark').nth(0).click();
 await page.locator('#exploreCards .bookmark').nth(1).click();
 assert.equal(await page.locator('#exploreCompare').isVisible(),true);
 const dock=await page.locator('#compareDock').boundingBox();
 assert.ok(dock&&dock.y>=0&&dock.y+dock.height<=844,'Comparison dock not inside viewport');
 await page.locator('#dockCompare').click();
 await page.locator('#exploreCards .bookmark').nth(1).scrollIntoViewIfNeeded();
 assert.equal(await page.locator('#exploreCompareTable tr').first().locator('th').count(),3);
 assert.equal(await page.locator('#exploreIndustry optgroup').count(),11);
 assert.equal(await page.locator('#exploreIndustry option').count(),121);
 const chooseType=async(term,label)=>{await page.locator('#exploreIndustryTrigger').click();await page.locator('#industrySearch').fill(term);await page.locator('#industryOptions button').filter({hasText:label}).first().click();assert.equal(await page.locator('#industryDialog').isVisible(),false)};
 await chooseType('咖啡廳','咖啡廳');
 assert.equal(await page.locator('#exploreCards .clusterCard').first().locator('.clusterMetric strong').nth(1).textContent(),String(catalog.counties['臺北市'][0].types['amenity:cafe']||0));
 await chooseType('美髮','美髮／理髮');
 assert.equal(await page.locator('#exploreCards .clusterCard').first().locator('.clusterMetric strong').nth(1).textContent(),String(catalog.counties['臺北市'][0].types['shop:hairdresser']||0));
 await chooseType('服飾店','服飾店');
 await page.locator('#advancedToggle').click();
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
 assert.equal(await page.locator('#industry').inputValue(),'clothes');
 assert.ok(await page.locator('#rows tr').count()>0);
 await page.locator('#villageDetail summary').click();
 await page.waitForFunction(()=>document.querySelectorAll('#villagePick option').length>1,{},{timeout:30000});
 await page.locator('#villageGender').selectOption('female');
 assert.ok(Number((await page.locator('#villageTarget').textContent()).replace(/,/g,''))>0);
 await page.locator('#transitDetail summary').click();
 await page.waitForFunction(()=>document.querySelectorAll('#transitRows .transitRow').length>0,{},{timeout:30000});
 await page.locator('#transitSystem').selectOption('rail');
 await page.locator('#transitSearch').fill('竹北');
 assert.ok((await page.locator('#transitRows').textContent()).includes('竹北'));
 await page.locator('#brandDetail summary').click();
 await page.locator('#brandScope').selectOption('all');
 const name=await page.locator('#rows tr').first().locator('td').first().textContent();
 await page.locator('#brandQuery').fill(name);
 await page.locator('#brandRun').click();
 assert.ok(await page.locator('#brandRows button').count()>0);
 await page.locator('#brandReset').click();
 const downloadPromise=page.waitForEvent('download');
 await page.locator('#detailReport').click();
 const download=await downloadPromise;
 assert.ok(download.suggestedFilename().endsWith('.html'));
 const report=require('node:fs').readFileSync(await download.path(),'utf8');
 assert.ok(report.includes('板橋')&&report.includes('戶籍人口')&&report.includes('歷史成交租賃'));
 console.log('PASS village demographics, rail lookup, brand map, HTML decision report');

 for(const [width,height] of [[320,568],[360,740],[390,844],[430,932],[844,390]]){
   await page.setViewportSize({width,height});
   const v=await page.evaluate(()=>({width:innerWidth,doc:document.documentElement.scrollWidth,mapWidth:Math.round(document.querySelector('#map').getBoundingClientRect().width),runHeight:Math.round(document.querySelector('#run').getBoundingClientRect().height)}));
   assert.ok(v.doc<=width+1,'Detail overflow '+JSON.stringify(v));
   assert.ok(v.mapWidth>200&&v.runHeight>=44,'Detail controls too small '+JSON.stringify(v));
   console.log('Detail layout',JSON.stringify(v));
 }
 await page.setViewportSize({width:390,height:844});
 await page.locator('#stats .stat').first().click();
 assert.ok((await page.locator('#filterCount').textContent()).length>0);
 await page.locator('#backExplore').click();
 assert.equal(await page.locator('#exploreWorkspace').isVisible(),true);
 await chooseType('火鍋','火鍋／鍋物');
 assert.equal(await page.locator('#exploreIndustry').inputValue(),'hotpot');
 if(catalog.schema===3){const rows=catalog.counties['新北市'].filter(x=>(x.area+' '+x.anchors.join(' ')).includes('板橋'));const count=x=>Object.entries(x.cuisines||{}).reduce((n,[k,v])=>n+(k.split(';').some(t=>['hot_pot','hotpot','shabu_shabu'].includes(t))?v:0),0);const actual=Number(await page.locator('#exploreCards .clusterMetric strong').nth(1).textContent());assert.equal(actual,Math.max(...rows.map(count)))}else{assert.equal(await page.locator('#exploreCards .clusterMetric strong').nth(1).textContent(),'—')}
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Mobile page overflows horizontally');

 // V3.7: independent tablet and desktop browser acceptance.
 for(const [width,height,touch] of [[768,1024,true],[1024,768,true],[1280,800,false],[1440,900,false],[1920,1080,false]]){
   const d=await browser.newPage({viewport:{width,height},hasTouch:touch,deviceScaleFactor:1});
   const pageErrors=[];d.on('pageerror',e=>pageErrors.push(e.message));
   try{
     await d.route('https://unpkg.com/leaflet@1.9.4/dist/leaflet.js',r=>r.fulfill({path:require.resolve('leaflet/dist/leaflet.js'),contentType:'application/javascript'}));
     await d.route('https://unpkg.com/leaflet@1.9.4/dist/leaflet.css',r=>r.fulfill({path:require.resolve('leaflet/dist/leaflet.css'),contentType:'text/css'}));
     await d.route('https://tile.openstreetmap.org/**',r=>r.fulfill({contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+X2ioAAAAASUVORK5CYII=','base64')}));
     await d.goto('http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});
     await d.waitForFunction(()=>!document.querySelector('#recRun').disabled,{},{timeout:45000});
     const initial=await d.evaluate(()=>({doc:document.documentElement.scrollWidth,form:document.querySelector('.recIntro').getBoundingClientRect().width,empty:document.querySelector('.desktopRecEmpty').getBoundingClientRect().width}));
     assert.ok(initial.doc<=width+1&&initial.form>=250&&initial.empty>0,'Desktop/tablet landing layout '+JSON.stringify({width,...initial}));
     await d.locator('#recRun').click();
     assert.equal(await d.locator('#recCards .recCard').count(),10);
     assert.equal(await d.locator('#decisionMapPanel').isVisible(),false);
     assert.equal(await d.locator('#decisionComparePanel').isVisible(),false);
     const result=await d.evaluate(()=>({doc:document.documentElement.scrollWidth,list:document.querySelector('#recListTitle').getBoundingClientRect().top,quality:document.querySelector('#decisionQuality').getBoundingClientRect().top}));
     assert.ok(result.doc<=width+1&&result.list<result.quality,'Result hierarchy '+JSON.stringify({width,...result}));
     await d.locator('#decisionMapBtn').click();
     await d.waitForFunction(()=>document.querySelectorAll('#decisionMap .decisionMarker').length===10);
     await d.locator('#modeExplore').click();
     await d.waitForFunction(()=>document.querySelectorAll('#exploreCards .clusterCard').length>0);
     assert.ok(await d.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Explore overflow '+width);
     await d.locator('#modeDetail').click();
     assert.ok(await d.locator('.detailJump a').count()>=6);
     assert.ok(await d.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Detail overflow '+width);
     await d.locator('.detailJump a[href="#details"]').click();
     await d.locator('#modeLease').click();
     assert.ok(await d.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Lease overflow '+width);
     await d.locator('#sourcePageLink').click();
     await d.waitForURL('**/sources.html');
     assert.equal(await d.locator('.source-line').count(),24);
     assert.ok(await d.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Sources overflow '+width);
     assert.deepEqual(pageErrors,[]);
     console.log('PASS desktop/tablet viewport',width,height,JSON.stringify(initial));
   }finally{await d.close()}
 }
 assert.deepEqual(errors,[]);
 console.log('PASS mobile: nationwide selection, ranking, search, comparison, site analysis, filter, back navigation; no JavaScript errors');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
