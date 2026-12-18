// studySession.js: holds everything belonging to the PDF being studied.
// It lives in memory only. High scores must never be stored here: they will be
// saved separately in localStorage, so clearing a session cannot delete them.

function createEmptySession() {
  return {
    studyDocument: null,
    flashcards: [], // Filled in Milestone 3.
    quiz: null, // Filled in Milestone 5.
    hasProgress: false,
  };
}

let session = createEmptySession();

export function getSession() {
  return session;
}

// Starts again with a new document, so nothing from the old one can remain.
export function startSession(studyDocument) {
  session = { ...createEmptySession(), studyDocument };
}

export function clearSession() {
  session = createEmptySession();
}

// Study and quiz modes will call this once the user has done something worth keeping.
export function recordProgress() {
  session.hasProgress = true;
}
