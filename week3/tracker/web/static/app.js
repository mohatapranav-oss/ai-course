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
  toast.textContent = message; // textContent never runs HTML
  toast.hidden = false;
  setTimeout(() => { toast.hidden = true; }, 6000);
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
  if (event.key === "Escape") setMenu(false);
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

// A success message saved just before the page reloaded
const waiting = recall("sessionStorage", "toast");
if (waiting) {
  remember("sessionStorage", "toast", "");
  showToast(waiting);
}
