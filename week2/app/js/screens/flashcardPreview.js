// flashcardPreview.js: the "Generate flashcards" button, its progress bar and the
// list of cards on the home screen. The study screen (studyScreen.js) reuses
// createCardPreview() for its "Preview all cards" view.

import { askToConfirm } from "../confirmDialog.js";
import { countRejectionReasons } from "../cardValidator.js";
import { flashcardSettings } from "../config.js";
import { createFlashcards } from "../flashcardPipeline.js";
import { getSession, setFlashcards } from "../studySession.js";

const panel = document.querySelector("#flashcard-panel");
const intro = document.querySelector("#generate-intro");
const generateButton = document.querySelector("#generate-button");
const generateStatus = document.querySelector("#generate-status");
const generateProgress = document.querySelector("#generate-progress");
const generateMessage = document.querySelector("#generate-message");
const rejectionSummary = document.querySelector("#rejection-summary");
const rejectionHeading = document.querySelector("#rejection-heading");
const rejectionList = document.querySelector("#rejection-list");
const flashcardList = document.querySelector("#flashcard-list");
const studyLink = document.querySelector("#study-link");

// The "stop" control for the generation in progress, or null when there is none.
let currentGeneration = null;

export function initialiseFlashcardPreview() {
  generateButton.addEventListener("click", generateFlashcards);
}

// Called once a PDF has been read: shows the panel, ready to generate.
export function showFlashcardPreview(studyDocument) {
  resetFlashcardPreview();
  panel.hidden = false;
  intro.hidden = false;
  generateButton.hidden = false;
  generateStatus.textContent = `Ready to make flashcards from ${studyDocument.fileName}.`;
}

// Called for cards that are already made: the sample deck, or a deck restored
// after refreshing the page. "message" explains anything the user should know.
export function showReadyMadeCards(cards, { status, message = "" }) {
  resetFlashcardPreview();
  panel.hidden = false;
  generateStatus.textContent = status;
  if (message) {
    showMessage(message);
  }
  showCards(cards);
}

// Stops any generation and empties the panel, for example when the PDF is removed.
export function resetFlashcardPreview() {
  currentGeneration?.abort();
  currentGeneration = null;

  panel.hidden = true;
  intro.hidden = true;
  generateButton.hidden = true;
  generateButton.disabled = false;
  generateButton.textContent = "Generate flashcards";
  generateStatus.textContent = "";
  generateProgress.hidden = true;
  generateProgress.removeAttribute("value");
  generateProgress.removeAttribute("max");
  generateMessage.textContent = "";
  generateMessage.hidden = true;
  rejectionHeading.textContent = "";
  rejectionList.replaceChildren();
  rejectionSummary.hidden = true;
  rejectionSummary.open = false;
  flashcardList.replaceChildren();
  studyLink.hidden = true;
}

// ---------- Generating ----------

async function generateFlashcards() {
  const { studyDocument, hasProgress } = getSession();
  if (!studyDocument) {
    return;
  }
  // Nothing can be lost yet in Milestone 3, but study progress will be from Milestone 4.
  if (hasProgress) {
    const confirmed = await askToConfirm({
      title: "Generate flashcards again?",
      message: "The new cards will replace the current ones, and your study and quiz progress with them will be lost.",
      acceptLabel: "Generate again",
      cancelLabel: "Keep current cards",
    });
    if (!confirmed) {
      return;
    }
  }

  // Each generation has its own controller, like each PDF reading in homeScreen.js.
  currentGeneration?.abort();
  const generation = new AbortController();
  currentGeneration = generation;
  showGenerating();

  try {
    const result = await createFlashcards(studyDocument, {
      signal: generation.signal,
      onProgress: (checked, total) => {
        if (!generation.signal.aborted) {
          generateProgress.max = Math.max(total, 1);
          generateProgress.value = checked;
        }
      },
    });

    // If the PDF was removed or replaced while we waited, these cards belong to
    // a document that is gone, so they are thrown away.
    if (generation.signal.aborted || getSession().studyDocument !== studyDocument) {
      return;
    }
    currentGeneration = null;
    setFlashcards(result.cards);
    showResult(result);
    // Tells the study screen to redraw, in case it is open while the cards arrive.
    document.dispatchEvent(new Event("flashcardschanged"));
  } catch (error) {
    if (generation.signal.aborted) {
      return;
    }
    console.error(error);
    currentGeneration = null;
    finishGenerating();
    showMessage("Something went wrong while making flashcards. Please try again.");
  }
}

