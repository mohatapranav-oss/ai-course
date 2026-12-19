// Tests for js/studySession.js and js/savedSession.js. Run with "npm test".

import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";
import { useStorageForTesting } from "../js/savedSession.js";
import { createSampleFlashcards, sampleDocument } from "../js/sampleDeck.js";
import { goToNext, markCard, shuffleCards, startRevision } from "../js/studyProgress.js";
import {
  clearSession,
  getSession,
  isSessionSaved,
  recordProgress,
  restoreSavedSession,
  setFlashcards,
  startSession,
  updateStudy,
} from "../js/studySession.js";

// A pretend sessionStorage that keeps entries in a Map, so tests can look inside it.
function createFakeStorage({ limit = Infinity } = {}) {
  const entries = new Map();
  return {
    entries,
    getItem: (key) => (entries.has(key) ? entries.get(key) : null),
    setItem: (key, value) => {
      if (value.length > limit) {
        throw new Error("QuotaExceededError");
      }
      entries.set(key, String(value));
    },
    removeItem: (key) => entries.delete(key),
  };
}

const firstDocument = { title: "First", fileName: "first.pdf", pageCount: 2, pages: [{ pageNumber: 1, text: "First text" }] };
const secondDocument = { title: "Second", fileName: "second.pdf", pageCount: 1, pages: [{ pageNumber: 1, text: "Second text" }] };

const makeCard = (number, page = 1) => ({
  id: `card-${number}`,
  category: "definition",
  term: `term ${number}`,
  question: `What is term ${number}?`,
  answer: `The meaning of term ${number}.`,
  sourceText: `Term ${number} is the meaning of term ${number}.`,
  startPage: page,
  endPage: page,
  qualityScore: 90,
  qualityNotes: ["Long term"],
});
const cards = [makeCard(1), makeCard(2, 2), makeCard(3)];

let storage;
beforeEach(() => {
  storage = createFakeStorage();
  useStorageForTesting(storage);
  clearSession();
});
afterEach(() => useStorageForTesting(null));

function studyFirstDocument() {
  startSession(firstDocument);
  setFlashcards(cards);
  updateStudy(markCard(getSession().study, "card-1", "understood"));
}

// ---------- The session in memory ----------

test("a new session has no progress", () => {
  startSession(firstDocument);
  assert.equal(getSession().studyDocument, firstDocument);
  assert.equal(getSession().hasProgress, false);
});

test("clearing removes the document, flashcards, study progress, quiz and progress flag", () => {
  studyFirstDocument();
  clearSession();
  assert.deepEqual(getSession(), { studyDocument: null, flashcards: [], study: null, quiz: null, hasProgress: false });
});

test("replacing the document keeps nothing from the previous one", () => {
  studyFirstDocument();
  startSession(secondDocument);
  assert.deepEqual(getSession(), { studyDocument: secondDocument, flashcards: [], study: null, quiz: null, hasProgress: false });
});

test("marking a card counts as progress; clearing every mark does not", () => {
  studyFirstDocument();
  assert.equal(getSession().hasProgress, true);
  updateStudy(markCard(getSession().study, "card-1", "unreviewed"));
  assert.equal(getSession().hasProgress, false);
  recordProgress();
  assert.equal(getSession().hasProgress, true);
});

test("generating again resets study progress", () => {
  studyFirstDocument();
  setFlashcards(cards);
  assert.deepEqual(getSession().study.marks, {});
  assert.equal(getSession().hasProgress, false);
});

test("clearing a session never touches localStorage, where high scores will live", (t) => {
  const original = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  // This stand-in fails the test if anything tries to use localStorage.
  const guard = new Proxy({}, { get: () => assert.fail("localStorage was used") });
  Object.defineProperty(globalThis, "localStorage", { value: guard, configurable: true });
  t.after(() => {
    if (original) {
      Object.defineProperty(globalThis, "localStorage", original);
    } else {
      delete globalThis.localStorage;
    }
  });

  studyFirstDocument();
  clearSession();
});

// ---------- Saving and restoring (page refresh) ----------

// Simulates a refresh: the memory is emptied, but sessionStorage is kept.
function refreshPage() {
  const savedEntries = new Map(storage.entries);
  clearSession(); // also empties storage...
  for (const [key, value] of savedEntries) {
    storage.entries.set(key, value); // ...so put the saved entries back, as a refresh would
  }
  return restoreSavedSession();
}

test("a refresh restores the deck, position, marks, shuffled order and mode", () => {
  studyFirstDocument();
  let study = shuffleCards(getSession().study, () => 0);
  study = markCard(study, "card-2", "revision");
  study = startRevision(study);
  updateStudy(study);
  const before = structuredClone(getSession());

  assert.equal(refreshPage(), true);
  const after = getSession();
  assert.deepEqual(after.flashcards, before.flashcards);
  assert.deepEqual(after.study, { ...before.study, flipped: false });
  assert.equal(after.hasProgress, true);
  assert.equal(after.studyDocument.fileName, "first.pdf");
  assert.equal(after.studyDocument.pageCount, 2);
});

