"use strict";
// The expense panel, row menu and dialogs. Every rule is checked by Python;
// this file only shows forms and replies. Text is set with textContent, so a
// description can never run as code.

(() => {
  const panel = byId("expense-panel");
  if (!panel) return;

  const form = byId("expense-form");
  const viewPart = byId("panel-view");
  const loading = byId("panel-loading");
  const title = byId("panel-title");
  const saveButton = byId("expense-save");
  const deleteDialog = byId("delete-dialog");
  const discardDialog = byId("discard-dialog");
  const deleteButton = byId("delete-confirm");
  const menu = byId("row-menu");
  const FIELDS = ["date", "category", "amount", "description"];
  const overlay = window.matchMedia("(max-width: 1279px)");

  let mode = null; // "view", "add" or "edit"
  let record = null; // the expense being shown or changed
  let deleting = null;
  let opener = null; // where keyboard focus returns to
  let fromView = false; // Cancel goes back to the details
  let initial = "";
  let submissionId = "";
  let busy = false;
  let leaving = false;
  let stale = false; // the page behind the panel is out of date
  let wanted = 0; // ignores replies to requests that are no longer wanted
  let afterDiscard = null;

  // Talking to the app
  async function api(method, address, body) {
    const options = { method, headers: {} };
    if (body) {
      options.headers = {
        "Content-Type": "application/json",
        "X-Request-Token": document.querySelector('meta[name="request-token"]').content,
      };
      options.body = JSON.stringify(body);
    }
    try {
      const response = await fetch(address, options);
      return { ok: response.ok, status: response.status, data: await response.json() };
    } catch (error) {
      return {
        ok: false,
        status: 0,
        data: { error: "The app did not answer. Check that it is still running, then try again." },
      };
    }
  }

  const searchOnScreen = () => (location.pathname === "/expenses" ? location.search : "");

  // Show the new figures: reload this address, keeping the scroll position
  function refresh(message, lastPage) {
    leaving = true;
    remember("sessionStorage", "toast", message);
    remember("sessionStorage", "scroll", String(window.scrollY));
    const url = new URL(window.location.href);
    if (lastPage && Number(url.searchParams.get("page") || 1) > lastPage) {
      url.searchParams.set("page", String(lastPage));
    }
    window.location.replace(url);
  }

  // The panel itself
  function setBehind() {
    const hide = !panel.hidden && overlay.matches;
    document.querySelectorAll("#content, #sidebar, .topbar").forEach((part) => {
      part.inert = hide;
    });
  }
  overlay.addEventListener("change", setBehind);

  function markRow() {
    document.querySelectorAll("tr[data-expense-id]").forEach((row) => {
      const open = !panel.hidden && record && row.dataset.expenseId === String(record.id);
      row.setAttribute("aria-selected", String(Boolean(open)));
    });
  }

  function show(part, heading) {
    viewPart.hidden = part !== viewPart;
    form.hidden = part !== form;
    loading.hidden = part !== loading;
    title.textContent = heading;
    panel.hidden = false;
    document.body.classList.add("panel-open");
    setBehind();
    markRow();
  }

  function closePanel() {
    panel.hidden = true;
    document.body.classList.remove("panel-open");
    mode = null;
    wanted += 1;
    setBehind();
    markRow();
    if (stale) refresh("The list was updated.");
    else if (opener && opener.isConnected) opener.focus();
  }

  const typed = () => Object.fromEntries(FIELDS.map((name) => [name, form.elements[name].value]));
  const dirty = () => (mode === "add" || mode === "edit") && JSON.stringify(typed()) !== initial;

  // Run `then`, first asking about anything typed and not saved
  function unlessUnsaved(then) {
    if (busy) return;
    if (!dirty()) {
      then();
      return;
    }
    afterDiscard = then;
    discardDialog.showModal();
    byId("discard-cancel").focus();
  }

  byId("discard-cancel").addEventListener("click", () => discardDialog.close());
  byId("discard-confirm").addEventListener("click", () => {
    discardDialog.close();
    initial = JSON.stringify(typed());
    afterDiscard();
  });

  window.addEventListener("beforeunload", (event) => {
    if (!leaving && dirty()) event.preventDefault();
  });

  // Viewing
  function showView(expense) {
    mode = "view";
    record = expense;
    byId("view-amount").textContent = expense.amount_label;
    byId("view-id").textContent = expense.id;
    byId("view-date").textContent = expense.date_label;
    byId("view-category").textContent = expense.category;
    byId("view-description").textContent = expense.description || "No description";
    show(viewPart, `Expense ${expense.id}`);
    title.focus();
  }

  async function fetchExpense(id) {
    wanted += 1;
    const mine = wanted;
    const reply = await api("GET", `/api/expenses/${id}`);
    if (mine !== wanted) return null;
    if (reply.ok) return reply.data;
    if (reply.status === 404) refresh(reply.data.error);
    else {
      closePanel();
      showToast(reply.data.error);
    }
    return null;
  }

  async function open(id, action) {
    mode = null;
    record = { id };
    if (action !== "delete") show(loading, `Expense ${id}`);
    const expense = await fetchExpense(id);
    if (!expense) return;
    if (action === "view") showView(expense);
    if (action === "edit") {
      fromView = false;
      showForm("edit", expense);
    }
    if (action === "delete") askToDelete(expense);
  }

  // Adding and editing
  function clearErrors() {
    FIELDS.forEach((name) => {
      byId(`expense-${name}-error`).hidden = true;
      form.elements[name].removeAttribute("aria-invalid");
      form.elements[name].removeAttribute("aria-describedby");
    });
    byId("expense-form-error").hidden = true;
  }

  function formError(message) {
    const line = byId("expense-form-error");
    line.textContent = message;
    line.hidden = false;
  }

  function fieldErrors(errors) {
    const wrong = FIELDS.filter((name) => errors[name]);
    wrong.forEach((name) => {
      const line = byId(`expense-${name}-error`);
      line.textContent = errors[name];
      line.hidden = false;
      form.elements[name].setAttribute("aria-invalid", "true");
      form.elements[name].setAttribute("aria-describedby", line.id);
    });
    if (wrong.length) form.elements[wrong[0]].focus();
  }

  function setBusy(state) {
    busy = state;
    saveButton.disabled = state;
    byId("expense-cancel").disabled = state;
    byId("panel-close").disabled = state;
    saveButton.classList.toggle("loading", state);
    const label = mode === "edit" ? "Save changes" : "Save";
    saveButton.querySelector(".button-label").textContent = state ? "Saving…" : label;
  }

  function showForm(kind, values) {
    mode = kind;
    record = kind === "edit" ? values : null;
    if (kind === "add") submissionId = crypto.randomUUID();
    FIELDS.forEach((name) => { form.elements[name].value = values[name] || ""; });
    clearErrors();
    setBusy(false);
    initial = JSON.stringify(typed());
    show(form, kind === "edit" ? `Edit expense ${values.id}` : "Add expense");
    form.elements[kind === "edit" ? "amount" : "category"].focus();
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy) return; // one save at a time
    clearErrors();
    const editing = mode === "edit";
    const body = { ...typed(), search: searchOnScreen() };
    if (editing) body.seen = record.seen;
    else body.submission_id = submissionId;

    setBusy(true);
    const reply = await api(
      editing ? "PUT" : "POST",
      editing ? `/api/expenses/${record.id}` : "/api/expenses",
      body,
    );
    if (reply.ok) {
      refresh(reply.data.message, reply.data.last_page);
      return;
    }
    setBusy(false);
    if (reply.data.errors) fieldErrors(reply.data.errors);
    else if (reply.status === 404) {
      initial = JSON.stringify(typed());
      refresh(reply.data.error);
    } else if (reply.status === 409) {
      stale = true;
      showForm("edit", reply.data.current);
      formError(reply.data.error);
    } else formError(reply.data.error);
  });

  // Deleting, always after showing what will be deleted
  function fillDelete(expense) {
    deleting = expense;
    byId("delete-id").textContent = expense.id;
    byId("delete-date").textContent = expense.date_label;
    byId("delete-category").textContent = expense.category;
    byId("delete-amount").textContent = expense.amount_label;
    byId("delete-description").textContent = expense.description || "No description";
  }

  function setDeleting(state) {
    busy = state;
    deleteButton.disabled = state;
    byId("delete-cancel").disabled = state;
    deleteButton.classList.toggle("loading", state);
    deleteButton.querySelector(".button-label").textContent =
      state ? "Deleting…" : "Delete permanently";
  }

  function askToDelete(expense) {
    fillDelete(expense);
    setDeleting(false);
    byId("delete-error").hidden = true;
    deleteDialog.showModal();
    byId("delete-cancel").focus();
  }

  byId("delete-cancel").addEventListener("click", () => deleteDialog.close());
  deleteDialog.addEventListener("cancel", (event) => {
    if (busy) event.preventDefault();
  });
  deleteDialog.addEventListener("close", () => {
    if (stale && panel.hidden) refresh("The list was updated.");
  });
  deleteButton.addEventListener("click", async () => {
    if (busy) return;
    setDeleting(true);
    const reply = await api("DELETE", `/api/expenses/${deleting.id}`, {
      confirm: true,
      seen: deleting.seen,
      search: searchOnScreen(),
    });
    if (reply.ok) {
      refresh(reply.data.message, reply.data.last_page);
    } else if (reply.status === 404) {
      refresh("This expense was already deleted.");
    } else {
      setDeleting(false);
      const line = byId("delete-error");
      line.textContent = reply.data.error;
      line.hidden = false;
      if (reply.data.current) {
        stale = true;
        fillDelete(reply.data.current);
        if (mode === "view") showView(reply.data.current);
      }
    }
  });

  // Buttons
  byId("panel-close").addEventListener("click", () => unlessUnsaved(closePanel));
  byId("expense-cancel").addEventListener("click", () => {
    unlessUnsaved(() => {
      if (mode === "edit" && fromView) showView(record);
      else closePanel();
    });
  });
  byId("view-edit").addEventListener("click", () => {
    fromView = true;
    showForm("edit", record);
  });
  byId("view-delete").addEventListener("click", () => askToDelete(record));
  byId("view-add").addEventListener("click", () => showForm("add", { date: record.date }));
  document.querySelectorAll("[data-add-expense]").forEach((button) => {
    button.addEventListener("click", async () => {
      // Ask again: the page may have been open since yesterday
      const today = (await currentDate()) || button.dataset.today;
      unlessUnsaved(() => {
        opener = button;
        form.elements.date.max = today;
        showForm("add", { date: today });
      });
    });
  });

  // Rows and their menus
  let menuButton = null;

  function closeMenu(returnFocus) {
    if (!menu || menu.hidden) return;
    menu.hidden = true;
    menuButton.setAttribute("aria-expanded", "false");
    if (returnFocus) menuButton.focus();
  }

  function openMenu(button) {
    closeMenu(false);
    menuButton = button;
    menu.hidden = false;
    button.setAttribute("aria-expanded", "true");
    const place = button.getBoundingClientRect();
    const below = place.bottom + 4 + menu.offsetHeight <= window.innerHeight;
    const top = below ? place.bottom + 4 : place.top - menu.offsetHeight - 4;
    menu.style.top = `${top + window.scrollY}px`;
    menu.style.left = `${Math.max(8, place.right - menu.offsetWidth) + window.scrollX}px`;
    menu.querySelector("button").focus();
  }

  if (menu) {
    document.body.append(menu);
    document.querySelectorAll("[data-menu]").forEach((button) => {
      button.addEventListener("click", () => {
        if (!menu.hidden && menuButton === button) closeMenu(true);
        else openMenu(button);
      });
    });
    menu.addEventListener("click", (event) => {
      const choice = event.target.closest("[data-action]");
      if (!choice) return;
      const id = Number(menuButton.dataset.menu);
      const from = menuButton;
      closeMenu(true);
      unlessUnsaved(() => {
        opener = from;
        open(id, choice.dataset.action);
      });
    });
    menu.addEventListener("keydown", (event) => {
      const items = Array.from(menu.querySelectorAll("button"));
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      if (step) {
        event.preventDefault();
        const next = items.indexOf(document.activeElement) + step;
        items[(next + items.length) % items.length].focus();
      } else if (event.key === "Tab") closeMenu(true);
    });
    document.addEventListener("pointerdown", (event) => {
      if (!menu.contains(event.target) && !event.target.closest("[data-menu]")) closeMenu(false);
    });
    window.addEventListener("resize", () => closeMenu(false));
  }

  document.querySelectorAll("tr[data-expense-id]").forEach((row) => {
    row.addEventListener("click", (event) => {
      // Leave buttons alone, and let people select text without opening
      if (event.target.closest("button, a") || String(window.getSelection())) return;
      unlessUnsaved(() => {
        opener = row.querySelector("[data-menu]");
        open(Number(row.dataset.expenseId), "view");
      });
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (menu && !menu.hidden) closeMenu(true);
    else if (!panel.hidden && !document.querySelector("dialog[open]")) {
      event.preventDefault(); // or the same key press would close the question
      unlessUnsaved(closePanel);
    }
  });

  // Put the page back where it was before a refresh
  const scroll = Number(recall("sessionStorage", "scroll"));
  if (scroll) window.scrollTo(0, scroll);
  remember("sessionStorage", "scroll", "");
})();
