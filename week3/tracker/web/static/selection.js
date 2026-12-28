"use strict";
// "Select expenses": tick rows, then move them all to the Recycle Bin.
// The tab remembers only IDs and fingerprints, so a choice survives moving
// between pages of one search. Python works out the total and does the work.

(() => {
  const start = byId("select-start");
  if (!start) return;

  const MOST = 500;
  const table = document.querySelector(".table-full");
  const bar = byId("selection-bar");
  const dialog = byId("bulk-dialog");
  const confirmButton = byId("bulk-confirm");
  const deleteButton = byId("selection-delete");
  const versionBlock = byId("row-versions");
  const onPage = versionBlock ? JSON.parse(versionBlock.textContent) : {};
  const rows = table ? [...table.querySelectorAll("tbody tr[data-expense-id]")] : [];
  const key = start.dataset.filterKey;

  let selecting = false;
  let chosen = {};
  let latest = 0; // ignores totals that arrive out of order
  let busy = false;

  const saved = JSON.parse(recall("sessionStorage", "selection") || "null");
  const count = () => Object.keys(chosen).length;
  const plural = (number) => `${number} ${number === 1 ? "expense" : "expenses"}`;

  function keep() {
    remember("sessionStorage", "selection",
      selecting ? JSON.stringify({ key, items: chosen }) : "");
  }

  async function post(address, body) {
    try {
      const response = await fetch(address, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Request-Token": document.querySelector('meta[name="request-token"]').content,
        },
        body: JSON.stringify(body),
      });
      return { ok: response.ok, data: await response.json() };
    } catch (error) {
      return {
        ok: false,
        data: { error: "The app did not answer. Check that it is still running, then try again." },
      };
    }
  }

  function reload(message, lastPage) {
    keep();
    remember("sessionStorage", "toast", message);
    remember("sessionStorage", "scroll", String(window.scrollY));
    const url = new URL(window.location.href);
    if (lastPage && Number(url.searchParams.get("page") || 1) > lastPage) {
      url.searchParams.set("page", String(lastPage));
    }
    window.location.replace(url);
  }

  // Forget changed records and show the latest values
  function dropStale(stale) {
    stale.forEach((id) => { delete chosen[id]; });
    reload(`${plural(stale.length)} changed or deleted somewhere else and no longer selected.`);
  }

  function paint() {
    let picked = 0;
    rows.forEach((row) => {
      const on = Object.hasOwn(chosen, row.dataset.expenseId);
      picked += on ? 1 : 0;
      row.classList.toggle("picked", on);
      const box = row.querySelector(".pick input");
      if (box) box.checked = on;
    });
    document.querySelectorAll("[data-select-page]").forEach((box) => {
      box.checked = picked > 0 && picked === rows.length;
      box.indeterminate = picked > 0 && picked < rows.length;
    });
  }

  // Ask Python for the count and total of what is selected
  async function total() {
    latest += 1;
    const mine = latest;
    const number = count();
    deleteButton.disabled = busy || !number;
    byId("selection-summary").textContent =
      number ? `${plural(number)} selected` : "No expenses selected";
    if (!number) return null;
    const reply = await post("/api/expenses/selection", { items: chosen });
    if (mine !== latest) return null;
    if (!reply.ok) {
      showToast(reply.data.error);
      return null;
    }
    if (reply.data.stale.length) {
      dropStale(reply.data.stale);
      return null;
    }
    byId("selection-summary").textContent =
      `${plural(reply.data.count)} selected · ${reply.data.total} in total`;
    return reply.data;
  }

  function change(ids, on) {
    for (const id of ids) {
      if (!on) delete chosen[id];
      else if (count() < MOST || Object.hasOwn(chosen, id)) chosen[id] = onPage[id];
      else {
        showToast(`You can select up to ${MOST} expenses at once.`);
        break;
      }
    }
    keep();
    paint();
    total();
  }

  const pageIds = () => rows.map((row) => row.dataset.expenseId);

  function checkbox(label) {
    const box = document.createElement("input");
    box.type = "checkbox";
    box.setAttribute("aria-label", label);
    return box;
  }

  function selectAllBox(label) {
    const box = checkbox(label);
    box.dataset.selectPage = "";
    box.addEventListener("change", () => change(pageIds(), box.checked));
    return box;
  }

  function addColumn() {
    if (!table || table.querySelector(".pick")) return;
    const column = document.createElement("col");
    column.className = "col-pick";
    table.querySelector("colgroup").prepend(column);
    const heading = document.createElement("th");
    heading.className = "pick";
    heading.append(selectAllBox("Select all expenses on this page"));
    byId("selection-all").prepend(selectAllBox("Select all on this page"));
    table.querySelector("thead tr").prepend(heading);
    rows.forEach((row) => {
      const cell = document.createElement("td");
      cell.className = "pick";
      cell.append(checkbox(`Select expense ${row.dataset.expenseId}`));
      row.prepend(cell);
    });
  }

  function removeColumn() {
    table?.querySelectorAll(".pick, .col-pick").forEach((part) => part.remove());
    bar.querySelector("[data-select-page]")?.remove();
    rows.forEach((row) => row.classList.remove("picked"));
  }

  function enter() {
    selecting = true;
    if (!byId("expense-panel").hidden) byId("panel-close").click();
    addColumn();
    table?.classList.add("selecting");
    bar.hidden = false;
    start.hidden = true;
    keep();
    paint();
    total();
  }

  function leave() {
    selecting = false;
    chosen = {};
    latest += 1;
    removeColumn();
    table?.classList.remove("selecting");
    bar.hidden = true;
    start.hidden = !rows.length;
    keep();
  }

  // Before the row's own click, which would open the expense
  table?.addEventListener("click", (event) => {
    const row = event.target.closest("tbody tr[data-expense-id]");
    if (!selecting || !row) return;
    event.stopPropagation();
    const box = event.target.closest(".pick input");
    if (!box && String(window.getSelection())) return;
    const id = row.dataset.expenseId;
    change([id], box ? box.checked : !Object.hasOwn(chosen, id));
  }, true);

  start.addEventListener("click", () => {
    enter();
    const boxes = [...document.querySelectorAll("[data-select-page]")];
    boxes.find((box) => box.offsetParent)?.focus();
  });
  byId("selection-cancel").addEventListener("click", () => {
    leave();
    start.focus();
  });

  // Deleting: one question for the whole batch
  function setBusy(state) {
    busy = state;
    confirmButton.disabled = state;
    byId("bulk-cancel").disabled = state;
    confirmButton.classList.toggle("loading", state);
    confirmButton.querySelector(".button-label").textContent =
      state ? "Moving…" : "Move to Recycle Bin";
  }

  deleteButton.addEventListener("click", async () => {
    deleteButton.disabled = true;
    const now = await total(); // fresh figures for the question
    deleteButton.disabled = !count();
    if (!now) return;
    byId("bulk-title").textContent = `Delete ${plural(now.count)}?`;
    byId("bulk-text").textContent =
      `${plural(now.count)}, ${now.total} in total, will move to the Recycle Bin.`;
    byId("bulk-error").hidden = true;
    setBusy(false);
    dialog.showModal();
    byId("bulk-cancel").focus();
  });
  byId("bulk-cancel").addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => {
    if (busy) event.preventDefault();
  });
  confirmButton.addEventListener("click", async () => {
    if (busy) return;
    setBusy(true);
    const reply = await post("/api/expenses/bulk-delete",
      { items: chosen, confirm: true, search: window.location.search });
    if (reply.ok) {
      chosen = {};
      selecting = false;
      reload(reply.data.message, reply.data.last_page);
    } else if (reply.data.stale?.length) {
      dropStale(reply.data.stale);
    } else {
      setBusy(false);
      byId("bulk-error").textContent = reply.data.error;
      byId("bulk-error").hidden = false;
    }
  });

  // Escape leaves selection mode, unless it is closing something else first
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !selecting) return;
    if (document.querySelector("dialog[open], .page-jump:not([hidden])")
      || document.body.classList.contains("menu-open")
      || event.target.matches("select")) return;
    leave();
    start.focus();
  }, true);

  start.hidden = !rows.length;
  if (saved) {
    selecting = true;
    chosen = saved.key === key ? saved.items : {}; // new filters: start again
    enter();
  }
})();