test("a refreshed card shows its question again", () => {
  studyFirstDocument();
  updateStudy({ ...goToNext(getSession().study), flipped: true });
  refreshPage();
  assert.equal(getSession().study.position, 1);
  assert.equal(getSession().study.flipped, false);
});

test("the PDF file and its extracted text are not stored; only details and cards", () => {
  studyFirstDocument();
  const stored = [...storage.entries.values()].join("");
  assert.ok(!stored.includes("First text"), "page text not stored");
  assert.ok(stored.includes("first.pdf") && stored.includes("What is term 1?"));
  refreshPage();
  assert.deepEqual(getSession().studyDocument.pages, []);
  assert.equal(getSession().studyDocument.isRestored, true);
});

test("the sample deck is restored with its full text", () => {
  startSession(sampleDocument);
  setFlashcards(createSampleFlashcards());
  refreshPage();
  assert.equal(getSession().studyDocument, sampleDocument);
  assert.equal(getSession().flashcards.length, 24);
});

test("removing or replacing a PDF clears its stored data", () => {
  studyFirstDocument();
  assert.equal(storage.entries.size, 2);
  clearSession();
  assert.equal(storage.entries.size, 0);

  studyFirstDocument();
  startSession(secondDocument);
  assert.equal(storage.entries.size, 0);
  assert.equal(restoreSavedSession(), false);
});

test("a document without flashcards is not stored", () => {
  startSession(firstDocument);
  setFlashcards([]);
  assert.equal(storage.entries.size, 0);
});

test("invalid, damaged or outdated stored data is ignored and deleted", () => {
  const variants = [
    (deck, progress) => [deck.replace("{", "{{"), progress], // not valid JSON
    (deck, progress) => [deck.replace('"version":1', '"version":0'), progress], // older version
    (deck, progress) => [deck, progress.replace('"version":1', '"version":2')],
    (deck, progress) => [deck.replace('"startPage":2', '"startPage":9'), progress], // page beyond the document
    (deck, progress) => [deck.replace('"category":"definition"', '"category":"poem"'), progress],
    (deck, progress) => [deck, progress.replace('"position":0', '"position":40')],
    (deck, progress) => [deck, progress.replace('"understood"', '"genius"')],
    (deck, progress) => [deck.replace('"id":"card-2"', '"id":"card-1"'), progress], // repeated id
    (deck) => [deck, null], // progress missing
  ];
  for (const change of variants) {
    studyFirstDocument();
    const [deck, progress] = change(storage.entries.get("flashquiz.v1.deck"), storage.entries.get("flashquiz.v1.progress"));
    clearSession();
    storage.entries.set("flashquiz.v1.deck", deck);
    if (progress !== null) {
      storage.entries.set("flashquiz.v1.progress", progress);
    }
    assert.equal(restoreSavedSession(), false, change.toString());
    assert.equal(getSession().studyDocument, null);
    assert.equal(storage.entries.size, 0, "bad data deleted");
  }
});

test("stored text that looks like HTML comes back as plain text", () => {
  startSession(firstDocument);
  setFlashcards([{ ...makeCard(1), question: "What is <img src=x onerror=alert(1)>?" }]);
  refreshPage();
  // It stays a string; the study screen displays it with textContent.
  assert.equal(getSession().flashcards[0].question, "What is <img src=x onerror=alert(1)>?");
});

test("when storage is full, the app keeps working and no older data survives", () => {
  // A small storage, already holding an entry from an older deck.
  storage = createFakeStorage({ limit: 100 });
  useStorageForTesting(storage);
  startSession(secondDocument);
  storage.entries.set("flashquiz.v1.deck", "old deck");
  setFlashcards(cards); // too big for this storage
  assert.equal(isSessionSaved(), false);
  assert.equal(getSession().flashcards.length, 3, "cards still work in memory");
  assert.equal(storage.entries.size, 0, "the old entry was removed");
  updateStudy(markCard(getSession().study, "card-1", "understood"));
  assert.equal(getSession().hasProgress, true);
});

test("when storage is unavailable, everything still works in memory", () => {
  useStorageForTesting(null);
  studyFirstDocument();
  assert.equal(isSessionSaved(), false);
  assert.equal(getSession().study.marks["card-1"], "understood");
  assert.equal(restoreSavedSession(), false);
  clearSession();
});

test("storage that throws on every use does not break the app", () => {
  const throwing = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); }, removeItem() { throw new Error("blocked"); } };
  useStorageForTesting(throwing);
  studyFirstDocument();
  assert.equal(isSessionSaved(), false);
  assert.equal(restoreSavedSession(), false);
  clearSession();
});
