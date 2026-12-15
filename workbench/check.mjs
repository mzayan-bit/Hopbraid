import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright-core";

const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-background-networking", "--disable-sync"],
});
const catalog = JSON.parse(await readFile("src/catalog.generated.json", "utf8"));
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
