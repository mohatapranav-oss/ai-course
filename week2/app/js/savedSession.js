// savedSession.js: keeps the current deck and study progress in sessionStorage,
// so refreshing the page does not lose them.
//
// sessionStorage belongs to one browser tab. It is kept on this device only, and is
// deleted when the tab is closed. Nothing here is sent anywhere.
// localStorage, which lasts after the tab closes, is only used by highScores.js.
//
// What is saved:
//   - document details: title, file name, page count, and whether it is the sample
//   - the flashcards, which already contain their source sentences and page numbers
//   - study progress: order, position, mode and marks
//   - the current or last quiz: its questions, options and every answer given
// What is NOT saved: the PDF file itself, and the PDF's full extracted text.
//
// Three separate entries are used. The deck is large but changes rarely; the progress
// and quiz are small but change on every click. Saving them separately keeps clicks fast.

const deckKey = "flashquiz.v1.deck";
const progressKey = "flashquiz.v1.progress";
const quizKey = "flashquiz.v1.quiz";
const savedVersion = 1;

// The storage to use. Tests replace it with a pretend storage.
let storage = findSessionStorage();

function findSessionStorage() {
  try {
    // Simply reading sessionStorage throws an error when the browser blocks it.
    return typeof sessionStorage === "undefined" ? null : sessionStorage;
  } catch {
    return null;
  }
}

export function useStorageForTesting(testStorage) {
  storage = testStorage;
}

// Each function returns true if it worked. Storage can fail when it is full, blocked
// by privacy settings, or missing, and the app must keep working in every case.

export function saveDeck(studyDocument, flashcards) {
  const deck = {
    version: savedVersion,
    studyDocument: {
      title: studyDocument.title,
      fileName: studyDocument.fileName,
      pageCount: studyDocument.pageCount,
      isSample: Boolean(studyDocument.isSample),
    },
    flashcards,
  };
  return writeEntry(deckKey, deck);
}

export function saveProgress(study) {
  // "flipped" is not saved: after a refresh the card shows its question.
  const { flipped, ...progress } = study;
  return writeEntry(progressKey, { version: savedVersion, study: progress });
}

// Saves the quiz, or removes the saved one when quiz is null.
export function saveQuiz(quiz) {
  if (quiz === null) {
    return removeEntries([quizKey]);
  }
  return writeEntry(quizKey, { version: savedVersion, quiz });
}

export function clearSavedSession() {
  return removeEntries([deckKey, progressKey, quizKey]);
}

function removeEntries(keys) {
  try {
    for (const key of keys) {
      storage?.removeItem(key);
    }
    return true;
  } catch {
    return false;
  }
}

// Returns { studyDocument, flashcards, study, quiz } or null. The data is checked by
// the caller (studySession.js) before it is used. quiz is null when none was saved
// or it cannot be read; the deck can still be restored without it.
export function loadSavedSession() {
  try {
    const deck = JSON.parse(storage?.getItem(deckKey) ?? "null");
    const progress = JSON.parse(storage?.getItem(progressKey) ?? "null");
    if (deck?.version !== savedVersion || progress?.version !== savedVersion) {
      return null;
    }
    return {
      studyDocument: deck.studyDocument,
      flashcards: deck.flashcards,
      study: { ...progress.study, flipped: false },
      quiz: loadSavedQuiz(),
    };
  } catch {
    // Unreadable data (for example, cut short or edited by hand) is treated as missing.
    return null;
  }
}

function loadSavedQuiz() {
  try {
    const saved = JSON.parse(storage?.getItem(quizKey) ?? "null");
    return saved?.version === savedVersion ? (saved.quiz ?? null) : null;
  } catch {
    return null;
  }
}

function writeEntry(key, value) {
  if (!storage) {
    return false;
  }
  try {
    storage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    // Usually the storage is full. Remove both entries, so that an OLDER deck or
    // progress can never be restored by mistake after a refresh.
    clearSavedSession();
    return false;
  }
}
