"use strict";
// Display behaviour only. Expense rules and calculations stay in Python.

const byId = (id) => document.getElementById(id);

function remember(storage, key, value) {
  try {
    window[storage].setItem(key, value);
  } catch (error) {
    // Storage can be blocked; the choice then lasts until the page reloads.
  }
}

function recall(storage, key) {
  try {
    return window[storage].getItem(key);
  } catch (error) {
    return null;
  }
}

function showToast(message) {
  const toast = byId("toast");
  // The area is always on the page, so screen readers hear what appears in it
  setTimeout(() => { toast.textContent = message; }, 100); // textContent never runs HTML
  setTimeout(() => { toast.textContent = ""; }, 6000);
}

// Light and dark colours
function labelThemeButton() {
  const dark = document.documentElement.dataset.theme === "dark";
  byId("theme-label").textContent = dark ? "Use light colours" : "Use dark colours";
}

byId("theme-button").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  remember("localStorage", "theme", next);
  if ("desktop" in document.documentElement.dataset) {
    fetch("/api/desktop/theme", {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        "X-Request-Token": document.querySelector('meta[name="request-token"]').content,
      },
      body: JSON.stringify({ theme: next }),
    }).catch(() => {});
  }
  labelThemeButton();
});
labelThemeButton();

// Menu on narrow screens
function setMenu(open) {
  document.body.classList.toggle("menu-open", open);
  byId("menu-button").setAttribute("aria-expanded", String(open));
}

byId("menu-button").addEventListener("click", () => {
  setMenu(!document.body.classList.contains("menu-open"));
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || !document.body.classList.contains("menu-open")) return;
  setMenu(false);
  byId("menu-button").focus();
});
byId("content").addEventListener("click", () => setMenu(false));

// Outdated demonstration data: keeping it hides the question for this visit
const notice = byId("outdated-notice");
if (notice) {
  notice.hidden = recall("sessionStorage", "keep-demo") === "yes";
  byId("keep-demo").addEventListener("click", () => {
    remember("sessionStorage", "keep-demo", "yes");
    notice.hidden = true;
    showToast("Your demonstration data was kept.");
  });
}

// Regenerating demonstration data, always after confirmation
const dialog = byId("regenerate-dialog");
if (dialog) {
  const confirmButton = byId("regenerate-confirm");
  const cancelButton = byId("regenerate-cancel");
  const errorText = byId("regenerate-error");

  function setBusy(busy) {
    confirmButton.disabled = busy;
    cancelButton.disabled = busy;
    confirmButton.classList.toggle("loading", busy);
    confirmButton.querySelector(".button-label").textContent =
      busy ? "Replacing…" : "Replace demonstration data";
  }

  document.querySelectorAll("[data-regenerate]").forEach((button) => {
    button.addEventListener("click", () => {
      errorText.hidden = true;
      dialog.showModal();
      cancelButton.focus();
    });
  });
  cancelButton.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => {
    if (confirmButton.disabled) event.preventDefault();
  });

  confirmButton.addEventListener("click", async () => {
    setBusy(true);
    errorText.hidden = true;
    let problem = "The app did not answer. Check that it is still running, then try again.";
    try {
      const response = await fetch("/api/demo/regenerate", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Request-Token": document.querySelector('meta[name="request-token"]').content,
        },
        body: JSON.stringify({ confirm: true }),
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
    errorText.textContent = problem;
    errorText.hidden = false;
    setBusy(false);
  });
}

