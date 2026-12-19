// studyScreen.js: draws the study screen and responds to clicks and keys.
//
// It holds no study rules of its own. Each action works like this:
//   1. take the current progress from the session,
//   2. pass it to a function in studyProgress.js, which returns new progress,
//   3. store that with updateStudy() (which also saves it), and
//   4. redraw the screen from the session with render().
// Because the screen is always redrawn from the session, it can never show cards
// or marks left over from a previous document.

import { askToConfirm } from "../confirmDialog.js";
import {
  countMarks,
  flipCard,
  getActiveIds,
  getCurrentCardId,
  getMark,
  goToNext,
  goToPrevious,
  isEveryCardReviewed,
  isFirstCard,
  isLastCard,
  markCard,
  restartStudy,
  returnToFirstCard,
  shuffleCards,
  showFullDeck,
  startRevision,
} from "../studyProgress.js";
import { getSession, isSessionSaved, updateStudy } from "../studySession.js";
import { createCardPreview, describePages } from "./flashcardPreview.js";

const $ = (selector) => document.querySelector(selector);

const studySection = $('[data-screen="study"]');
const deckName = $("#study-deck-name");
const studyEmpty = $("#study-empty");
const studyEmptyMessage = $("#study-empty-message");
const studyArea = $("#study-area");
const storageNote = $("#study-storage-note");
const countElements = { understood: $("#count-understood"), revision: $("#count-revision"), unreviewed: $("#count-unreviewed") };
const viewCardButton = $("#view-card-button");
const viewPreviewButton = $("#view-preview-button");
const revisionButton = $("#revision-button");
const fullDeckButton = $("#full-deck-button");
const cardView = $("#study-card-view");
const modeLabel = $("#study-mode-label");
const positionText = $("#study-position-text");
const progressBar = $("#study-progress-bar");
const flashcard = $("#flashcard");
const front = $("#flashcard-front");
const back = $("#flashcard-back");
const questionText = $("#card-question");
const answerText = $("#card-answer");
const pageText = $("#card-page");
const flipAnnouncement = $("#flip-announcement");
const markButtons = { understood: $("#mark-understood"), revision: $("#mark-revision"), unreviewed: $("#mark-unreviewed") };
const previousButton = $("#previous-button");
const nextButton = $("#next-button");
const sourceDrawer = $("#source-drawer");
const sourceText = $("#card-source");
const scoreText = $("#card-score");
const shuffleButton = $("#shuffle-button");
const firstCardButton = $("#first-card-button");
const restartButton = $("#restart-button");
const previewView = $("#study-preview");
const previewList = $("#study-preview-list");
const summary = $("#study-summary");
const summaryText = $("#summary-text");
const summaryRevisionButton = $("#summary-revision-button");

const markLabels = { understood: "Understood", revision: "Needs revision", unreviewed: "Not yet reviewed" };

// Which view is showing: one "card" at a time, or a "preview" of all cards.
// This is only about the display, so it is not part of the saved progress.
let currentView = "card";
// The deck drawn last time, to notice when a different deck has been loaded.
let drawnDeck = null;

export function initialiseStudyScreen() {
  flashcard.addEventListener("click", () => {
    changeProgress(flipCard);
    flipAnnouncement.textContent = getSession().study?.flipped ? "Answer shown" : "Question shown";
  });
  previousButton.addEventListener("click", () => changeProgress(goToPrevious));
  nextButton.addEventListener("click", () => changeProgress(goToNext));
  shuffleButton.addEventListener("click", () => changeProgress((progress) => shuffleCards(progress)));
  firstCardButton.addEventListener("click", () => changeProgress(returnToFirstCard));
  restartButton.addEventListener("click", confirmRestart);
  revisionButton.addEventListener("click", () => changeProgress(startRevision));
  summaryRevisionButton.addEventListener("click", () => {
    currentView = "card";
    changeProgress(startRevision);
  });
  fullDeckButton.addEventListener("click", () => changeProgress(showFullDeck));

  for (const [mark, button] of Object.entries(markButtons)) {
    button.addEventListener("click", () => {
      changeProgress((progress) => markCard(progress, getCurrentCardId(progress), mark));
    });
  }

  viewCardButton.addEventListener("click", () => switchView("card"));
  viewPreviewButton.addEventListener("click", () => switchView("preview"));

  document.addEventListener("keydown", handleShortcut);

  // New cards can arrive while this screen is open (generation continues in the
  // background), so redraw then, rather than show cards that no longer exist.
  document.addEventListener("flashcardschanged", () => {
    if (!studySection.hidden) {
      render();
    }
  });
}

