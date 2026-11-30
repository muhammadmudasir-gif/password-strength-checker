const fs = require("fs"), path = require("path");
module.exports = async ({ $, $$, click, type, test, assert, window }) => {
  const set = (v) => type($("#pw"), v);
  await test("starts empty with a prompt and no stats", async () => {
    assert.strictEqual($("#label").textContent, "Enter a password");
    assert.ok($("#stats").hidden);
  });
  await test("password field is masked by default, no autocomplete", async () => {
    assert.strictEqual($("#pw").type, "password");
    assert.strictEqual($("#pw").getAttribute("autocomplete"), "off");
  });
  await test("common password -> Very weak, issue shown, 1 bar", async () => {
    set("Password1!");
    assert.strictEqual($("#label").textContent, "Very weak");
    assert.ok($("#issues").textContent.includes("common password"));
    assert.ok(!$("#issuesBox").hidden);
  });
  await test("strong random -> Very strong, no issues box, all 5 bars", async () => {
    set("Xk9#mQ2$vL7!pR4z");
    assert.strictEqual($("#label").textContent, "Very strong");
    assert.ok($("#issuesBox").hidden);
    assert.ok([...$("#bar").children].every((b) => b.style.background !== ""));
  });
  await test("stats show length, bits and crack time", async () => {
    set("Tr0ub4dor&3");
    assert.strictEqual($("#len").textContent, "11");
    assert.ok($("#bits").textContent.endsWith("bits"));
    assert.ok($("#time").textContent.length > 0);
  });
  await test("clearing the field resets everything", async () => {
    set("hello123"); set("");
    assert.strictEqual($("#label").textContent, "Enter a password");
    assert.ok($("#stats").hidden && $("#issuesBox").hidden && $("#tipsBox").hidden);
  });
  await test("show/hide toggle works and updates aria-pressed", async () => {
    click($("#toggle"));
    assert.strictEqual($("#pw").type, "text");
    assert.strictEqual($("#toggle").getAttribute("aria-pressed"), "true");
    click($("#toggle"));
    assert.strictEqual($("#pw").type, "password");
  });
  await test("example buttons fill the field and score it", async () => {
    const btn = $$("#try button").find((b) => b.textContent === "Summer2024!");
    click(btn);
    assert.strictEqual($("#pw").value, "Summer2024!");
    assert.ok(["Weak", "Fair"].includes($("#label").textContent));
  });
  await test("6 example buttons present", async () => assert.strictEqual($$("#try button").length, 6));
  await test("unicode and emoji do not crash", async () => {
    set("pässwörd🔥🔥🔥密码");
    assert.ok($("#label").textContent.length > 0);
  });
  await test("very long input handled quickly", async () => {
    const t = Date.now(); set("aB3$".repeat(5000));
    assert.ok(Date.now() - t < 2000);
    assert.strictEqual($("#len").textContent, "20000");
  });
  await test("HTML in password is rendered as text, never as markup", async () => {
    set("<img src=x onerror=alert(1)>");
    assert.strictEqual($$("#issues img, #tips img, #label img").length, 0);
  });
  await test("page never transmits or persists the password", async () => {
    set("SuperSecret-Check-123");
    const html = fs.readFileSync(path.join(__dirname, "..", "docs", "index.html"), "utf8") + fs.readFileSync(path.join(__dirname, "..", "docs", "pwcheck.js"), "utf8");
    assert.ok(!/fetch\s*\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|document\.cookie/.test(html), "found a network/storage API");
  });
  await test("JS port matches Python reference on 629 golden cases", async () => {
    const golden = JSON.parse(fs.readFileSync(path.join(__dirname, "golden.json"), "utf8"));
    let bad = [];
    for (const { pw, r } of golden) {
      const j = window.PwCheck.check(pw);
      for (const k of ["score", "label", "crack_time", "length", "entropy_bits"]) if (j[k] !== r[k]) bad.push(pw.slice(0, 20) + " " + k);
      if (JSON.stringify(j.issues) !== JSON.stringify(r.issues)) bad.push(pw.slice(0, 20) + " issues");
    }
    assert.strictEqual(bad.length, 0, bad.slice(0, 5).join("; "));
  });
};
