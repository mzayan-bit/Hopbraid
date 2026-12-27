import {mkdtemp,rm,readFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { chromium } from "playwright-core";

const dir=await mkdtemp(join(tmpdir(),"hopbraid-studio-"));
const server = spawn("../.venv/bin/python", ["-I","../checks/studio_server.py","--journal",join(dir,"browser.sqlite")], {
  stdio:["ignore","pipe","inherit"]
});
const url="http://127.0.0.1:19485";
let browser;
try {
  const ready=await Promise.race([
    once(server.stdout,"data"),
    once(server,"exit").then(()=>{throw Error("Studio startup failed");})
  ]);
  assert.equal(ready[0].toString().trim(),url);
  assert.equal((await fetch(url+"/api/studio",{method:"POST"})).status,403);
  assert.equal((await fetch(url+"/api/studio",{method:"POST",headers:{"X-Hopbraid":"studio",Origin:"https://example.invalid"}})).status,403);
  browser=await chromium.launch({channel:"chrome",args:["--disable-background-networking","--disable-sync"]});
  const errors=[];
  for (const width of [390,768,1440]) {
    for (const colorScheme of ["light","dark"]) {
      const page=await browser.newPage({viewport:{width,height:980},colorScheme});
      page.setDefaultTimeout(4000);
      page.on("pageerror",e=>errors.push(e.message));
      await page.route("**/*",route=>new URL(route.request().url()).origin===url?route.continue():route.abort());
      await page.goto(url);
      const button=name=>page.getByRole("button",{name,exact:true});
      const fit=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await button("Command palette").waitFor();
      await page.keyboard.press("Control+k");
      await page.getByRole("searchbox").fill("config");
      await page.keyboard.press("Enter");
      if(width===390 && colorScheme==="light"){
        const received=page.waitForEvent("download");
        await page.getByRole("link",{name:"Download runtime dependency notices"}).click();
        const file=await received;
        const text=await readFile(await file.path(),"utf8");
        assert.equal(text,await readFile("dist/notices.txt","utf8"));
        assert.match(text,/Browser \/ scheduler /);
        assert.match(text,/Python \/ pydantic /);
      }
      await page.getByLabel("Calls per run").fill("11");
      await fit();
      await button("Save and open Studio").click();
      await page.reload();
      assert.equal(await page.getByLabel("Call limit").inputValue(),"11");
      if(width===390 && colorScheme==="light"){
        await button("Overview").click();
        await page.getByText(/No matching runs/).waitFor();
        await button("Studio").click();
      }
      await button("Research").click();
      if(width===390 && colorScheme==="light"){
        const ready=page.waitForEvent("download");
        await page.getByRole("link",{name:"Download reproduction kit"}).click();
        const kit=await ready;
        assert.equal(kit.suggestedFilename(),"hopbraid-pilot.zip");
        assert.deepEqual(await readFile(await kit.path()),await readFile("dist/hopbraid-pilot.zip"));
      }
      await button("Open recorded failure in Studio").click();
      assert.match(await page.locator(".proof").innerText(),/archive-0/);
      const compare=page.locator(".managed > summary");
      await compare.click();
      await page.getByText("step-3 · get_issue").click();
      assert.match(await page.locator(".managed pre").last().innerText(),/step-2.iid/);
      const hash=await page.locator(".managed code").first().innerText();
      await button("MCP → Python mirror").click();
      await page.getByText("Global ID 46 · demo-r7 · 2 reads").waitFor();
      assert.equal(await page.locator(".managed code").first().innerText(),hash);
      await fit();
      await compare.click();
      await page.getByLabel("Investigation goal").fill("deployment owner");
      await button("Run control").click();
      await button("resolve.number → number").waitFor();
      await page.locator(".wires path").first().waitFor({state:"attached"});
      await fit();
      await button("resolve.number → number").click();
      assert.deepEqual(await page.locator(".binding pre").allTextContents().then(values=>values.map(v=>JSON.parse(v))),[5,{number:5}]);
      assert.match(await page.locator(".timeline [aria-pressed=true]").innerText(),/resolve/);
      await page.locator('[data-step="remote"]').click();
      assert.match(await page.locator(".proof").innerText(),/policy denied/);
      assert.equal(await page.locator('[data-step="summary"]').getAttribute("data-state"),"blocked");
      const digest=async()=>JSON.parse(await page.locator(".proof details pre").textContent()).run_id;
      const run=await digest();
      await button("Inspect selected event").click();
      await page.getByRole("heading",{name:"remote · observed"}).waitFor();
      assert.match(await page.getByLabel("Event detail").innerText(),/policy denied/);
      await fit();
      await button("Locate in Studio").click();
      await page.getByText(/Historical replay/).waitFor();
      assert.match(await page.locator(".proof").innerText(),/policy denied/);
      assert.equal(await digest(),run);
      await button("Overview").click();
      await page.locator(".runIndex button").first().waitFor();
      await fit();
      await page.route("**/api/studio",route=>route.abort(),{times:1});
      await button("Refresh journal").click();
      await page.getByText("Disconnected",{exact:true}).waitFor();
      await button("Follow every 4 s").click();
      await page.getByText("Connected",{exact:true}).waitFor();
      await page.locator(".runIndex button").first().click();
      await button("Locate in Studio").click();
      await page.getByText(/Historical replay/).waitFor();
      assert.equal(await digest(),run);
      await button("Replay journal").click();
      await page.getByText(/Historical replay/).waitFor();
      assert.equal(await digest(),run);
      await page.getByLabel("Fixture").selectOption("D");
      await button("Run control").click();
      await page.locator('[data-step="resolve"][data-state="unresolved"]').waitFor();
      assert.equal(await page.locator('[data-step="read"]').getAttribute("data-state"),"blocked");
      assert.equal(await page.locator('[data-step="logs"]').getAttribute("data-state"),"completed");
      await fit();
      await page.reload();
      await button("Open waiting run").click();
      await page.getByLabel("Confirmed local issue number").fill("5");
      await button("Submit answer").click();
      await page.getByText(/Assisted result/).waitFor();
      await fit();
      await page.getByLabel("Fixture").selectOption("D");
      await page.getByLabel("Handling").selectOption("proposal");
      await button("Run control").click();
      await page.getByText(/Proposal only · Which local/).waitFor();
      assert.equal(await button("Submit answer").count(),0);
      await fit();
      await page.getByLabel("Handling").selectOption("pause");
      await page.getByLabel("Fixture").selectOption("C");
      await button("Pause after source").click();
      await button("Branch from checkpoint").waitFor();
      await page.getByLabel("Planning").selectOption("incremental");
      await button("Branch from checkpoint").click();
      await button("resolve.number → number").waitFor();
      const comparison=page.locator("details").filter({hasText:"Compare read with development failure"});
      await comparison.locator("summary").click();
      const [bad,good]=(await comparison.locator("pre").allTextContents()).map(v=>JSON.parse(v));
      assert.deepEqual([bad.arguments.number,bad.record.revision,good.arguments.number,good.record.revision],[46,"archive-0",5,"demo-r7"]);
      assert.notDeepEqual(bad.evidence,good.evidence);
      if(width===1440){
        const slider=page.getByRole("slider");
        await slider.press("End");
        assert.equal(await slider.inputValue(),"54");
      }
      await fit();
      await page.getByText("Plan changes").click();
      assert.match(await page.locator(".studio details").filter({hasText:"Plan changes"}).innerText(),/Reused logs, source/);
      await page.getByText("Compare source and current run").click();
      await page.locator(".lineage button").filter({hasText:"read · absent"}).first().click();
      assert.match(await page.locator(".lineage pre").last().innerText(),/team-2/);
      await fit();
      await button("Run fresh").click();
      // The prior branch stays visible while Studio loads the new run and its source.
      const freshComparison=page.locator("details.lineage").filter({hasText:"Fresh execution · source history digest"});
      await freshComparison.getByText("Compare source and current run",{exact:true}).click();
      await page.getByText(/Fresh execution · source history digest/).waitFor();
      await button("Recent runs").click();
      await page.locator(".recentRuns button").first().click();
      await page.getByText(/Historical replay/).waitFor();
      await fit();
      await fit();
      if(width===390 && colorScheme==="light"){
        await button("Prepare or inspect local follow-up").click();
        await button("Approve").click();
        await button("Execute local follow-up").waitFor();
        await page.reload();
        await button("Recent runs").click();
        await page.locator(".recentRuns button").first().click();
        await button("Prepare or inspect local follow-up").click();
        await button("Execute local follow-up").click();
        await page.getByText("Local follow-up · confirmed").waitFor();
        await page.getByText("Decision and receipt history").click();
        assert.match(await page.locator(".followup details pre").innerText(),/local-1/);
        await fit();
      }
      await page.close();
      console.log(width,colorScheme,"Studio passed");
    }
  }
  assert.deepEqual(errors,[]);
} finally {
  server.kill();
  await rm(dir,{recursive:true,force:true});
  await browser?.close();
}