// Called by main.js each time the study screen is opened.
export function showStudyScreen() {
  render();
}

// ---------- Actions ----------

function changeProgress(change) {
  const { study } = getSession();
  if (!study) {
    return;
  }
  updateStudy(change(study));
  render();
}

function switchView(view) {
  currentView = view;
  render();
}

async function confirmRestart() {
  const { flashcards } = getSession();
  const confirmed = await askToConfirm({
    title: "Restart study session?",
    message: "All Understood and Needs revision marks will be cleared, and the cards will return to their original order.",
    acceptLabel: "Restart",
    cancelLabel: "Keep my progress",
  });
  // Check the deck is still the same one after waiting for the answer.
  if (confirmed && getSession().flashcards === flashcards) {
    updateStudy(restartStudy(flashcards));
    render();
  }
}

// Space flips the card; the left and right arrows move between cards.
// Shortcuts only work on the study screen's card view, and never:
//   - while a dialogue is open,
//   - with Ctrl, Alt or the Command key held (those belong to the browser),
//   - while typing in a text box or list, or
//   - for Space on another button, link or drawer, where Space has its own job.
function handleShortcut(event) {
  if (studySection.hidden || studyArea.hidden || cardView.hidden || event.defaultPrevented) {
    return;
  }
  if (event.ctrlKey || event.altKey || event.metaKey || document.querySelector("dialog[open]")) {
    return;
  }
  const target = event.target instanceof Element ? event.target : document.body;
  if (target.closest("input, textarea, select, [contenteditable]")) {
    return;
  }

  if (event.key === " " && !event.shiftKey) {
    // The card is a button: the browser already turns Space on it into a click.
    if (target.closest("button, a, summary, details")) {
      return;
    }
    event.preventDefault(); // Stop Space from scrolling the page.
    flashcard.click();
  } else if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
    // Arrow keys have no job on buttons or links, so they are safe to use there.
    event.preventDefault();
    changeProgress(event.key === "ArrowLeft" ? goToPrevious : goToNext);
  }
}

// ---------- Drawing the screen ----------
// Card text comes from a PDF, so it is only ever set with textContent.

function render() {
  const { studyDocument, flashcards, study } = getSession();

  if (!study || flashcards.length === 0) {
    showEmpty(studyDocument);
    return;
  }
  if (drawnDeck !== flashcards) {
    // A new deck: start on the card view, with nothing left over from the old one.
    drawnDeck = flashcards;
    currentView = "card";
    previewList.replaceChildren();
  }

  const cardsById = new Map(flashcards.map((card) => [card.id, card]));
  const counts = countMarks(study);

  studyEmpty.hidden = true;
  studyArea.hidden = false;
  deckName.textContent = studyDocument.isSample ? "Sample deck" : `From ${studyDocument.fileName}`;
  storageNote.hidden = isSessionSaved();

  for (const [mark, element] of Object.entries(countElements)) {
    element.textContent = counts[mark];
  }

  const inRevision = study.mode === "revision";
  revisionButton.hidden = inRevision;
  revisionButton.disabled = counts.revision === 0;
  fullDeckButton.hidden = !inRevision;
  viewCardButton.setAttribute("aria-pressed", String(currentView === "card"));
  viewPreviewButton.setAttribute("aria-pressed", String(currentView === "preview"));

  cardView.hidden = currentView !== "card";
  previewView.hidden = currentView !== "preview";
  if (currentView === "card") {
    renderCard(study, cardsById);
  } else {
    renderPreview(study, cardsById);
  }

  summary.hidden = !isEveryCardReviewed(study);
  summaryText.textContent =
    `You have reviewed all ${study.order.length} ${study.order.length === 1 ? "card" : "cards"}: ` +
    `${counts.understood} understood and ${counts.revision} needing revision.`;
  summaryRevisionButton.disabled = counts.revision === 0;
}

