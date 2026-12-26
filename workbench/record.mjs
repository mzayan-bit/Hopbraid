// Silent local walkthrough. Record a dedicated browser context and synthetic journal only.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {mkdir, mkdtemp, rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {chromium} from "playwright-core";

const output="../artifacts/walkthrough";
await mkdir(output,{recursive:true});
const take=await mkdtemp(join(output,"take-"));
const temp=await mkdtemp(join(tmpdir(),"hopbraid-capture-"));
const url="http://127.0.0.1:19485";
const service=spawn("../.venv/bin/python",["-I","../checks/studio_server.py","--journal",join(temp,"studio.sqlite")],{stdio:["ignore","pipe","inherit"]});
let browser;
try{
  const ready=await Promise.race([once(service.stdout,"data"),once(service,"exit").then(()=>{throw Error("Studio did not start");})]);
  assert.equal(ready[0].toString().trim(),url);
  browser=await chromium.launch({channel:"chrome",args:["--disable-background-networking","--disable-sync"]});
  const size={width:1440,height:960};
  const context=await browser.newContext({viewport:size,colorScheme:"dark",recordVideo:{dir:take,size}});
  const page=await context.newPage();
  const errors=[];
  page.on("pageerror",error=>errors.push(error.message));
  page.setDefaultTimeout(6000);
  await page.route("**/*",r=>new URL(r.request().url()).origin===url?r.continue():r.abort());
  const button=name=>page.getByRole("button",{name,exact:true});
  const pause=ms=>page.waitForTimeout(ms);
  async function show(locator,ms=1800){
    await locator.evaluate(el=>el.scrollIntoView({behavior:"smooth",block:"center"}));
    await pause(ms);
  }
  await page.goto(url);
  await page.getByLabel("Recorded decision path").waitFor();
  await pause(2400);
  await show(page.locator(".recordPath"));
  await page.getByRole("button",{name:/02 · Proposal/}).click();
  await pause(1400);
  await button("Pause after source").click();
  await button("Branch from checkpoint").waitFor();
  await show(page.locator(".dag"));
  await page.getByLabel("Planning").selectOption("incremental");
  await pause(1100);
  await button("Branch from checkpoint").click();
  await button("resolve.number → number").waitFor();
  await show(page.locator(".dag"),2400);
  await button("resolve.number → number").click();
  await pause(2100);
  const comparison=page.getByText("Compare read with development failure");
  await comparison.click();
  const records=page.locator(".lineage").filter({hasText:"Compare read with development failure"});
  const [bad,good]=(await records.locator("pre").allTextContents()).map(v=>JSON.parse(v));
  assert.deepEqual([bad.record.revision,good.record.revision],["archive-0","demo-r7"]);
  await show(records,3200);
  await button("Inspect selected event").click();
  await show(page.getByLabel("Event detail"),2000);
  await button("Retrieval").click();
  await show(page.getByLabel("Ranker comparison"));
  await page.getByLabel("Ranker comparison").getByRole("button",{name:/Producers/}).click();
  await show(page.locator(".split"),2000);
  await button("Research").click();
  await page.getByRole("heading",{name:"Research Laboratory"}).waitFor();
  await pause(2200);
  await page.getByRole("button",{name:/Clarification on ambiguous/}).click();
  await button("Disagreeing pairs").click();
  assert.equal(await page.locator(".results button").count(),2);
  await show(page.locator(".trial"),2400);
  await page.getByRole("button",{name:/Inspect paired attempt/}).click();
  await pause(2200);
  assert.deepEqual(errors,[]);
  const video=page.video();
  await context.close();
  console.log("Verified capture",await video.path());
}finally{
  await browser?.close();
  service.kill();
  await rm(temp,{recursive:true,force:true});
}
