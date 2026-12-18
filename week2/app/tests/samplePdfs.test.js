// Reads the sample PDFs with the app's own pdfReader.js and PDF.js, then makes
// flashcards from them. Run with "npm test".
// (PDF.js prints a few warnings about drawing pages in Node. They do not affect
// text extraction and do not appear in the browser.)

import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { createFlashcards } from "../js/flashcardPipeline.js";
import { readPdf } from "../js/pdfReader.js";

async function readSample(fileName) {
  const bytes = await readFile(new URL(`./sample-pdfs/${fileName}`, import.meta.url));
  const file = new File([bytes], fileName, { type: "application/pdf" });
  return readPdf(file, { onProgress() {}, signal: new AbortController().signal });
}

test("pdfReader still returns the original text, now with line layout", async () => {
  const studyDocument = await readSample("normal-notes.pdf");
  assert.equal(studyDocument.pageCount, 3);
  assert.ok(studyDocument.pages[0].text.startsWith("Electric circuits"));
  const heading = studyDocument.pages[0].lines[0];
  const body = studyDocument.pages[0].lines[1];
  assert.equal(heading.text, "Electric circuits");
  assert.ok(heading.fontSize > body.fontSize, "the heading is measured as larger");
  assert.ok(heading.y > body.y, "the heading is higher on the page");
});

test("lecture-notes.pdf: expected cards, pages and rejections", async () => {
  const studyDocument = await readSample("lecture-notes.pdf");
  const { cards, rejected, stats } = await createFlashcards(studyDocument);
  const byQuestion = new Map(cards.map((card) => [card.question, card]));

  // Headers, footers and page numbers removed; reference list skipped.
  assert.equal(stats.removedPageNumbers, 4);
  assert.equal(stats.removedRepeatedLines, 8);
  assert.ok(cards.every((card) => !/ENG1001|Week 3 lecture notes|Smith|Brown/.test(card.sourceText)));

  // A sentence split across pages 1 and 2, with "electro-" / "magnetic" rejoined.
  const transformer = byQuestion.get("What is a transformer?");
  assert.equal(transformer.answer, "A device that transfers electrical energy between two circuits through electromagnetic induction.");
  assert.deepEqual([transformer.startPage, transformer.endPage], [1, 2]);

  // Your three examples' patterns, with page numbers.
  assert.equal(byQuestion.get("What is Young's modulus?").startPage, 1);
  assert.equal(byQuestion.get("What does RAM stand for?").answer, "Random Access Memory.");
  assert.equal(byQuestion.get("What is the SI unit of electrical resistance?").answer, "The ohm.");

  // Units and symbols preserved.
  assert.equal(byQuestion.get("What is the acceleration due to gravity?").answer, "Approximately 9.81 m/s².");
  assert.equal(byQuestion.get("What is the mains voltage in Australia?").answer, "230 V.");

  // Similar answers, different concepts: both kept.
  assert.ok(byQuestion.has("What is a capacitor?") && byQuestion.has("What is an inductor?"));

  // Lost superscripts, equations and duplicates rejected.
  const reasons = rejected.map(({ card, reason }) => `${card.question} | ${reason}`);
  assert.ok(reasons.some((entry) => entry.startsWith("What is the speed of light in a vacuum?") && entry.includes("damaged")));
  assert.ok(reasons.some((entry) => entry.startsWith("What is the density of copper?") && entry.includes("damaged")));
  assert.ok(reasons.some((entry) => entry.startsWith("What does Ohm's law state?") && entry.includes("Equation")));
  assert.equal(rejected.filter(({ reason }) => reason.startsWith("Duplicate")).length, 2);

  // No cards from vague or unclear sentences.
  assert.ok(cards.every((card) => !/^(This|It|The main problem)/.test(card.sourceText)));
  assert.equal(cards.length, 22);
});

test("bullet-slides.pdf: short bullets give no cards", async () => {
  const { cards, stats } = await createFlashcards(await readSample("bullet-slides.pdf"));
  assert.equal(cards.length, 0);
  // Short bullets join into fragments such as "Key ideas Worked example",
  // but none is a complete sentence.
  assert.equal(stats.completeSentences, 0);
});

test("normal-notes.pdf from Milestone 2 gives a card for every sentence", async () => {
  const { cards } = await createFlashcards(await readSample("normal-notes.pdf"));
  assert.equal(cards.length, 8);
  assert.deepEqual(
    cards.map((card) => card.startPage),
    [1, 1, 1, 2, 2, 2, 3, 3]
  );
});
