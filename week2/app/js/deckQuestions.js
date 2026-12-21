// deckQuestions.js: the quiz questions and the topic fingerprint for a deck.
// Both take some work to calculate, so each is worked out once per deck.

import { createTopicFingerprint } from "./highScores.js";
import { createQuestionBank } from "./questionBank.js";

// A WeakMap forgets a deck's entry automatically once the deck is no longer used.
const banks = new WeakMap();
const fingerprints = new WeakMap();

export function getQuestionBank(flashcards) {
  if (!banks.has(flashcards)) {
    banks.set(flashcards, createQuestionBank(flashcards));
  }
  return banks.get(flashcards);
}

// Identifies the deck's high score (see highScores.js).
export function getTopicFingerprint(flashcards) {
  if (!fingerprints.has(flashcards)) {
    fingerprints.set(flashcards, createTopicFingerprint(getQuestionBank(flashcards).questions));
  }
  return fingerprints.get(flashcards);
}
