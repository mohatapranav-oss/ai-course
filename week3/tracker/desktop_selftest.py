"""`--self-test`: exercise the app inside its own window and write a report.

Runs only with EXPENSE_TRACKER_DATA set, on demonstration data. It adds,
edits, deletes and restores its own expenses, so use a temporary folder.
"""

import json
import time
from pathlib import Path

SCRIPT = r"""
(async () => {
  const report = {};
  try {
    const token = document.querySelector('meta[name="request-token"]').content;
    const send = async (method, address, body) => {
      const reply = await fetch(address, {method,
        headers: {"Content-Type": "application/json", "X-Request-Token": token},
        body: JSON.stringify(body)});
      return {status: reply.status, data: await reply.json()};
    };
    const page = async (address) => {
      const reply = await fetch(address);
      return {status: reply.status,
              body: new DOMParser().parseFromString(await reply.text(), "text/html")};
    };
    await document.fonts.ready;
    report.fonts = [...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family);
    report.chart = Boolean(window.Chart && window.Chart.getChart(document.querySelector("canvas")));
    report.outsideResources = performance.getEntriesByType("resource")
      .map((e) => e.name).filter((n) => !n.startsWith(location.origin));
    report.themeAtStart = document.documentElement.dataset.theme;
    report.width = window.innerWidth;
    report.pages = {};
    for (const address of ["/", "/expenses", "/budgets", "/recycle-bin", "/settings"])
      report.pages[address] = (await page(address)).status;

    const today = (await (await fetch("/api/today")).json()).today;
    report.today = today;
    const found = async () => (await page("/expenses?q=selftest-marker")).body
      .querySelectorAll("tbody tr[data-expense-id]").length;
    report.markersFromEarlierRuns = await found();

    const category = document.querySelector("#expense-category").options[1].value;
    const add = async (note) => (await send("POST", "/api/expenses", {date: today, category,
      amount: "1.23", description: note, submission_id: crypto.randomUUID()})).data.id;
    const id = await add("selftest-temp");
    let seen = (await (await fetch(`/api/expenses/${id}`)).json()).seen;
    report.edit = (await send("PUT", `/api/expenses/${id}`, {date: today, category,
      amount: "2.34", description: "selftest-temp", seen})).status;
    seen = (await (await fetch(`/api/expenses/${id}`)).json()).seen;
    report.delete = (await send("DELETE", `/api/expenses/${id}`, {seen, confirm: true})).status;
    const bin = (await page("/recycle-bin")).body.querySelector("[data-bin-id]");
    report.restore = (await send("POST", "/api/recycle/restore",
      {ids: [Number(bin.dataset.binId)]})).status;
    const versions = JSON.parse((await page("/expenses?q=selftest-temp")).body
      .getElementById("row-versions").textContent);
    report.bulkDelete = (await send("POST", "/api/expenses/bulk-delete",
      {items: versions, confirm: true})).status;
    const button = (await page("/budgets")).body.querySelector("[data-set-budget]");
    report.budget = (await send("PUT", `/api/budgets/${button.dataset.week}`,
      {amount: "250", seen: button.dataset.seen ? Number(button.dataset.seen) : null})).status;
    report.timezone = (await send("PUT", "/api/settings/timezone",
      {timezone: "auto"})).status;
    await add("selftest-marker");
    report.markersNow = await found();
    document.getElementById("theme-button").click(); // the next run should start with it
    report.themeSet = document.documentElement.dataset.theme;
    await new Promise((done) => setTimeout(done, 500));
  } catch (error) {
    report.error = String(error);
  }
  window.selfTestReport = JSON.stringify(report);
})();
"""


def runner(report: Path):
    def run(window) -> None:
        result = None
        for _ in range(60):
            time.sleep(0.5)
            if window.run_js("location.pathname === '/' && document.readyState === 'complete'"):
                break
        window.run_js(SCRIPT)
        for _ in range(120):
            time.sleep(0.5)
            result = window.run_js("window.selfTestReport || null")
            if result:
                break
        report.write_text(result or json.dumps({"error": "no result"}), encoding="utf-8")
        window.destroy()

    return run
