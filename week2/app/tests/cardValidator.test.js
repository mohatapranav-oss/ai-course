// Tests for js/cardValidator.js. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import { rejectionReasons, validateCards } from "../js/cardValidator.js";
import { flashcardSettings } from "../js/config.js";

const studyDocument = {
  title: "Test",
  pages: [
    { pageNumber: 1, text: "Stress is the internal force acting per unit area of a material.\nStress matters in design." },
    { pageNumber: 2, text: "A capacitor is a component that stores energy in an electric field. An inductor is a component that stores energy in a magnetic field. A transformer transfers energy between two" },
    { pageNumber: 3, text: "Header\ncircuits by induction. The speed of light is approximately 3.00 × 108 m/s. Ohm's law states that V = IR." },
  ],
};

// A valid card; each test changes one thing about it.
const goodCard = {
  category: "definition",
  term: "stress",
  question: "What is stress?",
  answer: "The internal force acting per unit area of a material.",
  sourceText: "Stress is the internal force acting per unit area of a material.",
  startPage: 1,
  endPage: 1,
  qualityScore: 100,
  qualityNotes: [],
};

function check(changes, settings = flashcardSettings) {
  return validateCards([{ ...goodCard, ...changes }], studyDocument, settings);
}

function assertRejected(changes, reason) {
  const result = check(changes);
  assert.equal(result.cards.length, 0, "card should be rejected");
  assert.equal(result.rejected[0].reason, reason);
}

test("a good card passes and keeps its fields", () => {
  const { cards, rejected } = check({});
  assert.equal(rejected.length, 0);
  assert.equal(cards[0].question, goodCard.question);
  assert.equal(cards[0].qualityScore, 100);
});

test("cards with missing or invalid fields are rejected", () => {
  assertRejected({ question: "" }, rejectionReasons.missingInformation);
  assertRejected({ question: "What is stress" }, rejectionReasons.missingInformation);
  assertRejected({ category: "guess" }, rejectionReasons.missingInformation);
  assertRejected({ startPage: 9, endPage: 9 }, rejectionReasons.missingInformation);
  assertRejected({ startPage: 2, endPage: 1 }, rejectionReasons.missingInformation);
});

test("another generator citing text that is not on the stated page is rejected", () => {
  // A stand-in for a future AI generator that invents or misplaces a source.
  assertRejected({ startPage: 2, endPage: 2 }, rejectionReasons.notOnPage);
  assertRejected(
    { sourceText: "Stress is the force that makes materials glow.", answer: "The force that makes materials glow." },
    rejectionReasons.notOnPage
  );
});

test("an answer not copied from its source is rejected (no invented answers)", () => {
  assertRejected({ answer: "Force divided by area, measured in pascals." }, rejectionReasons.answerNotInSource);
  // Only the first capital and final full stop may differ: this one passes.
  assert.equal(check({ answer: "the internal force acting per unit area of a material" }).cards.length, 1);
});

test("the answer-in-source rule can be switched off for a different generator", () => {
  const result = check(
    { answer: "Force per unit area.", question: "What is stress?" },
    { ...flashcardSettings, answerMustAppearInSource: false }
  );
  assert.equal(result.cards.length, 1);
});

test("a sentence spanning two pages is accepted when split across them, despite a header between", () => {
  const { cards } = check({
    category: "fact",
    term: "transformer",
    question: "What does a transformer transfer?",
    answer: "Energy between two circuits by induction.",
    sourceText: "A transformer transfers energy between two circuits by induction.",
    startPage: 2,
    endPage: 3,
  });
  assert.equal(cards.length, 1);
  assert.ok(cards[0].qualityNotes.includes("Sentence continues onto the next page"));
});

test("questions that give away their answer are rejected", () => {
  assertRejected(
    { question: "What is the internal force acting per unit area of a material called?", answer: "The internal force acting per unit area of a material." },
    rejectionReasons.revealsAnswer
  );
});

