/** Offline acceptance: no repo dependency; set A1_PLAYWRIGHT and A1_CHROMIUM for real rendering. */
import assert from "node:assert/strict";
import { readFile, mkdir } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import vm from "node:vm";

const here=dirname(fileURLToPath(import.meta.url));
const template=await readFile(join(here,"snapshot.html"),"utf8");
const script=template.match(/<script id="snapshot-view">([\s\S]+?)<\/script>/)[1];
const sandbox=vm.createContext({ TextDecoder, atob });
vm.runInContext(script,sandbox);
const api=vm.runInContext("({decodeSnapshot,framesFor,windowFor,visibleZones,visibleReadings,readySegments})",sandbox);
const root=resolve(process.argv[2]??".");
const first=join(root,"four","A1_4TF.html"), second=join(root,"legacy","A1_FORECAST.html");
const files=[first,second];
const snapshots=[];
for(const file of files){
  const html=await readFile(file,"utf8"),raw=await readFile(file.replace(/\.html$/,".json"),"utf8");
  const embedded=html.match(/<script id="snapshot-data" type="application\/octet-stream">([^<]+)<\/script>/)[1];
  const decoded=api.decodeSnapshot(embedded);
  assert.equal(decoded.raw,raw);
  assert(Object.isFrozen(decoded.model.chart.timeframe_data[0].candles[0]));
  assert.doesNotMatch(html,/<script[^>]+src=|\bfetch\(|WebSocket|XMLHttpRequest/);
  snapshots.push({model:decoded.model,raw});
}
const [causal,legacy]=snapshots;
assert.equal(causal.model.mode,"CAUSAL");
assert.equal(causal.model.range_utc.as_of,"2026-01-06T00:00:00Z");
assert.equal(causal.model.chart.forecast_scenarios.length,0);
assert.deepEqual(Array.from(api.framesFor(causal.model),x=>x.tf),["4h","1h","15m","5m"]);
const frame=causal.model.chart.timeframe_data[0], saved=JSON.stringify(causal.model);
assert.equal(api.windowFor(frame.candles,15,0).length,15);
assert.notEqual(api.windowFor(frame.candles,15,5)[0],api.windowFor(frame.candles,15,0)[0]);
const points=api.visibleReadings(frame,frame.candles,"ema_20");
assert(points.some(Boolean));
assert.equal(api.visibleReadings(frame,frame.candles,"ema_50").filter(Boolean).length,0);
assert(api.readySegments(points).every(([a,b])=>b.i===a.i+1));
const at=frame.effective_as_of;
const z={first_timestamp:frame.candles[0].opened_at,last_timestamp:frame.candles.at(-1).opened_at};
const zoneFrame={...frame,support_resistance_zones:[
  {...z,available_at:null},{...z,available_at:at},{...z,available_at:"2026-01-06T00:00:00.000001Z"}
]};
assert.equal(api.visibleZones(zoneFrame,z.first_timestamp,z.last_timestamp,"CAUSAL").length,1);
const warm=frame.indicator_series.points.find(bar=>bar.ema_20.status==="ready");
const late={...warm,available_at:"2026-01-06T00:00:00.000001Z"};
const lateFrame={...frame,indicator_series:{...frame.indicator_series,points:[late]}};
assert.deepEqual(Array.from(api.visibleReadings(lateFrame,[{opened_at:warm.opened_at}],"ema_20")),[null]);
assert.equal(JSON.stringify(causal.model),saved);
assert.equal(legacy.model.mode,"LEGACY");
assert.equal(legacy.model.chart.timeframe_data.length,1);
assert.equal(legacy.model.chart.forecast_scenarios.length,2);
assert.equal(legacy.model.chart.fibonacci_projections.length,2);
assert(api.framesFor({...causal.model,chart:null}).every(item=>item.frame===null));
console.log("PASS: beide JSON-Exporte bytegenau eingebettet; 4TF-Cutoff, Lücken, EMA-Warm-up, Forecast und Ansichts-Invarianz.");

if(process.env.A1_CHROMIUM&&process.env.A1_PLAYWRIGHT){
  const pkg=await import(pathToFileURL(resolve(process.env.A1_PLAYWRIGHT)).href);
  const chromium=pkg.chromium??pkg.default.chromium;
  const b=await chromium.launch({executablePath:process.env.A1_CHROMIUM,headless:true,
    args:["--disable-gpu","--disable-software-rasterizer","--disable-dev-shm-usage"]});
  try{
    const browser=await b.newContext({offline:true});
    const p=await browser.newPage();
    p.setDefaultTimeout(4500);
    const errors=[],network=[];
    p.on("pageerror",error=>errors.push(error.message));
    p.on("request",request=>{if(/^https?:/.test(request.url()))network.push(request.url());});
    const screens=join(root,"screens");await mkdir(screens,{recursive:true});
    await p.goto(pathToFileURL(first).href);
    assert.deepEqual(await p.locator("article").evaluateAll(els=>els.map(e=>e.dataset.tf)),["4h","1h","15m","5m"]);
    const raw=await p.locator("#raw").textContent();
    assert.equal(raw,causal.raw);
    assert.equal(await p.locator("[data-candle]").count(),120);
    assert((await p.locator("#forecast").textContent()).includes("Kein Forecast"));
    const firstTf=p.locator('article[data-tf="4h"]');
    await p.locator("#count").selectOption("15");
    const anchor=await firstTf.locator("[data-candle]").first().getAttribute("data-candle");
    await firstTf.getByRole("button",{name:"Ältere Kerzen 4h"}).click();
    assert.notEqual(await firstTf.locator("[data-candle]").first().getAttribute("data-candle"),anchor);
    await firstTf.getByRole("button",{name:"Chart 4h vergrößern"}).click();
    assert.equal(await p.locator("article").count(),1);
    await p.keyboard.press("Escape");assert.equal(await p.locator("article").count(),4);
    await p.locator("#ema").uncheck();assert.equal(await p.locator('[data-engine-layer="ema_20"]').count(),0);
    await p.locator("#ema").check();assert((await p.locator('[data-engine-layer="ema_20"]').count())>0);
    await p.locator("#osc").check();assert((await p.locator(".osc svg").count())===4);
    await p.locator("#osc").uncheck();
    await p.locator("#count").selectOption("30");
    for(const [width,height] of [[900,640],[1280,720],[1920,1080]]){
      await p.setViewportSize({width,height});
      const layout=await p.locator("#charts").evaluate(el=>{
        const entries=[...el.querySelectorAll("article")].map(x=>x.getBoundingClientRect().toJSON());
        return {entries,overflow:document.documentElement.scrollWidth>innerWidth};
      });
      const e=layout.entries;
      assert(!layout.overflow&&e.length===4&&e[0].y===e[1].y&&e[2].y===e[3].y&&e[2].y>e[0].y);
      assert(Math.abs(e[0].width-e[1].width)<1&&e[0].width>width*.44);
      assert.equal(await p.locator("#raw").textContent(),raw);
      await p.screenshot({path:join(screens,"A1_4TF_"+width+"x"+height+".png"),fullPage:true});
      console.log("PASS: 4TF-Browsergröße "+width+"×"+height+" ohne horizontalen Überlauf.");
    }
    await p.goto(pathToFileURL(second).href);
    assert.equal(await p.locator("article").count(),1);
    assert.equal(await p.locator("#raw").textContent(),legacy.raw);
    assert.equal(await p.locator(".scenario").count(),2);
    assert((await p.locator("#mode").textContent()).includes("LEGACY"));
    assert.deepEqual(network,[]);assert.deepEqual(errors,[]);
    await p.setViewportSize({width:1280,height:720});
    await p.screenshot({path:join(screens,"A1_FORECAST_1280x720.png"),fullPage:true});
    console.log("PASS: positiver LEGACY-Forecast; keine Netzabrufe oder Browserfehler.");
  }finally{await b.close();}
}else{
  console.log("Browserlauf nicht gestartet: A1_CHROMIUM/A1_PLAYWRIGHT fehlt.");
}
