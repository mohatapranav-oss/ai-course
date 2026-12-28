"use strict";
// Setting and copying weekly budgets. Python checks every amount.

(() => {
  const budgetDialog = byId("budget-dialog");
  if (!budgetDialog) return;
  const copyDialog = byId("copy-dialog");
  const input = byId("budget-amount");
  const saveButton = byId("budget-save");
  const copyButton = byId("copy-confirm");
  let chosen = null; // the button that opened a dialog
  let busy = false;

  async function send(method, address, body) {
    try {
      const response = await fetch(address, {
        method,
        headers: {
          "Content-Type": "application/json",
          "X-Request-Token": document.querySelector('meta[name="request-token"]').content,
        },
        body: JSON.stringify(body),
      });
      return { ok: response.ok, data: await response.json() };
    } catch (error) {
      return { ok: false, data: { error: "The app did not answer. Check that it is still running, then try again." } };
    }
  }

  function refresh(message) {
    remember("sessionStorage", "toast", message);
    remember("sessionStorage", "scroll", String(window.scrollY));
    window.location.reload();
  }

  function setBusy(button, state) {
    busy = state;
    button.disabled = state;
    button.classList.toggle("loading", state);
  }

  function showError(line, message) {
    line.textContent = message;
    line.hidden = false;
  }

  document.querySelectorAll("[data-set-budget]").forEach((button) => {
    button.addEventListener("click", () => {
      chosen = button;
      byId("budget-title").textContent = button.textContent;
      byId("budget-week").textContent = `Week of ${button.dataset.weekLabel}`;
      input.value = button.dataset.amount;
      input.removeAttribute("aria-invalid");
      byId("budget-error").hidden = true;
      budgetDialog.showModal();
      input.focus();
      input.select();
    });
  });

  byId("budget-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy) return;
    byId("budget-error").hidden = true;
    input.removeAttribute("aria-invalid");
    setBusy(saveButton, true);
    const { week, seen } = chosen.dataset;
    const reply = await send("PUT", `/api/budgets/${week}`, {
      amount: input.value,
      seen: seen === "" ? null : Number(seen),
    });
    if (reply.ok) return refresh(reply.data.message);
    setBusy(saveButton, false);
    showError(byId("budget-error"), reply.data.errors ? reply.data.errors.amount : reply.data.error);
    input.setAttribute("aria-invalid", "true");
    input.focus();
  });

  document.querySelectorAll("[data-copy-budget]").forEach((button) => {
    button.addEventListener("click", () => {
      chosen = button;
      byId("copy-text").textContent =
        `This sets ${button.dataset.amount} as this week's budget, the same as the week of ${button.dataset.fromLabel}.`;
      byId("copy-error").hidden = true;
      copyDialog.showModal();
      byId("copy-cancel").focus();
    });
  });

  copyButton.addEventListener("click", async () => {
    if (busy) return;
    setBusy(copyButton, true);
    const { week, fromWeek, cents } = chosen.dataset;
    const reply = await send("POST", `/api/budgets/${week}/copy`, {
      confirm: true,
      from_week: fromWeek,
      cents: Number(cents),
    });
    if (reply.ok) return refresh(reply.data.message);
    setBusy(copyButton, false);
    showError(byId("copy-error"), reply.data.error);
  });

  byId("budget-cancel").addEventListener("click", () => budgetDialog.close());
  byId("copy-cancel").addEventListener("click", () => copyDialog.close());
  [budgetDialog, copyDialog].forEach((dialog) => {
    dialog.addEventListener("cancel", (event) => {
      if (busy) event.preventDefault();
    });
  });
})();
