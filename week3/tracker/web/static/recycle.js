"use strict";
// Choose items in the Recycle Bin, then restore them or delete them for good.
// Python does the work and checks every request.

(() => {
  const dialog = byId("bin-dialog");
  const confirmButton = byId("bin-confirm");
  const restoreButton = byId("bin-restore");
  const deleteButton = byId("bin-delete");
  const selectAll = byId("bin-all");
  const checks = [...document.querySelectorAll(".bin-check")];
  let waiting = null; // the permanent deletion awaiting confirmation
  let busy = false;

  const rowId = (element) => Number(element.closest("[data-bin-id]").dataset.binId);
  const selected = () => checks.filter((box) => box.checked).map(rowId);
  const describe = (element) => {
    const row = element.closest("[data-bin-id]");
    return `${row.querySelector(".bin-amount").textContent}, ${row.querySelector(".bin-description").textContent}`;
  };

  function update() {
    if (!selectAll) return;
    const count = selected().length;
    byId("bin-count").textContent = count ? `${count} selected` : "Nothing selected";
    restoreButton.disabled = deleteButton.disabled = busy || !count;
    selectAll.checked = count > 0 && count === checks.length;
    selectAll.indeterminate = count > 0 && count < checks.length;
  }

  async function send(method, address, body, errorLine) {
    if (busy) return;
    busy = true;
    update();
    confirmButton.disabled = true;
    errorLine.hidden = true;
    let problem = "The app did not answer. Check that it is still running, then try again.";
    try {
      const response = await fetch(address, {
        method,
        headers: {
          "Content-Type": "application/json",
          "X-Request-Token": document.querySelector('meta[name="request-token"]').content,
        },
        body: JSON.stringify(body),
      });
      const result = await response.json();
      if (response.ok) {
        remember("sessionStorage", "toast", result.message);
        window.location.reload();
        return;
      }
      problem = result.error;
    } catch (error) {
      // Keep the general message above.
    }
    errorLine.textContent = problem;
    errorLine.hidden = false;
    busy = false;
    confirmButton.disabled = false;
    update();
  }

  function ask(text, address, body) {
    waiting = { address, body };
    byId("bin-dialog-text").textContent = text;
    byId("bin-dialog-error").hidden = true;
    dialog.showModal();
    byId("bin-cancel").focus();
  }

  const restore = (ids) => send("POST", "/api/recycle/restore", { ids }, byId("bin-error"));

  selectAll?.addEventListener("change", () => {
    checks.forEach((box) => { box.checked = selectAll.checked; });
    update();
  });
  checks.forEach((box) => box.addEventListener("change", update));
  restoreButton?.addEventListener("click", () => restore(selected()));
  deleteButton?.addEventListener("click", () => {
    const ids = selected();
    ask(`${ids.length} selected ${ids.length === 1 ? "expense" : "expenses"} will be permanently deleted.`,
      "/api/recycle", { ids, confirm: true });
  });
  document.querySelectorAll("[data-restore]").forEach((button) =>
    button.addEventListener("click", () => restore([rowId(button)])));
  document.querySelectorAll("[data-forever]").forEach((button) =>
    button.addEventListener("click", () => ask(
      `This expense will be permanently deleted: ${describe(button)}.`,
      "/api/recycle", { ids: [rowId(button)], confirm: true })));
  byId("bin-empty")?.addEventListener("click", (event) => ask(
    `Everything in the Recycle Bin will be permanently deleted (${document.querySelector(".match-summary").textContent.replace(/\s+/g, " ").trim()}).`,
    "/api/recycle/all", { newest: Number(event.target.dataset.newest), confirm: true }));

  byId("bin-cancel").addEventListener("click", () => dialog.close());
  confirmButton.addEventListener("click", () =>
    send("DELETE", waiting.address, waiting.body, byId("bin-dialog-error")));
  update();
})();
