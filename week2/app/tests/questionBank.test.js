// Tests for js/questionBank.js. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import { areEquivalent, createQuestionBank, exclusionReasons, getAnswerKind, readNumber } from "../js/questionBank.js";
import { createSampleFlashcards, sampleCardsUnsuitableForQuiz } from "../js/sampleDeck.js";
import { keepLettersAndDigits } from "../js/textUtils.js";

let nextId = 1;
const card = (category, term, question, answer, sourceText = `${term} is ${answer}`, page = 1) => ({
  id: `card-${nextId++}`,
  category,
  term,
  question,
  answer,
  sourceText,
  startPage: page,
  endPage: page,
  qualityScore: 90,
  qualityNotes: [],
});
const definition = (term, answer) => card("definition", term, `What is ${term}?`, answer, `${term} is ${answer.toLowerCase()}`);

const sameText = (first, second) => keepLettersAndDigits(first) === keepLettersAndDigits(second);

// Checks every question in a bank: the rules that must hold for any deck.
function assertReliable(bank) {
  const ids = new Set();
  for (const question of bank.questions) {
    assert.ok(!ids.has(question.id), "unique id");
    ids.add(question.id);
    assert.equal(question.distractors.length, 3, question.question);
    const options = [question.correctAnswer, ...question.distractors];
    // Exactly one correct answer: no option repeats or is equivalent to another.
    for (let i = 0; i < options.length; i++) {
      for (let j = i + 1; j < options.length; j++) {
        assert.ok(!sameText(options[i], options[j]), `${question.question}: "${options[i]}" twice`);
        assert.ok(!areEquivalent(options[i], options[j]), `${question.question}: "${options[i]}" ≈ "${options[j]}"`);
      }
    }
    // The question does not give away its answer.
    assert.ok(!keepLettersAndDigits(question.question).includes(keepLettersAndDigits(question.correctAnswer)));
    assert.ok(question.sourceText && Number.isInteger(question.startPage) && question.cardId);
  }
}

test("the sample deck gives 21 reliable questions and leaves out the 3 unsuitable cards", () => {
  const bank = createQuestionBank(createSampleFlashcards());
  assert.equal(bank.questions.length, 21);
  assert.deepEqual(bank.excluded.map((entry) => entry.cardId), sampleCardsUnsuitableForQuiz);
  assert.ok(bank.excluded.every((entry) => entry.reason === exclusionReasons.fewDistractors));
  assertReliable(bank);
});

test("each question keeps a link to its flashcard, source text and page", () => {
  const cards = createSampleFlashcards();
  const { questions } = createQuestionBank(cards);
  for (const question of questions) {
    const original = cards.find((item) => item.id === question.cardId);
    assert.equal(question.question, original.question);
    assert.equal(question.correctAnswer, original.answer);
    assert.equal(question.sourceText, original.sourceText);
    assert.equal(question.startPage, original.startPage);
    assert.equal(question.id, `question-${original.id}`);
  }
});

test("definitions get other definitions as wrong answers", () => {
  const { questions } = createQuestionBank(createSampleFlashcards());
  const stress = questions.find((question) => question.cardId === "sample-1");
  const definitions = createSampleFlashcards().filter((item) => item.category === "definition").map((item) => item.answer);
  assert.ok(stress.distractors.every((text) => definitions.includes(text)));
});

test("units get other SI units, written in the same style", () => {
  const { questions } = createQuestionBank(createSampleFlashcards());
  const ohm = questions.find((question) => question.cardId === "sample-16");
  assert.equal(ohm.correctAnswer, "The ohm.");
  assert.ok(ohm.distractors.every((text) => /^The [a-z]+\.$/.test(text)), ohm.distractors.join(", "));
  // Units from the same area of science come first.
  assert.ok(ohm.distractors.includes("The volt."));
  const watts = questions.find((question) => question.cardId === "sample-24");
  assert.ok(watts.distractors.every((text) => /^[A-Z][a-z]+s\.$/.test(text)), watts.distractors.join(", "));
});

test("numbers get different values with the same unit and wording", () => {
  const { questions } = createQuestionBank(createSampleFlashcards());
  const gravity = questions.find((question) => question.cardId === "sample-7");
  for (const text of gravity.distractors) {
    assert.match(text, /^Approximately \d+(\.\d+)? m\/s²\.$/);
    assert.notEqual(readNumber(text).value, 9.81);
  }
});

test("the correct number is not always the middle value, which would give it away", () => {
  // Across the sample's numerical questions, the correct value appears in more than one rank.
  const { questions } = createQuestionBank(createSampleFlashcards());
  const ranks = new Set(
    questions
      .filter((question) => question.category === "numerical fact")
      .map((question) => {
        const values = [question.correctAnswer, ...question.distractors].map((text) => readNumber(text).value).sort((a, b) => a - b);
        return values.indexOf(readNumber(question.correctAnswer).value);
      })
  );
  assert.ok(ranks.size >= 2, [...ranks].join());
});

test("acronyms get expansions with the same first letters", () => {
  const { questions } = createQuestionBank(createSampleFlashcards());
  const ram = questions.find((question) => question.cardId === "sample-19");
  const initials = (text) => text.replace(/\.$/, "").split(/[\s-]+/).map((word) => word[0].toUpperCase()).join("");
  for (const text of ram.distractors) {
    assert.equal(initials(text), "RAM", text);
  }
});