test("circular definitions are rejected", () => {
  assertRejected(
    {
      term: "stress",
      question: "What is stress?",
      answer: "Stress matters in design.",
      sourceText: "Stress matters in design.",
    },
    rejectionReasons.revealsAnswer
  );
});

test("unclear questions are rejected", () => {
  assertRejected({ question: "What is it used for?" }, rejectionReasons.unclearQuestion);
});

test("incomplete and over-long answers are rejected", () => {
  assertRejected(
    { answer: "The internal force acting per unit area of a.", sourceText: goodCard.sourceText },
    rejectionReasons.incomplete
  );
  assertRejected({ answer: "Stress." }, rejectionReasons.incomplete);
  const longSettings = { ...flashcardSettings, maxAnswerWords: 5 };
  assert.equal(check({}, longSettings).rejected[0].reason, rejectionReasons.tooLong);
});

test("equations and possibly damaged values are rejected", () => {
  assertRejected(
    {
      category: "law",
      term: "Ohm's law",
      question: "What does Ohm's law state?",
      answer: "V = IR.",
      sourceText: "Ohm's law states that V = IR.",
      startPage: 3,
      endPage: 3,
    },
    rejectionReasons.equation
  );
  assertRejected(
    {
      category: "numerical fact",
      term: "speed of light",
      question: "What is the speed of light?",
      answer: "Approximately 3.00 × 108 m/s.",
      sourceText: "The speed of light is approximately 3.00 × 108 m/s.",
      startPage: 3,
      endPage: 3,
    },
    rejectionReasons.damagedValue
  );
});

test("the damaged-value check spots lost superscripts but keeps proper units", () => {
  const damaged = (answer) => {
    const document = { title: "T", pages: [{ pageNumber: 1, text: `The value of the quantity is ${answer}` }] };
    const card = {
      ...goodCard,
      category: "numerical fact",
      term: "value of the quantity",
      question: "What is the value of the quantity?",
      answer,
      sourceText: `The value of the quantity is ${answer}`,
    };
    return validateCards([card], document, flashcardSettings).rejected[0]?.reason === rejectionReasons.damagedValue;
  };
  assert.equal(damaged("25 m2."), true);
  assert.equal(damaged("9.81 m/s2."), true);
  assert.equal(damaged("2.5 s-1."), true);
  assert.equal(damaged("3 x 108 m."), true);
  assert.equal(damaged("25 m²."), false);
  assert.equal(damaged("9.81 m/s²."), false);
  assert.equal(damaged("3.00 × 10^8 m/s."), false);
  assert.equal(damaged("230 V."), false);
});

test("citations are rejected", () => {
  const document = { title: "T", pages: [{ pageNumber: 1, text: "Stress is the internal force per unit area [12]." }] };
  const card = { ...goodCard, answer: "The internal force per unit area [12].", sourceText: "Stress is the internal force per unit area [12]." };
  assert.equal(validateCards([card], document, flashcardSettings).rejected[0].reason, rejectionReasons.citation);
});

test("cards that need a figure or earlier text are rejected", () => {
  const document = { title: "T", pages: [{ pageNumber: 1, text: "The output is the signal shown in Figure 3." }] };
  const card = {
    ...goodCard,
    term: "output",
    question: "What is the output?",
    answer: "The signal shown in Figure 3.",
    sourceText: "The output is the signal shown in Figure 3.",
  };
  assert.equal(validateCards([card], document, flashcardSettings).rejected[0].reason, rejectionReasons.needsContext);
});

test("the score falls for warning signs and the minimum score is configurable", () => {
  const card = { ...goodCard, qualityScore: 70 };
  assert.equal(validateCards([card], studyDocument, flashcardSettings).cards.length, 1);
  const strict = { ...flashcardSettings, minimumQualityScore: 80 };
  const result = validateCards([card], studyDocument, strict);
  assert.equal(result.cards.length, 0);
  assert.equal(result.rejected[0].reason, rejectionReasons.lowScore);
});

