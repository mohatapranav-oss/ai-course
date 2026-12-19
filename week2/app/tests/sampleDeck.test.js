// Tests for js/sampleDeck.js. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import { validateCards } from "../js/cardValidator.js";
import { flashcardSettings } from "../js/config.js";
import { createFlashcards } from "../js/flashcardPipeline.js";
import { createSampleFlashcards, sampleCardsUnsuitableForQuiz, sampleDocument } from "../js/sampleDeck.js";

test("the sample deck has 24 cards with unique ids", () => {
  const cards = createSampleFlashcards();
  assert.equal(cards.length, 24);
  assert.equal(new Set(cards.map((card) => card.id)).size, 24);
});

test("every sample card passes the same checks as generated cards", () => {
  const cards = createSampleFlashcards();
  const { cards: kept, rejected } = validateCards(cards, sampleDocument, flashcardSettings);
  assert.deepEqual(rejected, []);
  assert.equal(kept.length, 24);
});

test("the two cards alone in their category are among those unsuitable for quizzes", () => {
  const cards = createSampleFlashcards();
  const categoryCounts = new Map();
  for (const card of cards) {
    categoryCounts.set(card.category, (categoryCounts.get(card.category) ?? 0) + 1);
  }
  const loneCards = cards.filter((card) => categoryCounts.get(card.category) === 1).map((card) => card.id);
  assert.deepEqual(loneCards, ["sample-5", "sample-18"]);
  assert.ok(loneCards.every((id) => sampleCardsUnsuitableForQuiz.includes(id)));
  // Every other category has at least four cards: one answer plus three wrong options.
  for (const [category, count] of categoryCounts) {
    assert.ok(count === 1 || count >= 4, category);
  }
});

test("each call returns fresh copies, so the sample cannot be changed by accident", () => {
  const first = createSampleFlashcards();
  first[0].answer = "Changed";
  assert.notEqual(createSampleFlashcards()[0].answer, "Changed");
});

test("the rule-based generator finds most sample cards in the sample text", async () => {
  // A check of the generator on known text: it should find at least 20 of the 24
  // hand-written questions with the same answers.
  const generated = await createFlashcards(sampleDocument);
  const generatedPairs = new Set(generated.cards.map((card) => `${card.question} ${card.answer}`));
  const found = createSampleFlashcards().filter((card) => generatedPairs.has(`${card.question} ${card.answer}`));
  assert.ok(found.length >= 20, `found ${found.length} of 24`);
});
