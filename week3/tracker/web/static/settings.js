"use strict";
// Save the timezone choice. Python checks that the name is real.

byId("timezone-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = byId("timezone-save");
  const line = byId("timezone-error");
  if (button.disabled) return;
  button.disabled = true;
  button.classList.add("loading");
  line.hidden = true;
  let problem = "The app did not answer. Check that it is still running, then try again.";
  try {
    const response = await fetch("/api/settings/timezone", {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        "X-Request-Token": document.querySelector('meta[name="request-token"]').content,
      },
      body: JSON.stringify({ timezone: byId("timezone").value }),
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
  line.textContent = problem;
  line.hidden = false;
  button.disabled = false;
  button.classList.remove("loading");
});
