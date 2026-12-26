import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright-core";

const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-background-networking", "--disable-sync"],
});
const catalog = JSON.parse(await readFile("src/catalog.generated.json", "utf8"));
const pilot = JSON.parse(await readFile("../research/transfer/pilot.json","utf8"));
const errors = [];
try {
  for (const width of [390, 768, 1440]) {
    for (const colorScheme of ["dark", "light"]) {
      const page = await browser.newPage({ viewport: { width, height: 900 }, colorScheme });
      page.on("pageerror", error => errors.push(error.message));
      await page.route("**/*", async route => {
        const url = new URL(route.request().url());
        if (url.origin !== "https://hopbraid.invalid") {
          errors.push("external resource");
          return route.abort();
        }
        return route.fulfill({path: "dist" + (url.pathname === "/" ? "/index.html" : url.pathname)});
      });
      await page.goto("https://hopbraid.invalid");
      await page.getByRole("button").first().waitFor({timeout: 5000});
      page.setDefaultTimeout(3500);
      const fit = async () => assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await fit();
      assert.match(await page.locator(".proof").innerText(), /archive-0/);
      const path=page.getByLabel("Recorded decision path");
      await path.getByRole("button",{name:/Proposal/}).click();
      assert.match(await page.locator(".proof").innerText(),/"number": 46/);
      await path.getByRole("button",{name:/Issue read/}).click();
      assert.match(await page.locator(".timeline [aria-pressed=true]").innerText(),/read/);
      await page.getByRole("button",{name:"Research", exact:true}).click();
      await page.getByRole("heading",{name:"Research Laboratory"}).waitFor();
      assert.equal(await page.locator(".results button").count(),96);
      await page.getByRole("button",{name:"Disagreeing pairs"}).click();
      await page.getByText(/No observed disagreement/).waitFor();
      await page.getByRole("button",{name:/Clarification on ambiguous/}).click();
      await page.getByRole("button",{name:"Disagreeing pairs"}).click();
      assert.equal(await page.locator(".results button").count(),2);
      await fit();
      await page.getByRole("button",{name:/Study exceptions/}).click();
      const exceptions=page.getByRole("region",{name:"Study exceptions"});
      assert.equal(await exceptions.getByRole("button").count(),13);
      await exceptions.getByRole("button",{name:/#119 /}).click();
      await page.getByRole("heading",{name:/Attempt #119 · interrupted/}).waitFor();
      assert.equal(await page.locator(".trial:focus").count(),1);
      await page.getByRole("button",{name:/Inspect paired attempt #120/}).click();
      await page.getByRole("heading",{name:/Attempt #120 · Clarified/}).waitFor();
      await page.getByLabel("Study subset").selectOption("calendar");
      await page.getByRole("button",{name:/Wrong access reduction/}).click();
      assert.equal(await page.locator(".results button").count(),96);
      await page.locator(".results button").last().click();
      const detail=JSON.parse(await page.locator(".trial pre").textContent());
      assert.deepEqual(detail,pilot.trials[detail.id-1]);
      await page.locator(".trial summary").click();
      await page.getByRole("button",{name:/Inspect paired attempt/}).click();
      const mate=JSON.parse(await page.locator(".trial pre").textContent());
      assert.equal(mate.cluster,detail.cluster);
      assert.equal(mate.repeat,detail.repeat);
      assert.equal(mate.variant,detail.variant);
      assert.notEqual(mate.arm,detail.arm);
      await fit();
      await page.getByLabel("Study subset").selectOption("all");
      await page.getByRole("button",{name:/Solvable completion/}).click();
      await page.getByRole("button",{name:"Failures only"}).click();
      assert.equal(await page.locator(".results button").count(),pilot.trials.filter(r=>r.variant!=="D"&&!r.verified).length);
      await fit();
      await page.getByRole("button",{name:"Capabilities", exact:true}).click();
      await fit();
      assert.match(await page.getByRole("status").innerText(), /Missing prerequisite/);
      await page.getByLabel("Retrieval").selectOption("Producers");
      assert.match(await page.getByRole("status").innerText(), /reachable/);
      await page.getByText("Pin to compare").click();
      await page.getByLabel("Filter registry").fill("link_issue");
      assert.deepEqual(await page.locator(".pair h3").allTextContents(), ["read_issue","link_issue"]);
      await page.locator(".pair summary").first().click();
      await fit();
      await page.getByLabel("Filter registry").fill("unknown-tool");
      assert.match(await page.getByRole("status").innerText(), /No matching/);
      await page.getByLabel("Filter registry").fill("");
      await page.getByLabel("Cutoff").selectOption("10");
      await page.getByLabel("Investigation").selectOption("7");
      await page.getByLabel("Retrieval").selectOption("Dense");
      assert.equal(await page.locator(".results button").count(), 48);
      await fit();
      await page.getByRole("button",{name:"Retrieval",exact:true}).click();
      await page.getByLabel("Ranker comparison").getByRole("button",{name:/Producers/}).click();
      assert.equal(await page.getByRole("combobox",{name:"Retrieval",exact:true}).inputValue(),"Producers");
      await fit();
      await page.getByRole("button",{name:"Contracts",exact:true}).click();
      await page.getByRole("button",{name:"Contracts",exact:true}).focus();
      for (const [name, schema] of Object.entries(catalog)) {
        await page.keyboard.press("Tab");
        assert.equal(await page.locator(":focus").innerText(), name);
        await page.keyboard.press("Enter");
        await page.getByRole("heading", {name, exact:true}).waitFor({timeout: 3000});
        assert.equal(await page.locator("tbody tr").count(), Object.keys(schema.properties).length);
        assert.deepEqual(JSON.parse(await page.locator("pre").textContent()),schema);
        await page.locator("details").evaluate(el => el.open=true);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      }
      console.log(width, colorScheme, "verified");
      await page.close();
    }
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