function showEmpty(studyDocument) {
  drawnDeck = null;
  // Remove the previous deck's text, even though it is hidden, so nothing stale remains.
  for (const element of [questionText, answerText, pageText, sourceText, scoreText, summaryText]) {
    element.textContent = "";
  }
  previewList.replaceChildren();
  delete flashcard.dataset.cardId;
  studyArea.hidden = true;
  studyEmpty.hidden = false;
  deckName.textContent = "";
  studyEmptyMessage.textContent = studyDocument
    ? "There are no flashcards for this document yet. Go back to the home page and click Generate flashcards."
    : "Upload a PDF and generate flashcards, or try the sample deck.";
}

function renderCard(study, cardsById) {
  const activeIds = getActiveIds(study);
  const card = cardsById.get(getCurrentCardId(study));
  const mark = getMark(study, card.id);

  modeLabel.textContent = study.mode === "revision" ? "Revision round · " : "";
  positionText.textContent = `Card ${study.position + 1} of ${activeIds.length}`;
  progressBar.max = activeIds.length;
  progressBar.value = study.position + 1;

  // When a different card appears, turn to its question instantly. Animating the
  // turn would briefly show the new card's answer.
  if (flashcard.dataset.cardId !== card.id) {
    flashcard.classList.add("is-instant");
    flashcard.classList.toggle("is-flipped", study.flipped);
    void flashcard.offsetWidth; // Reading a size makes the browser apply the change now.
    flashcard.classList.remove("is-instant");
    flashcard.dataset.cardId = card.id;
    sourceDrawer.open = false;
    flipAnnouncement.textContent = "";
  }
  flashcard.classList.toggle("is-flipped", study.flipped);
  flashcard.dataset.mark = mark;
  questionText.textContent = card.question;
  answerText.textContent = card.answer;
  pageText.textContent = `Source: ${describePages(card)}`;

  // Screen readers should only read the side that is facing the user.
  front.setAttribute("aria-hidden", String(study.flipped));
  back.setAttribute("aria-hidden", String(!study.flipped));

  // The source sentence contains the answer, so it is offered only after flipping.
  sourceDrawer.hidden = !study.flipped;
  sourceText.textContent = card.sourceText;
  scoreText.textContent =
    `Quality score ${card.qualityScore}/100, from automatic checks rather than a guarantee.` +
    (card.qualityNotes.length > 0 ? ` Notes: ${card.qualityNotes.join("; ")}.` : "");

  for (const [buttonMark, button] of Object.entries(markButtons)) {
    button.setAttribute("aria-pressed", String(buttonMark === mark));
  }

  previousButton.disabled = isFirstCard(study);
  nextButton.disabled = isLastCard(study);
  shuffleButton.disabled = activeIds.length < 2;
  firstCardButton.disabled = study.position === 0;

  // A button that has just become disabled loses keyboard focus. Move focus to
  // the card so keyboard users are not sent back to the top of the page.
  if (document.activeElement?.disabled) {
    flashcard.focus();
  }
}

function renderPreview(study, cardsById) {
  const items = study.order.map((cardId) => {
    const card = cardsById.get(cardId);
    const item = createCardPreview(card);
    const mark = getMark(study, cardId);
    const tag = document.createElement("p");
    tag.className = `mark-tag mark-${mark}`;
    tag.textContent = markLabels[mark];
    item.prepend(tag);
    return item;
  });
  previewList.replaceChildren(...items);
}
