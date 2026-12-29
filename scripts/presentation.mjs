// Run after scripts/build-pages.sh. Render the existing static dashboard offline.
import { chromium } from "@playwright/test";
import { existsSync } from "node:fs";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import assert from "node:assert/strict";

const out = resolve(process.argv[2] ?? "dist-presentation");
await mkdir(out, {recursive:true});
const evidence = await readFile("docs/EXPERIMENTS.md","utf8");
function rows(phase, count) {
  const section = evidence.split("## Correction Phase " + phase + " •")[1].split("\n## ")[0];
  const table = section.split("\n").filter(line=>line.startsWith("|")).slice(2)
    .map(line=>line.slice(1,-1).split("|").map(s=>s.trim()));
  assert.equal(table.length,count);
  return table;
}
const office = rows(5,9);
const forecast = rows(6,12).filter(row=>row[1]==="15");
const service = rows(9,5);
const frames = JSON.parse(await readFile("dist-pages/replay.json","utf8")).map(f=>{
  const cars = f.cars.map(({car,motion,id})=>{
    const t = motion ? (f.time_ms-motion.start_ms)/(motion.end_ms-motion.start_ms) : 0;
    assert(t>=0 && t<=1);
    const y = motion ? car.floor+(car.target-car.floor)*t : car.floor;
    return {id,y,state:car.state,n:car.occupancy};
  });
  return {ms:f.time_ms,cars,served:f.served,waiting:f.waiting};
});
assert.equal(frames.length,221);
assert.equal(frames[60].cars[0].n,3);
assert.equal(frames.at(-1).served,5);
const browser = await chromium.launch({
  executablePath:["/usr/bin/google-chrome","/usr/bin/chromium"].find(existsSync),
  args:["--enable-unsafe-swiftshader","--use-angle=swiftshader"]
});
try {
  const app=await browser.newPage({viewport:{width:1440,height:900}, reducedMotion:"reduce"});
  await app.route("**/*", route=>{
    const path = new URL(route.request().url()).pathname;
    if (!/^\/(assets\/[\w.-]+|replay.json)?$/.test(path)) return route.abort();
    return route.fulfill({path:"dist-pages"+(path==="/"?"/index.html":path)});
  });
  await app.goto("http://localhost/");
  await app.locator(".annotation.cab").nth(1).waitFor();
  await app.evaluate(()=>document.fonts.ready);
  await app.locator("canvas").waitFor();
  await app.waitForFunction(()=>{
    const labels=[...document.querySelectorAll(".annotation.cab")];
    return labels.length===2 && labels.every(el=>el.getBoundingClientRect().y>90) && Math.abs(labels[0].getBoundingClientRect().y-labels[1].getBoundingClientRect().y)>120;
  });
  const image = (await app.screenshot({type:"jpeg",quality:92})).toString("base64");
  await app.close();
  const template=await readFile("docs/presentation/deck.html","utf8");
  const html=template.replace("@@DATA@@",()=>JSON.stringify({frames,office,forecast,service}).replaceAll("<","\\u003c"))
    .replace("@@DASHBOARD@@",image);
  const file=out+"/FloorCast.html";
  await writeFile(file,html);
  const page=await browser.newPage({viewport:{width:1440,height:810}});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
  await page.setContent(await readFile(file,"utf8"));
  assert.deepEqual(errors,[]);
  const slides=page.locator("section");
  assert.equal(await slides.count(),12);
  for(let i=0;i<12;i++){
    const slide=slides.nth(i);
    assert(await slide.isVisible());
    const overflow=await slide.evaluate(el=>el.scrollWidth>el.clientWidth || el.scrollHeight>el.clientHeight ||
      el.querySelector("main").scrollHeight>el.querySelector("main").clientHeight+1);
    assert(!overflow,"Slide "+(i+1)+" overflows");
    if(i===5){
      await page.locator("#seek").press("End");
      assert.equal(await page.locator("#served").textContent(),"5");
      await page.locator("#seek").press("Home");
      assert.equal(await page.locator("#served").textContent(),"0");
      await page.locator("#play").click();
      await page.waitForFunction(()=>Number(document.querySelector("#seek").value)>0);
      await page.locator("#play").click();
      await page.locator("#pickup").click();
      assert.equal(await page.locator("#seek").inputValue(),"60");
    }
    if(i<11) await page.locator("#next").click();
  }
  await page.keyboard.press("ArrowLeft");
  assert(await slides.nth(10).isVisible());
  assert.deepEqual(errors,[]);
  await page.pdf({path:out+"/FloorCast.pdf",printBackground:true,preferCSSPageSize:true});
  console.log("12 slides, offline assets, layout, navigation and replay checks passed");
} finally {await browser.close()}