test("a term mentioned only once loses points, and the reason is recorded", () => {
  const capacitor = {
    ...goodCard,
    term: "capacitor",
    question: "What is a capacitor?",
    answer: "A component that stores energy in an electric field.",
    sourceText: "A capacitor is a component that stores energy in an electric field.",
    startPage: 2,
    endPage: 2,
  };
  const [card] = validateCards([capacitor], studyDocument, flashcardSettings).cards;
  assert.equal(card.qualityScore, 95);
  assert.deepEqual(card.qualityNotes, ["Term not mentioned elsewhere in the PDF"]);
});

test("exact and near-duplicates are removed, keeping the better card", () => {
  const document = {
    title: "T",
    pages: [
      { pageNumber: 1, text: "Electric current is the rate of flow of electric charge." },
      { pageNumber: 2, text: "Electric current is the rate of flow of charge. Electric current is the rate of flow of electric charge." },
    ],
  };
  const make = (answer, page, score) => ({
    ...goodCard,
    term: "electric current",
    question: "What is electric current?",
    answer,
    sourceText: `Electric current is ${answer.charAt(0).toLowerCase()}${answer.slice(1, -1)}.`,
    startPage: page,
    endPage: page,
    qualityScore: score,
  });
  const { cards, rejected } = validateCards(
    [
      make("The rate of flow of electric charge.", 1, 100),
      make("The rate of flow of electric charge.", 2, 100),
      make("The rate of flow of charge.", 2, 100),
    ],
    document,
    flashcardSettings
  );
  assert.equal(cards.length, 1);
  assert.equal(cards[0].startPage, 1, "the earliest of equally good cards is kept");
  assert.equal(rejected.filter((entry) => entry.reason === rejectionReasons.duplicate).length, 2);
});

test("cards about different concepts are kept even when their answers are similar", () => {
  const capacitor = {
    ...goodCard,
    term: "capacitor",
    question: "What is a capacitor?",
    answer: "A component that stores energy in an electric field.",
    sourceText: "A capacitor is a component that stores energy in an electric field.",
    startPage: 2,
    endPage: 2,
  };
  const inductor = {
    ...capacitor,
    term: "inductor",
    question: "What is an inductor?",
    answer: "A component that stores energy in a magnetic field.",
    sourceText: "An inductor is a component that stores energy in a magnetic field.",
  };
  assert.equal(validateCards([capacitor, inductor], studyDocument, flashcardSettings).cards.length, 2);
});

test("different questions about the same term are both kept", () => {
  const document = { title: "T", pages: [{ pageNumber: 1, text: "RAM stands for Random Access Memory. RAM is a type of memory that loses its data when power is removed." }] };
  const acronym = {
    ...goodCard,
    category: "acronym",
    term: "RAM",
    question: "What does RAM stand for?",
    answer: "Random Access Memory.",
    sourceText: "RAM stands for Random Access Memory.",
  };
  const definition = {
    ...goodCard,
    term: "RAM",
    question: "What is RAM?",
    answer: "A type of memory that loses its data when power is removed.",
    sourceText: "RAM is a type of memory that loses its data when power is removed.",
  };
  assert.equal(validateCards([acronym, definition], document, flashcardSettings).cards.length, 2);
});

test("validation keeps the document order of the cards", () => {
  const capacitor = {
    ...goodCard,
    term: "capacitor",
    question: "What is a capacitor?",
    answer: "A component that stores energy in an electric field.",
    sourceText: "A capacitor is a component that stores energy in an electric field.",
    startPage: 2,
    endPage: 2,
    qualityScore: 90,
  };
  const { cards } = validateCards([goodCard, capacitor], studyDocument, flashcardSettings);
  assert.deepEqual(cards.map((card) => card.term), ["stress", "capacitor"]);
});
