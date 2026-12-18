// End-to-end tests: text in, finished flashcards out. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import { createFlashcards } from "../js/flashcardPipeline.js";

const documentFrom = (...pageTexts) => ({
  title: "Test",
  pages: pageTexts.map((text, index) => ({ pageNumber: index + 1, text })),
});

const questions = (result) => result.cards.map((card) => card.question);

test("multi-page notes: every card has the right page and a unique id", async () => {
  const result = await createFlashcards(
    documentFrom(
      "Materials\n\nStress is the internal force acting per unit area of a material.",
      "Circuits\n\nRAM stands for Random Access Memory. The SI unit of electrical resistance is the ohm.",
      "Laws\n\nOhm's law states that the current through a resistor is proportional to the voltage across it."
    )
  );
  assert.deepEqual(
    result.cards.map((card) => [card.question, card.startPage]),
    [
      ["What is stress?", 1],
      ["What does RAM stand for?", 2],
      ["What is the SI unit of electrical resistance?", 2],
      ["What does Ohm's law state?", 3],
    ]
  );
  assert.deepEqual(result.cards.map((card) => card.id), ["card-1", "card-2", "card-3", "card-4"]);
});

test("every card has the agreed structure", async () => {
  const { cards } = await createFlashcards(documentFrom("Stress is the internal force acting per unit area of a material."));
  assert.deepEqual(Object.keys(cards[0]).sort(), [
    "answer",
    "category",
    "endPage",
    "id",
    "qualityNotes",
    "qualityScore",
    "question",
    "sourceText",
    "startPage",
    "term",
  ]);
});

test("every answer is copied from text on its stated page", async () => {
  const studyDocument = documentFrom(
    "Voltage is defined as the energy transferred per unit of charge. Friction causes heating in moving parts.",
    "A multimeter is used to measure voltage, current and resistance. Power is measured in watts."
  );
  const { cards } = await createFlashcards(studyDocument);
  assert.equal(cards.length, 4);
  for (const card of cards) {
    const pageText = studyDocument.pages[card.startPage - 1].text;
    const answer = card.answer.replace(/\.$/, "");
    assert.ok(pageText.toLowerCase().includes(answer.toLowerCase()), card.answer);
    assert.ok(pageText.includes(card.sourceText), card.sourceText);
  }
});

test("repeated headers and footers do not become cards or join sentences", async () => {
  const page = (number, body) => `ENG1001 Notes\n\n${body}\n\n${number}`;
  const result = await createFlashcards(
    documentFrom(
      page(1, "Stress is the internal force acting per unit area of a material."),
      page(2, "Strain is the ratio of the change in length to the original length."),
      page(3, "Ductility is the ability of a material to deform plastically before fracture.")
    )
  );
  assert.deepEqual(questions(result), ["What is stress?", "What is strain?", "What is ductility?"]);
  assert.ok(result.cards.every((card) => !card.sourceText.includes("ENG1001")));
});

test("duplicate statements give one card", async () => {
  const sentence = "Electric current is the rate of flow of electric charge.";
  const result = await createFlashcards(documentFrom(sentence, `Summary\n\n${sentence}`, "Electric current is the rate of flow of charge."));
  assert.deepEqual(questions(result), ["What is electric current?"]);
  assert.equal(result.cards[0].startPage, 1);
});

test("incomplete sentences give no cards", async () => {
  const result = await createFlashcards(
    documentFrom("The resistance of a wire increases with\n\nVoltage is defined as\n\nThe main types of beam are")
  );
  assert.equal(result.cards.length, 0);
});

test("an empty document gives no cards and no errors", async () => {
  const result = await createFlashcards(documentFrom(""));
  assert.equal(result.cards.length, 0);
  assert.equal(result.stats.completeSentences, 0);
});

test("text without educational statements gives no cards", async () => {
  const result = await createFlashcards(
    documentFrom(
      "Welcome to week five! Please bring a calculator to the tutorial. We will meet in room 3 on Friday. Good luck with your studies and see you soon."
    )
  );
  assert.equal(result.cards.length, 0);
  assert.ok(result.stats.sentences > 0);
});

test("equations are not turned into cards", async () => {
  const result = await createFlashcards(
    documentFrom("Ohm's law states that V = IR. Kinetic energy is given by E = ½mv². Newton's second law states that F = ma.")
  );
  assert.equal(result.cards.length, 0);
});

test("malicious HTML-like text is kept as plain text, never changed or run", async () => {
  const result = await createFlashcards(
    documentFrom("The <script> element is used to run JavaScript in a web page. The <img src=x onerror=alert(1)> tag is used to show images.")
  );
  // The cards hold the characters exactly; the page displays them with textContent.
  assert.equal(result.cards[0].question, "What is the <script> element used for?");
  assert.equal(result.cards[0].answer, "To run JavaScript in a web page.");
  assert.ok(result.cards.every((card) => typeof card.question === "string"));
});

test("a long document (300 pages) is processed in reasonable time", async () => {
  const pages = Array.from({ length: 300 }, (_, pageIndex) =>
    Array.from(
      { length: 20 },
      (_, index) => `Component${pageIndex * 20 + index} is a part that stores energy in field ${pageIndex * 20 + index}.`
    ).join(" ")
  );
  const started = Date.now();
  const result = await createFlashcards(documentFrom(...pages));
  const seconds = (Date.now() - started) / 1000;
  assert.equal(result.cards.length, 6000);
  assert.equal(result.cards.at(-1).startPage, 300);
  assert.ok(seconds < 10, `took ${seconds} s`);
});

test("generating twice gives identical cards", async () => {
  const studyDocument = documentFrom(
    "Stress is the internal force acting per unit area of a material. RAM stands for Random Access Memory.",
    "Unlike a resistor, a capacitor stores energy in an electric field."
  );
  const first = await createFlashcards(studyDocument);
  const second = await createFlashcards(studyDocument);
  assert.deepEqual(second.cards, first.cards);
});

test("generation can be stopped, for example when the PDF is removed", async () => {
  const controller = new AbortController();
  const pages = Array.from({ length: 50 }, () => "Stress is the internal force acting per unit area of a material. ".repeat(20));
  const generation = createFlashcards(documentFrom(...pages), { signal: controller.signal });
  controller.abort();
  await assert.rejects(generation, { name: "AbortError" });
});

test("the minimum quality score can be changed in the settings", async () => {
  const studyDocument = documentFrom("Friction causes heating in moving parts. Stress is the internal force acting per unit area of a material.");
  const normal = await createFlashcards(studyDocument);
  const strict = await createFlashcards(studyDocument, {
    settings: { ...(await import("../js/config.js")).flashcardSettings, minimumQualityScore: 90 },
  });
  assert.equal(normal.cards.length, 2);
  assert.deepEqual(questions(strict), ["What is stress?"]);
});