// Expense search: show only the fields that belong to the chosen mode
const searchForm = byId("search-form");
if (searchForm) {
  const searchButton = byId("search-button");

  ["date", "amount"].forEach((kind) => {
    const select = byId(`f-${kind}_mode`);
    select.addEventListener("change", () => {
      searchForm.querySelectorAll(`[data-mode^="${kind}:"]`).forEach((field) => {
        field.hidden = field.dataset.mode !== `${kind}:${select.value}`;
      });
    });
  });

  // Leave empty and hidden fields out of the address, and show progress
  searchForm.addEventListener("submit", () => {
    Array.from(searchForm.elements).forEach((field) => {
      if (field.name && (!field.value || field.closest("[hidden]"))) field.disabled = true;
    });
    searchButton.classList.add("loading");
  });
  // Coming back with the Back button must not leave the form disabled
  window.addEventListener("pageshow", () => {
    Array.from(searchForm.elements).forEach((field) => { field.disabled = false; });
    searchButton.classList.remove("loading");
  });

  // Narrow screens: show or hide the filters
  const toggle = searchForm.querySelector(".filters-toggle");
  toggle.addEventListener("click", () => {
    toggle.setAttribute("aria-expanded", String(searchForm.classList.toggle("open")));
  });

  // Sort as soon as a choice is made with a mouse or finger. With a keyboard,
  // wait for Enter or for focus to leave, so arrowing through does not reload.
  const sortBy = document.querySelector("[data-sort]");
  if (sortBy) {
    let usingKeys = false;
    const apply = () => {
      const chosen = sortBy.querySelector("option[selected]");
      if (!chosen || sortBy.value !== chosen.value) searchForm.requestSubmit(searchButton);
    };
    sortBy.addEventListener("pointerdown", () => { usingKeys = false; });
    sortBy.addEventListener("keydown", (event) => {
      if (event.key === "Enter") apply();
      else usingKeys = true;
    });
    sortBy.addEventListener("change", () => { if (!usingKeys) apply(); });
    sortBy.addEventListener("blur", apply);
  }
}

// Page numbers: each "..." opens a box for typing any page on its side
const jumps = Array.from(document.querySelectorAll(".page-jump")).map((form) => ({
  form,
  button: document.querySelector(`[aria-controls="${form.id}"]`),
  input: form.querySelector('input[name="page"]'),
  error: form.querySelector(".error-text"),
}));

function closeJump(jump) {
  jump.form.hidden = true;
  jump.button.setAttribute("aria-expanded", "false");
}

jumps.forEach((jump) => {
  jump.button.addEventListener("click", () => {
    const opening = jump.form.hidden;
    jumps.forEach(closeJump);
    if (!opening) return;
    jump.form.hidden = false;
    jump.button.setAttribute("aria-expanded", "true");
    jump.input.value = "";
    jump.input.removeAttribute("aria-invalid");
    jump.error.hidden = true;
    jump.input.focus();
  });

  jump.form.addEventListener("submit", (event) => {
    const typed = jump.input.value.trim();
    const { min, max } = jump.form.dataset;
    if (/^\d+$/.test(typed) && Number(typed) >= Number(min) && Number(typed) <= Number(max)) return;
    event.preventDefault();
    jump.error.textContent = min === max
      ? `Only page ${min} can be entered here.`
      : `Enter a whole number from ${min} to ${max}.`;
    jump.error.hidden = false;
    jump.input.setAttribute("aria-invalid", "true");
    jump.input.focus();
  });
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  jumps.filter((jump) => !jump.form.hidden).forEach((jump) => {
    closeJump(jump);
    jump.button.focus();
  });
});
document.addEventListener("pointerdown", (event) => {
  jumps.filter((jump) => !jump.form.contains(event.target) && !jump.button.contains(event.target))
    .forEach(closeJump);
});
window.addEventListener("pageshow", () => jumps.forEach(closeJump));

// A success message saved just before the page reloaded
const waiting = recall("sessionStorage", "toast");
if (waiting) {
  remember("sessionStorage", "toast", "");
  showToast(waiting);
}

// A page left open past midnight, or across a change of timezone. It offers
// to reload rather than doing so, so nothing being typed is lost.
async function currentDate() {
  try {
    const response = await fetch("/api/today");
    if (response.ok) return (await response.json()).today;
  } catch (error) {
    // The app may be closed; keep what the page already has.
  }
  return null;
}

async function checkDate() {
  const today = await currentDate();
  if (today) byId("new-day").hidden = today === document.querySelector('meta[name="today"]').content;
}

byId("new-day-reload").addEventListener("click", () => window.location.reload());
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkDate(); });
window.addEventListener("focus", checkDate);
setInterval(checkDate, 60000);

// A selection of expenses is kept only while moving around the Expenses page
if (window.location.pathname !== "/expenses") remember("sessionStorage", "selection", "");
