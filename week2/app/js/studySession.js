// studySession.js: holds everything belonging to the deck being studied.
// It keeps a copy in sessionStorage (through savedSession.js), so a refresh does not
// lose it. High scores must never be stored here: they will be saved separately in
// localStorage, so clearing a session cannot delete them.

import { cardCategories } from "./cardValidator.js";
import { clearSavedSession, loadSavedSession, saveDeck, saveProgress } from "./savedSession.js";
import { sampleDocument } from "./sampleDeck.js";
import { createStudyProgress, hasAnyMarks, isValidStudyProgress } from "./studyProgress.js";

function createEmptySession() {
  return {
    studyDocument: null,
    flashcards: [], // Set by setFlashcards() after generation, or from the sample deck.
    study: null, // Study progress (see studyProgress.js), created with the flashcards.
    quiz: null, // Filled in Milestone 5.
    hasProgress: false,
  };
}

let session = createEmptySession();

// False when the last attempt to save failed (storage full or blocked), so the
// study screen can explain that a refresh would lose progress.
let isSaved = true;

export function getSession() {
  return session;
}

export function isSessionSaved() {
  return isSaved;
}

// Starts again with a new document, so nothing from the old one can remain.
// Nothing is saved until flashcards exist: without them there is nothing to restore.
export function startSession(studyDocument) {
  session = { ...createEmptySession(), studyDocument };
  clearSavedSession();
}

export function clearSession() {
  session = createEmptySession();
  clearSavedSession();
  isSaved = true;
}

// Replaces the flashcards, for example after generating them again. Study progress
// starts afresh, because the old marks belonged to the old cards.
// A copy of the list is stored, so later changes to the caller's array cannot affect it.
export function setFlashcards(flashcards) {
  session.flashcards = [...flashcards];
  session.study = createStudyProgress(session.flashcards);
  session.hasProgress = false;

  if (session.flashcards.length === 0) {
    clearSavedSession();
    isSaved = true;
    return;
  }
  isSaved = saveDeck(session.studyDocument, session.flashcards) && saveProgress(session.study);
}

// Stores new study progress (from studyProgress.js) and saves it.
export function updateStudy(study) {
  session.study = study;
  session.hasProgress = hasAnyMarks(study) || session.quiz !== null;
  if (isSaved) {
    isSaved = saveProgress(study);
  }
}

// Quiz mode will call this once the user has done something worth keeping.
export function recordProgress() {
  session.hasProgress = true;
}

// Called once when the page loads. Returns true if a saved session was restored.
// Anything that fails a check is deleted, so it cannot cause problems later.
export function restoreSavedSession() {
  const saved = loadSavedSession();
  if (!saved) {
    clearSavedSession();
    return false;
  }
  const { studyDocument, flashcards, study } = saved;
  if (!isValidSavedDocument(studyDocument) || !areValidSavedCards(flashcards, studyDocument.pageCount)) {
    clearSavedSession();
    return false;
  }
  if (!isValidStudyProgress(study, flashcards)) {
    clearSavedSession();
    return false;
  }

  session = {
    ...createEmptySession(),
    // The sample's text is part of the app, so it is restored in full. A PDF's text
    // was not saved, so its document has no pages; its cards keep their sources.
    studyDocument: studyDocument.isSample
      ? sampleDocument
      : { title: studyDocument.title, fileName: studyDocument.fileName, pageCount: studyDocument.pageCount, pages: [], isRestored: true },
    flashcards,
    study,
    hasProgress: hasAnyMarks(study),
  };
  isSaved = true;
  return true;
}

// ---------- Checking saved data ----------

function isValidSavedDocument(studyDocument) {
  return (
    studyDocument !== null &&
    typeof studyDocument === "object" &&
    typeof studyDocument.title === "string" &&
    typeof studyDocument.fileName === "string" &&
    Number.isInteger(studyDocument.pageCount) &&
    studyDocument.pageCount >= 1 &&
    typeof studyDocument.isSample === "boolean"
  );
}

function areValidSavedCards(flashcards, pageCount) {
  if (!Array.isArray(flashcards) || flashcards.length === 0) {
    return false;
  }
  const ids = new Set();
  return flashcards.every((card) => {
    const isText = (value) => typeof value === "string" && value.trim() !== "";
    const isPage = (value) => Number.isInteger(value) && value >= 1 && value <= pageCount;
    const isValid =
      card !== null &&
      typeof card === "object" &&
      isText(card.id) &&
      !ids.has(card.id) &&
      isText(card.question) &&
      isText(card.answer) &&
      isText(card.term) &&
      isText(card.sourceText) &&
      cardCategories.includes(card.category) &&
      isPage(card.startPage) &&
      isPage(card.endPage) &&
      card.endPage >= card.startPage &&
      Number.isFinite(card.qualityScore) &&
      Array.isArray(card.qualityNotes) &&
      card.qualityNotes.every((note) => typeof note === "string");
    ids.add(card.id);
    return isValid;
  });
}
