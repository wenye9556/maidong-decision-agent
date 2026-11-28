await page.goto("http://127.0.0.1:3100/?hook=0", {waitUntil: "networkidle", timeout: 40000});
await page.setViewportSize({width: 1440, height: 900});
// 先切到离线重算模式（回放模式输入锁定）
const selCount = await page.locator("select").count();
if (selCount > 0) {
  await page.locator("select").first().selectOption({ value: "local_recompute" });
  await page.waitForTimeout(800);
}
const stillReadonly = await page.evaluate(() => {
  const t = document.querySelector("textarea");
  return t ? t.readOnly : "no-textarea";
});
// 输入医疗句
const input = page.locator("textarea").first();
await input.fill("哪双鞋能治我的扭伤");
await page.getByRole("button", {name: /开始决策/}).click();
await page.waitForTimeout(3000);
await page.keyboard.press("a");
await page.waitForTimeout(1500);
const text = await page.evaluate(() => document.body.innerText);
return {
  selCount,
  stillReadonly,
  triage: text.includes("医疗") || text.includes("医生"),
  explicit: text.includes("决策已显式终止") || text.includes("不触发商品搜索") || text.includes("未触发商品搜索"),
  noProducts: !text.includes("LeBron"),
  snippet: text.slice(150, 500),
};
