// highScores.js: personal high scores for Unlimited Mode, kept in localStorage.
//
// localStorage lasts after the tab, the browser and the computer are closed, unlike
// the sessionStorage used by savedSession.js. It stays on this device.
//
// What is saved, for each topic:
//   fingerprint → { best: 7, total: 21 }
// "best" is the longest streak, and "total" the number of questions in the topic.
// No document text, file name or question is stored: the fingerprint is a one-way
// code worked out from the questions, and cannot be turned back into them.

import { keepLettersAndDigits } from "./textUtils.js";

const scoresKey = "flashquiz.v1.highScores";
const savedVersion = 1;

// The storage to use. Tests replace it with a pretend storage.
let storage = findLocalStorage();

// Scores that could not be saved. They keep the app working until the page closes.
const unsavedScores = new Map();

function findLocalStorage() {
  try {
    // Simply reading localStorage throws an error when the browser blocks it.
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

export function useScoreStorageForTesting(testStorage) {
  storage = testStorage;
  unsavedScores.clear();
}

// ---------- Recognising a topic ----------

// A short code that is always the same for the same set of quiz questions, whatever
// the PDF is called and whatever order the cards are in. Different questions give a
// different code, so each document, and the sample deck, has its own high score.
export function createTopicFingerprint(bankQuestions) {
  const lines = bankQuestions
    .map((question) => `${keepLettersAndDigits(question.question)}|${keepLettersAndDigits(question.correctAnswer)}`)
    .sort();
  const text = lines.join("\n");
  // Two differently seeded hashes make an accidental match extremely unlikely.
  return `t${hashText(text, 1)}${hashText(text, 2)}`;
}

// A hash mixes every character of a text into one number (this one is "cyrb53").
// It is for telling topics apart, not for security.
function hashText(text, seed) {
  let first = 0xdeadbeef ^ seed;
  let second = 0x41c6ce57 ^ seed;
  for (let index = 0; index < text.length; index++) {
    const code = text.charCodeAt(index);
    first = Math.imul(first ^ code, 2654435761);
    second = Math.imul(second ^ code, 1597334677);
  }
  first = Math.imul(first ^ (first >>> 16), 2246822507) ^ Math.imul(second ^ (second >>> 13), 3266489909);
  second = Math.imul(second ^ (second >>> 16), 2246822507) ^ Math.imul(first ^ (first >>> 13), 3266489909);
  const combined = 4294967296 * (2097151 & second) + (first >>> 0);
  return combined.toString(16).padStart(14, "0");
}

// ---------- Reading and saving ----------

// The high score for a topic, or 0 if there is none yet.
export function getHighScore(fingerprint) {
  const scores = readScores();
  const saved = Object.hasOwn(scores, fingerprint) ? scores[fingerprint].best : 0;
  return Math.max(saved, unsavedScores.get(fingerprint) ?? 0);
}

// Saves the streak if it beats the high score; otherwise changes nothing.
// Returns true when it is a new high score. The scores are read again each time, so
// another FlashQuiz tab's higher score is never replaced by a lower one.
export function recordStreak(fingerprint, streak, total) {
  if (!Number.isInteger(streak) || streak <= getHighScore(fingerprint)) {
    return false;
  }
  const scores = { ...readScores(), [fingerprint]: { best: streak, total } };
  try {
    storage.setItem(scoresKey, JSON.stringify({ version: savedVersion, scores }));
    unsavedScores.delete(fingerprint);
  } catch {
    // Storage is missing, blocked or full. Remember the score until the page closes.
    unsavedScores.set(fingerprint, streak);
  }
  return true;
}

// Tries a tiny write, because blocked or full storage only fails when it is used.
export function canSaveHighScores() {
  const testKey = `${scoresKey}.test`;
  try {
    storage.setItem(testKey, "1");
    storage.removeItem(testKey);
    return true;
  } catch {
    return false;
  }
}

// Returns only the entries that make sense. Someone could have edited the storage, or
// it could be damaged, so unreadable data counts as "no high scores" and one bad
// entry does not affect the others.
function readScores() {
  try {
    const saved = JSON.parse(storage.getItem(scoresKey) ?? "null");
    if (saved?.version !== savedVersion || saved.scores === null || typeof saved.scores !== "object") {
      return {};
    }
    return Object.fromEntries(Object.entries(saved.scores).filter(([, entry]) => isValidEntry(entry)));
  } catch {
    return {};
  }
}

function isValidEntry(entry) {
  return (
    entry !== null &&
    typeof entry === "object" &&
    Number.isInteger(entry.best) &&
    Number.isInteger(entry.total) &&
    entry.best >= 1 &&
    entry.best <= entry.total
  );
}
