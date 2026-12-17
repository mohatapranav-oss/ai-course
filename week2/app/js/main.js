// main.js: the starting point. It connects the other modules together.

import { getScreenNameFromAddress, showScreen } from "./navigation.js";
import { initialiseHomeScreen } from "./screens/homeScreen.js";

// Information shared between screens. Later milestones will add flashcards and quizzes.
const appState = {
  studyDocument: null,
};

function initialiseApp() {
  // The browser fires "hashchange" when the part of the address after "#" changes.
  // This covers navbar links, buttons, and the browser's Back and Forward buttons.
  window.addEventListener("hashchange", () => {
    showScreen(getScreenNameFromAddress());
  });

  initialiseHomeScreen((studyDocument) => {
    appState.studyDocument = studyDocument;
  });

  // Show the right screen on first load, including after a refresh.
  showScreen(getScreenNameFromAddress(), false);
}

initialiseApp();
