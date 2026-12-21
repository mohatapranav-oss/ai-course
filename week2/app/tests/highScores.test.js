// Tests for js/highScores.js. Run with "npm test".

import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";
import { getQuestionBank, getTopicFingerprint } from "../js/deckQuestions.js";
import { canSaveHighScores, createTopicFingerprint, getHighScore, recordStreak, useScoreStorageForTesting } from "../js/highScores.js";
import { createSampleFlashcards } from "../js/sampleDeck.js";

const scoresKey = "flashquiz.v1.highScores";

function createFakeStorage(entries = new Map()) {
  return {
    entries,
    getItem: (key) => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, String(value)),
    removeItem: (key) => entries.delete(key),
  };
}

let storage;
beforeEach(() => {
  storage = createFakeStorage();
  useScoreStorageForTesting(storage);
});
afterEach(() => useScoreStorageForTesting(null));

test("a high score is only replaced by a longer streak", () => {
  assert.equal(getHighScore("a"), 0);
  assert.equal(recordStreak("a", 0, 10), false, "zero is never a high score");
  assert.equal(recordStreak("a", 3, 10), true);
  assert.equal(recordStreak("a", 3, 10), false, "equal is not higher");
  assert.equal(recordStreak("a", 2, 10), false);
  assert.equal(getHighScore("a"), 3);
  assert.equal(recordStreak("a", 4, 10), true);
  assert.equal(getHighScore("a"), 4);
});

test("each topic has its own high score", () => {
  recordStreak("a", 5, 10);
  recordStreak("b", 2, 8);
  assert.equal(getHighScore("a"), 5);
  assert.equal(getHighScore("b"), 2);
  assert.equal(getHighScore("c"), 0);
  assert.equal(getHighScore("constructor"), 0, "built-in names are not scores");
});

test("high scores are still there when the app starts again", () => {
  recordStreak("a", 5, 10);
  useScoreStorageForTesting(createFakeStorage(storage.entries)); // a fresh start with the same saved data
  assert.equal(getHighScore("a"), 5);
});

test("another tab's higher score is not replaced by a lower one", () => {
  recordStreak("a", 2, 10);
  storage.entries.set(scoresKey, JSON.stringify({ version: 1, scores: { a: { best: 8, total: 10 }, b: { best: 1, total: 4 } } }));
  assert.equal(recordStreak("a", 3, 10), false);
  recordStreak("a", 9, 10);
  assert.equal(getHighScore("b"), 1, "other topics are kept");
});

test("damaged storage counts as no high scores, and can be used again", () => {
  for (const text of ["", "{not json", "null", "[]", "5", '{"version":1}', '{"version":1,"scores":null}', '{"version":2,"scores":{"a":{"best":3,"total":5}}}']) {
    storage.entries.set(scoresKey, text);
    assert.equal(getHighScore("a"), 0, text);
    assert.equal(recordStreak("a", 1, 5), true, text);
    assert.equal(getHighScore("a"), 1, text);
  }
});

test("impossible entries are ignored without losing the others", () => {
  const scores = {
    good: { best: 3, total: 5 }, tooHigh: { best: 9, total: 5 }, negative: { best: -1, total: 5 },
    text: { best: "4", total: 5 }, decimal: { best: 1.5, total: 5 }, missing: { best: 2 }, nothing: null,
  };
  storage.entries.set(scoresKey, JSON.stringify({ version: 1, scores }));
  for (const name of Object.keys(scores)) {
    assert.equal(getHighScore(name), name === "good" ? 3 : 0, name);
  }
});

test("missing, blocked or full storage: scores work until the page closes", () => {
  const fail = () => { throw new Error("blocked"); };
  const blocked = { getItem: fail, setItem: fail, removeItem: fail };
  const full = { getItem: () => null, setItem: fail, removeItem: () => {} };
  for (const broken of [null, blocked, full]) {
    useScoreStorageForTesting(broken);
    assert.equal(canSaveHighScores(), false);
    assert.equal(getHighScore("a"), 0);
    assert.equal(recordStreak("a", 2, 5), true);
    assert.equal(recordStreak("a", 2, 5), false);
    assert.equal(getHighScore("a"), 2);
  }
});

test("checking that storage works leaves nothing behind", () => {
  assert.equal(canSaveHighScores(), true);
  assert.equal(storage.entries.size, 0);
});

// ---------- Fingerprints ----------

const makeQuestions = (name, count) =>
  Array.from({ length: count }, (_, index) => ({ id: `q${index}`, question: `What is ${name} ${index}?`, correctAnswer: `Meaning ${index}.` }));

test("the same questions always give the same fingerprint, in any order and with any ids", () => {
  const questions = makeQuestions("voltage", 5);
  const expected = createTopicFingerprint(questions);
  assert.equal(createTopicFingerprint([...questions].reverse()), expected);
  assert.equal(createTopicFingerprint(questions.map((question, index) => ({ ...question, id: `other-${index}` }))), expected);
  assert.match(expected, /^t[0-9a-f]{28}$/);
});

test("different questions or answers give different fingerprints", () => {
  const questions = makeQuestions("voltage", 5);
  const changedAnswer = questions.map((question, index) => (index === 2 ? { ...question, correctAnswer: "Something else." } : question));
  const all = [questions, changedAnswer, questions.slice(1), makeQuestions("current", 5), []].map(createTopicFingerprint);
  assert.equal(new Set(all).size, all.length);
});

test("many topics give no accidental matches", () => {
  const all = new Set();
  for (let index = 0; index < 5000; index++) {
    all.add(createTopicFingerprint(makeQuestions(`topic ${index}`, 2)));
  }
  assert.equal(all.size, 5000);
});

test("opening the sample deck twice gives the same fingerprint", () => {
  assert.equal(getTopicFingerprint(createSampleFlashcards()), getTopicFingerprint(createSampleFlashcards()));
});

test("no document text is stored", () => {
  const cards = createSampleFlashcards();
  recordStreak(getTopicFingerprint(cards), 4, 21);
  assert.deepEqual([...storage.entries.keys()], [scoresKey]);
  const saved = storage.entries.get(scoresKey);
  assert.match(saved, /^\{"version":1,"scores":\{"t[0-9a-f]{28}":\{"best":4,"total":21\}\}\}$/);
  assert.ok(getQuestionBank(cards).questions.length > 0);
});
