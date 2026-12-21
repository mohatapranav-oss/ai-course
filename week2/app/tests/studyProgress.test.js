// Tests for js/studyProgress.js. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import {
  countMarks,
  createStudyProgress,
  flipCard,
  getActiveIds,
  getCurrentCardId,
  getMark,
  goToNext,
  goToPrevious,
  hasAnyMarks,
  isEveryCardReviewed,
  isFirstCard,
  isLastCard,
  isValidStudyProgress,
  markCard,
  restartStudy,
  returnToFirstCard,
  reviseCards,
  shuffleCards,
  showFullDeck,
  startRevision,
} from "../js/studyProgress.js";

const makeCards = (count) => Array.from({ length: count }, (_, index) => ({ id: `card-${index + 1}` }));
const cards = makeCards(5);

// Applies several steps in a row: apply(progress, goToNext, goToNext) moves twice.
const apply = (progress, ...steps) => steps.reduce((current, step) => step(current), progress);

test("a new session starts on the first card's question, with nothing marked", () => {
  const progress = createStudyProgress(cards);
  assert.equal(getCurrentCardId(progress), "card-1");
  assert.equal(progress.flipped, false);
  assert.deepEqual(countMarks(progress), { understood: 0, revision: 0, unreviewed: 5 });
});

test("flipping shows the answer, and flipping again shows the question", () => {
  const once = flipCard(createStudyProgress(cards));
  assert.equal(once.flipped, true);
  assert.equal(flipCard(once).flipped, false);
});

test("Next and Previous move one card and always show the question", () => {
  const progress = apply(createStudyProgress(cards), flipCard, goToNext);
  assert.equal(getCurrentCardId(progress), "card-2");
  assert.equal(progress.flipped, false);
  const back = apply(progress, flipCard, goToPrevious);
  assert.equal(getCurrentCardId(back), "card-1");
  assert.equal(back.flipped, false);
});

test("Previous does nothing on the first card, Next does nothing on the last", () => {
  const first = createStudyProgress(cards);
  assert.ok(isFirstCard(first));
  assert.equal(goToPrevious(first), first);
  const last = apply(first, goToNext, goToNext, goToNext, goToNext);
  assert.ok(isLastCard(last));
  assert.equal(getCurrentCardId(goToNext(last)), "card-5");
});

test("functions return new progress and never change the old one", () => {
  const progress = createStudyProgress(cards);
  const copy = structuredClone(progress);
  apply(progress, goToNext, flipCard, (p) => markCard(p, "card-1", "understood"), (p) => shuffleCards(p));
  assert.deepEqual(progress, copy);
});

test("marking a card several times counts it once", () => {
  let progress = createStudyProgress(cards);
  for (let i = 0; i < 4; i++) {
    progress = markCard(progress, "card-1", "understood");
  }
  assert.deepEqual(countMarks(progress), { understood: 1, revision: 0, unreviewed: 4 });
});

test("a card's mark can be changed, or cleared back to not yet reviewed", () => {
  let progress = markCard(createStudyProgress(cards), "card-2", "understood");
  progress = markCard(progress, "card-2", "revision");
  assert.equal(getMark(progress, "card-2"), "revision");
  assert.deepEqual(countMarks(progress), { understood: 0, revision: 1, unreviewed: 4 });
  progress = markCard(progress, "card-2", "unreviewed");
  assert.equal(getMark(progress, "card-2"), "unreviewed");
  assert.equal(hasAnyMarks(progress), false);
});

test("unknown cards and marks are ignored", () => {
  const progress = createStudyProgress(cards);
  assert.equal(markCard(progress, "card-99", "understood"), progress);
  assert.equal(hasAnyMarks(markCard(progress, "card-1", "brilliant")), false);
});

test("shuffling changes the order, keeps every card and keeps the marks", () => {
  let progress = markCard(createStudyProgress(cards), "card-3", "revision");
  progress = apply(progress, goToNext, goToNext);
  // A fixed "random" number makes the result predictable for the test.
  const shuffled = shuffleCards(progress, () => 0);
  assert.notDeepEqual(shuffled.order, progress.order);
  assert.deepEqual([...shuffled.order].sort(), [...progress.order].sort());
  assert.equal(getMark(shuffled, "card-3"), "revision");
  assert.equal(shuffled.position, 0);
  assert.equal(shuffled.flipped, false);
});

test("shuffling with Math.random produces every possible first card", () => {
  const firstCards = new Set();
  for (let i = 0; i < 200; i++) {
    firstCards.add(getCurrentCardId(shuffleCards(createStudyProgress(cards))));
  }
  assert.equal(firstCards.size, 5);
});

test("Return to first card keeps marks and order", () => {
  let progress = shuffleCards(markCard(createStudyProgress(cards), "card-2", "understood"), () => 0.5);
  progress = apply(progress, goToNext, goToNext, flipCard);
  const first = returnToFirstCard(progress);
  assert.equal(first.position, 0);
  assert.equal(first.flipped, false);
  assert.deepEqual(first.marks, progress.marks);
  assert.deepEqual(first.order, progress.order);
});

