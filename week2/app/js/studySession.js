// studySession.js: holds everything belonging to the deck being studied.
// It keeps a copy in sessionStorage (through savedSession.js), so a refresh does not
// lose it. High scores must never be stored here: they will be saved separately in
// localStorage, so clearing a session cannot delete them.

import { cardCategories } from "./cardValidator.js";
import { isValidQuiz } from "./quizEngine.js";
import { clearSavedSession, loadSavedSession, saveDeck, saveProgress, saveQuiz } from "./savedSession.js";
import { sampleDocument } from "./sampleDeck.js";
import { createStudyProgress, hasAnyMarks, isValidStudyProgress } from "./studyProgress.js";

function createEmptySession() {
  return {
    studyDocument: null,
    flashcards: [], // Set by setFlashcards() after generation, or from the sample deck.
    study: null, // Study progress (see studyProgress.js), created with the flashcards.
    quiz: null, // The current or last quiz (see quizEngine.js), or null.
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
// and any quiz start afresh, because they belonged to the old cards.
// A copy of the list is stored, so later changes to the caller's array cannot affect it.
export function setFlashcards(flashcards) {
  session.flashcards = [...flashcards];
  session.study = createStudyProgress(session.flashcards);
  session.quiz = null;
  session.hasProgress = false;

  if (session.flashcards.length === 0) {
    clearSavedSession();
    isSaved = true;
    return;
  }
  // The quiz entry is removed first, so a quiz on the old cards can never be restored.
  isSaved = saveQuiz(null) && saveDeck(session.studyDocument, session.flashcards) && saveProgress(session.study);
}

// Stores new study progress (from studyProgress.js) and saves it.
export function updateStudy(study) {
  session.study = study;
  session.hasProgress = hasAnyMarks(study) || session.quiz !== null;
  if (isSaved) {
    isSaved = saveProgress(study);
  }
}

// Stores a new or changed quiz (from quizEngine.js) and saves it straight away, so
// a refresh can never undo an answer. An abandoned quiz is not kept: pass it, or
// null, to forget the quiz.
export function updateQuiz(quiz) {
  session.quiz = quiz === null || quiz.status === "abandoned" ? null : quiz;
  session.hasProgress = (session.study !== null && hasAnyMarks(session.study)) || session.quiz !== null;
  if (isSaved) {
    isSaved = saveQuiz(session.quiz);
  }
}

// Used when something worth keeping happened that has no other record.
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
  const { studyDocument, flashcards, study, quiz } = saved;
  if (!isValidSavedDocument(studyDocument) || !areValidSavedCards(flashcards, studyDocument.pageCount)) {
    clearSavedSession();
    return false;
  }
  if (!isValidStudyProgress(study, flashcards)) {
    clearSavedSession();
    return false;
  }

  // A quiz that does not fit these cards is dropped, but the deck is still restored.
  const isQuizUsable = quiz !== null && isValidQuiz(quiz, flashcards);
  if (!isQuizUsable) {
    saveQuiz(null);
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
    quiz: isQuizUsable ? quiz : null,
    hasProgress: hasAnyMarks(study) || isQuizUsable,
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
