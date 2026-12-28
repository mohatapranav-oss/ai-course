"use strict";
// Loaded before the page is drawn, so it never flashes the wrong colours.
(function () {
  let saved = null;
  try {
    saved = localStorage.getItem("theme");
  } catch (error) {
    // Storage can be blocked; the computer's own setting is used instead.
  }
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = saved || (prefersDark ? "dark" : "light");
})();
