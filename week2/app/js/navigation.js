// navigation.js: decides which of the five screens is visible.

const defaultScreenName = "home";

// Reads the screen name from the address: "...index.html#study" gives "study".
export function getScreenNameFromAddress() {
  return window.location.hash.slice(1) || defaultScreenName;
}

// Shows one screen and hides all the others.
// moveFocus is false when the page first loads, so we do not interrupt the user.
export function showScreen(requestedName, moveFocus = true) {
  const screens = Array.from(document.querySelectorAll("[data-screen]"));

  // Someone could type a name that does not exist, so fall back to home.
  const screenExists = screens.some((screen) => screen.dataset.screen === requestedName);
  const screenName = screenExists ? requestedName : defaultScreenName;

  for (const screen of screens) {
    screen.hidden = screen.dataset.screen !== screenName;
  }

  highlightCurrentLink(screenName);
  window.scrollTo(0, 0);

  if (moveFocus) {
    // Screen readers announce the focused heading, so users know the screen changed.
    const heading = document.querySelector(`[data-screen="${screenName}"] h1`);
    heading.focus({ preventScroll: true });
  }
}

// Marks the matching navbar link. styles.css uses aria-current to colour it.
function highlightCurrentLink(screenName) {
  for (const link of document.querySelectorAll(".nav-link")) {
    if (link.getAttribute("href") === `#${screenName}`) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }
  }
}