test("Restart study session clears marks, order and mode", () => {
  let progress = markCard(createStudyProgress(cards), "card-2", "revision");
  progress = apply(progress, (p) => shuffleCards(p, () => 0), startRevision);
  const restarted = restartStudy(cards);
  assert.deepEqual(restarted, createStudyProgress(cards));
  assert.equal(restarted.mode, "all");
  assert.deepEqual(countMarks(restarted).unreviewed, 5);
});

test("revision mode contains only cards marked Needs revision, in deck order", () => {
  let progress = createStudyProgress(cards);
  progress = markCard(progress, "card-4", "revision");
  progress = markCard(progress, "card-2", "revision");
  progress = markCard(progress, "card-1", "understood");
  const revision = startRevision(goToNext(progress));
  assert.equal(revision.mode, "revision");
  assert.deepEqual(getActiveIds(revision), ["card-2", "card-4"]);
  assert.equal(getCurrentCardId(revision), "card-2");
  assert.ok(isLastCard(goToNext(revision)));
});

test("revision mode is not started when no card needs revision", () => {
  const progress = createStudyProgress(cards);
  assert.equal(startRevision(progress), progress);
});

test("a card marked Understood during revision stays in the round", () => {
  let progress = startRevision(markCard(createStudyProgress(cards), "card-3", "revision"));
  progress = markCard(progress, "card-3", "understood");
  assert.deepEqual(getActiveIds(progress), ["card-3"]);
  assert.equal(countMarks(progress).understood, 1);
});

test("returning to the full deck stays on the same card", () => {
  let progress = markCard(createStudyProgress(cards), "card-2", "revision");
  progress = markCard(progress, "card-4", "revision");
  progress = apply(progress, startRevision, goToNext, showFullDeck);
  assert.equal(progress.mode, "all");
  assert.equal(getCurrentCardId(progress), "card-4");
});

test("the summary condition: every card has a mark", () => {
  let progress = createStudyProgress(cards);
  assert.equal(isEveryCardReviewed(progress), false);
  for (const card of cards) {
    progress = markCard(progress, card.id, card.id === "card-5" ? "revision" : "understood");
  }
  assert.equal(isEveryCardReviewed(progress), true);
  assert.deepEqual(countMarks(progress), { understood: 4, revision: 1, unreviewed: 0 });
});

test("a single-card deck: first and last at once, shuffle leaves it alone", () => {
  const one = makeCards(1);
  const progress = createStudyProgress(one);
  assert.ok(isFirstCard(progress) && isLastCard(progress));
  assert.equal(goToNext(progress), progress);
  assert.deepEqual(shuffleCards(progress).order, ["card-1"]);
});

test("an empty deck has no current card and nothing to review", () => {
  const progress = createStudyProgress([]);
  assert.equal(getCurrentCardId(progress), null);
  assert.equal(isEveryCardReviewed(progress), false);
  assert.ok(isValidStudyProgress(progress, []));
});

test("saved progress is accepted only if it fits the cards", () => {
  const good = markCard(createStudyProgress(cards), "card-1", "understood");
  assert.ok(isValidStudyProgress(good, cards));
  assert.ok(isValidStudyProgress(startRevision(markCard(good, "card-2", "revision")), cards));

  const broken = [
    null,
    "text",
    { ...good, order: ["card-1", "card-2"] }, // cards missing
    { ...good, order: ["card-1", "card-1", "card-2", "card-3", "card-4"] }, // repeated card
    { ...good, order: ["card-1", "card-2", "card-3", "card-4", "card-99"] }, // unknown card
    { ...good, position: 7 }, // past the end
    { ...good, position: -1 },
    { ...good, position: 1.5 },
    { ...good, mode: "sideways" },
    { ...good, mode: "revision", revisionIds: [] },
    { ...good, marks: { "card-1": "brilliant" } },
    { ...good, marks: { "card-99": "understood" } },
    { ...good, marks: ["understood"] },
    { ...good, flipped: "yes" },
  ];
  for (const progress of broken) {
    assert.equal(isValidStudyProgress(progress, cards), false, JSON.stringify(progress));
  }
});

test("revising chosen cards: marks them, keeps other marks, and studies only those", () => {
  let progress = markCard(createStudyProgress(cards), "card-1", "understood");
  progress = markCard(progress, "card-2", "understood");
  progress = markCard(progress, "card-5", "revision");
  const revised = reviseCards(progress, ["card-4", "card-2", "card-99"]);
  assert.equal(revised.mode, "revision");
  assert.deepEqual(getActiveIds(revised), ["card-2", "card-4"], "deck order, unknown ids ignored");
  assert.equal(getMark(revised, "card-2"), "revision", "a wrong answer overrides Understood");
  assert.equal(getMark(revised, "card-1"), "understood", "other marks are kept");
  assert.equal(getMark(revised, "card-5"), "revision");
  assert.equal(revised.position, 0);
  assert.ok(isValidStudyProgress(revised, cards));
  assert.equal(reviseCards(progress, []), progress);
});
