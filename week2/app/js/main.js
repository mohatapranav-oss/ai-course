// main.js: the starting point. It connects the other modules together.

import { getScreenNameFromAddress, showScreen } from "./navigation.js";
import { initialiseFlashcardPreview } from "./screens/flashcardPreview.js";
import { initialiseHomeScreen, showRestoredSession } from "./screens/homeScreen.js";
import { initialiseQuizScreen, showQuizScreen } from "./screens/quizScreen.js";
import { initialiseQuizSetup, showQuizSetup } from "./screens/quizSetupScreen.js";
import { initialiseResultsScreen, showResultsScreen } from "./screens/resultsScreen.js";
import { initialiseStudyScreen, showStudyScreen } from "./screens/studyScreen.js";
import { restoreSavedSession } from "./studySession.js";

// These screens are drawn from the current session each time they are opened,
// so they always show the current deck and quiz.
const screenRenderers = {
  study: showStudyScreen,
  setup: showQuizSetup,
  quiz: showQuizScreen,
  results: showResultsScreen,
};

function openScreen(screenName, moveFocus) {
  screenRenderers[screenName]?.();
  showScreen(screenName, moveFocus);
}

function initialiseApp() {
  // The browser fires "hashchange" when the part of the address after "#" changes.
  // This covers navbar links, buttons, and the browser's Back and Forward buttons.
  window.addEventListener("hashchange", () => {
    openScreen(getScreenNameFromAddress());
  });

  initialiseHomeScreen();
  initialiseFlashcardPreview();
  initialiseStudyScreen();
  initialiseQuizSetup();
  initialiseQuizScreen();
  initialiseResultsScreen();

  // After a refresh, bring back the deck and study progress saved in this tab.
  if (restoreSavedSession()) {
    showRestoredSession();
  }

  // Show the right screen on first load, including after a refresh.
  openScreen(getScreenNameFromAddress(), false);
}

initialiseApp();
