// Run with "npm test" from the app folder.

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { clearSession, getSession, recordProgress, startSession } from "../js/studySession.js";

const firstDocument = { title: "First", pages: [{ pageNumber: 1, text: "First text" }] };
const secondDocument = { title: "Second", pages: [{ pageNumber: 1, text: "Second text" }] };

beforeEach(clearSession);

function fillSession() {
  startSession(firstDocument);
  getSession().flashcards = [{ id: "card-1" }];
  getSession().quiz = { correctCount: 3 };
  recordProgress();
}

test("a new session has no progress", () => {
  startSession(firstDocument);
  assert.equal(getSession().studyDocument, firstDocument);
  assert.equal(getSession().hasProgress, false);
});

test("clearing removes the document, flashcards, quiz and progress", () => {
  fillSession();
  clearSession();
  assert.deepEqual(getSession(), { studyDocument: null, flashcards: [], quiz: null, hasProgress: false });
});

test("replacing the document keeps nothing from the previous one", () => {
  fillSession();
  startSession(secondDocument);
  assert.deepEqual(getSession(), { studyDocument: secondDocument, flashcards: [], quiz: null, hasProgress: false });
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

  fillSession();
  clearSession();
});