test("duplicate and equivalent answers are never offered together", () => {
  const cards = [
    definition("friction", "A force that opposes motion between surfaces."),
    definition("drag", "A force that opposes motion between surfaces."), // same answer as friction
    definition("air resistance", "A force that opposes the motion between two surfaces."), // equivalent
    definition("weight", "The force of gravity acting on an object."),
    definition("tension", "The pulling force in a rope or cable."),
    definition("normal force", "The support force from a surface."),
  ];
  const bank = createQuestionBank(cards);
  assertReliable(bank);
  const friction = bank.questions.find((question) => question.cardId === cards[0].id);
  assert.ok(!friction.distractors.some((text) => areEquivalent(text, cards[0].answer)));
});

test("two cards about the same term never supply each other's wrong answers", () => {
  const cards = [
    definition("electric current", "The rate of flow of electric charge."),
    card("definition", "current", "What is current?", "The movement of charge past a point."),
    definition("voltage", "The energy transferred per unit of charge."),
    definition("power", "The rate at which energy is transferred."),
    definition("resistance", "The opposition to the flow of current."),
  ];
  const { questions } = createQuestionBank(cards);
  const current = questions.find((question) => question.cardId === cards[0].id);
  assert.ok(!current.distractors.includes(cards[1].answer));
});

test("a repeated question with a different answer is ambiguous: kept once, never cross-used", () => {
  const cards = [
    definition("capacitor", "A component that stores energy in an electric field."),
    definition("capacitor", "A device made of two plates separated by an insulator."),
    definition("resistor", "A component that limits current."),
    definition("inductor", "A component that stores energy in a magnetic field."),
    definition("diode", "A component that lets current flow one way."),
  ];
  const bank = createQuestionBank(cards);
  assert.equal(bank.questions.filter((question) => question.question === "What is capacitor?").length, 1);
  assert.deepEqual(bank.excluded, [{ cardId: cards[1].id, question: "What is capacitor?", reason: exclusionReasons.duplicate }]);
  const first = bank.questions.find((question) => question.cardId === cards[0].id);
  assert.ok(!first.distractors.includes(cards[1].answer));
});

test("an answer found in the question's own source sentence is never a wrong option", () => {
  const cards = [
    card("definition", "steel", "What is steel?", "An alloy of iron and carbon.", "Steel is an alloy of iron and carbon, and brass is an alloy of copper and zinc."),
    definition("brass", "An alloy of copper and zinc."),
    definition("bronze", "An alloy of copper and tin."),
    definition("solder", "An alloy used to join metals."),
    definition("pewter", "An alloy mainly of tin."),
  ];
  const { questions } = createQuestionBank(cards);
  const steel = questions.find((question) => question.cardId === cards[0].id);
  assert.ok(!steel.distractors.includes("An alloy of copper and zinc."));
});

test("cards without three reliable wrong answers are left out", () => {
  const cards = [
    card("law", "Ohm's law", "What does Ohm's law state?", "The current is proportional to the voltage."),
    definition("stress", "The force per unit area."),
    definition("strain", "The change in length divided by the original length."),
  ];
  const bank = createQuestionBank(cards);
  assert.equal(bank.questions.length, 0);
  assert.equal(bank.excluded.length, 3);
  assert.ok(bank.excluded.every((entry) => entry.reason === exclusionReasons.fewDistractors));
});

test("a question that contains its own answer is left out", () => {
  const cards = [
    card("fact", "ohm", "Is the ohm the unit of resistance?", "The ohm."),
    ...["stress", "strain", "power", "work"].map((term) => definition(term, `The meaning of ${term} in a sentence.`)),
  ];
  const bank = createQuestionBank(cards);
  assert.equal(bank.excluded.find((entry) => entry.cardId === cards[0].id).reason, exclusionReasons.revealsAnswer);
});

test("empty and small decks", () => {
  assert.deepEqual(createQuestionBank([]), { questions: [], excluded: [] });
  const bank = createQuestionBank([definition("stress", "The force per unit area.")]);
  assert.equal(bank.questions.length, 0);
});

test("ranges, powers of ten and unitless numbers are not changed by the number rule", () => {
  assert.equal(readNumber("Between 10 and 20 °C.").canVary, false);
  assert.equal(readNumber("3 × 10⁸ m/s.").canVary, false);
  assert.equal(readNumber("In 1905.").canVary, false);
  assert.equal(readNumber("230 V.").canVary, true);
  assert.deepEqual([readNumber("About 1,500 kg.").value, readNumber("About 1,500 kg.").unit], [1500, "kg"]);
});

test("answer kinds group like with like", () => {
  const kinds = Object.fromEntries(createSampleFlashcards().map((item) => [item.id, getAnswerKind(item)]));
  assert.equal(kinds["sample-1"], "description");
  assert.equal(kinds["sample-8"], "unit");
  assert.equal(kinds["sample-24"], "unit");
  assert.equal(kinds["sample-10"], "acronym");
  assert.equal(kinds["sample-17"], "number");
  assert.equal(kinds["sample-22"], "fact: used for");
});

test("the same deck always gives the same bank", () => {
  assert.deepEqual(createQuestionBank(createSampleFlashcards()), createQuestionBank(createSampleFlashcards()));
});

test("generated cards from the sample PDFs give reliable questions", async () => {
  const { createFlashcards } = await import("../js/flashcardPipeline.js");
  const { sampleDocument } = await import("../js/sampleDeck.js");
  const { cards } = await createFlashcards(sampleDocument);
  const bank = createQuestionBank(cards);
  assert.ok(bank.questions.length >= 15, `${bank.questions.length} questions`);
  assertReliable(bank);
});