// ---------- Updating the page ----------
// As in homeScreen.js, text from the PDF is only ever set with textContent.

function showGenerating() {
  generateButton.disabled = true;
  generateStatus.textContent = "Making flashcards…";
  generateProgress.removeAttribute("value");
  generateProgress.hidden = false;
  generateMessage.hidden = true;
  rejectionSummary.hidden = true;
  flashcardList.replaceChildren();
  studyLink.hidden = true;
}

function finishGenerating() {
  generateButton.disabled = false;
  generateProgress.hidden = true;
}

function showResult({ cards, rejected, stats }) {
  finishGenerating();
  generateButton.textContent = "Generate again";
  generateStatus.textContent = `${describeCount(cards.length)} made from ${stats.completeSentences} complete sentences.`;

  if (cards.length === 0) {
    showMessage(
      stats.completeSentences === 0
        ? "No complete sentences were found in this PDF, so no flashcards could be made. FlashQuiz needs notes written in full sentences; slides with short bullet points, tables and equations give few or no cards."
        : "No reliable flashcards could be made from this PDF. FlashQuiz looks for clearly written facts, such as “X is defined as Y” or “X stands for Y”, and leaves out anything it is unsure about."
    );
  } else if (cards.length < flashcardSettings.fewCardsWarning) {
    showMessage(
      `Only ${describeCount(cards.length).toLowerCase()} could be made with confidence. You can study them, but a longer PDF written in full sentences will give more.`
    );
  }

  showRejections(rejected);
  showCards(cards);
}

function showMessage(text) {
  generateMessage.textContent = text;
  generateMessage.hidden = false;
}

function describeCount(count) {
  return count === 1 ? "1 flashcard" : `${count} flashcards`;
}

function showRejections(rejected) {
  if (rejected.length === 0) {
    return;
  }
  rejectionHeading.textContent = `${rejected.length} possible ${rejected.length === 1 ? "card was" : "cards were"} left out. Why?`;
  const items = [...countRejectionReasons(rejected)]
    .sort((a, b) => b[1] - a[1])
    .map(([reason, count]) => {
      const item = document.createElement("li");
      item.textContent = `${reason}: ${count}`;
      return item;
    });
  rejectionList.replaceChildren(...items);
  rejectionSummary.hidden = false;
}

function showCards(cards) {
  flashcardList.replaceChildren(...cards.map(createCardPreview));
  studyLink.hidden = cards.length === 0;
}

// "PDF page 3", or "PDF pages 3–4" for a sentence that continues onto the next page.
export function describePages(card) {
  return card.startPage === card.endPage ? `PDF page ${card.startPage}` : `PDF pages ${card.startPage}–${card.endPage}`;
}

// One card: category, page and score, then the question, answer and source sentence.
export function createCardPreview(card) {
  const item = document.createElement("li");
  item.className = "card flashcard-preview";

  const details = document.createElement("p");
  details.className = "flashcard-details";
  const category = document.createElement("span");
  category.className = "category-tag";
  category.textContent = card.category;
  details.append(category, ` ${describePages(card)} · Quality score ${card.qualityScore}/100`);

  const question = document.createElement("p");
  question.className = "flashcard-question";
  question.textContent = card.question;

  const answer = document.createElement("p");
  answer.className = "flashcard-answer";
  const answerLabel = document.createElement("strong");
  answerLabel.textContent = "Answer: ";
  answer.append(answerLabel, card.answer);

  const source = document.createElement("details");
  const sourceSummary = document.createElement("summary");
  sourceSummary.textContent = "Source text";
  const sourceText = document.createElement("p");
  sourceText.className = "source-text";
  sourceText.textContent = card.sourceText;
  source.append(sourceSummary, sourceText);
  if (card.qualityNotes.length > 0) {
    const notes = document.createElement("p");
    notes.className = "note";
    notes.textContent = `Score notes: ${card.qualityNotes.join("; ")}.`;
    source.append(notes);
  }

  item.append(details, question, answer, source);
  return item;
}
