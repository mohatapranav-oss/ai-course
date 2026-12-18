// Tests for js/textCleaner.js. Run with "npm test" from the app folder.

import assert from "node:assert/strict";
import { test } from "node:test";
import { cleanDocument } from "../js/textCleaner.js";

// Builds a document from plain text, one string per page.
const documentFrom = (...pageTexts) => ({
  title: "Test",
  pages: pageTexts.map((text, index) => ({ pageNumber: index + 1, text })),
});

// Builds one page with layout, as pdfReader.js supplies it: [text, y, fontSize].
const pageWithLines = (pageNumber, lines) => ({
  pageNumber,
  text: lines.map(([text]) => text).join("\n"),
  lines: lines.map(([text, y, fontSize]) => ({ text, y, fontSize })),
});

const sentenceTexts = (cleaned) => cleaned.sentences.map((sentence) => sentence.text);

test("splits paragraphs into sentences and rejoins broken lines", () => {
  const cleaned = cleanDocument(
    documentFrom("Voltage is the energy transferred\nper unit of charge. Current is the rate of\nflow of charge.")
  );
  assert.deepEqual(sentenceTexts(cleaned), [
    "Voltage is the energy transferred per unit of charge.",
    "Current is the rate of flow of charge.",
  ]);
});

test("does not split at abbreviations, decimals or units", () => {
  const cleaned = cleanDocument(
    documentFrom("Metals, e.g. copper, conduct well. The value is 3.5 V. Water boils at 100 °C. Fig. 2 shows a circuit.")
  );
  assert.deepEqual(sentenceTexts(cleaned), [
    "Metals, e.g. copper, conduct well.",
    "The value is 3.5 V.",
    "Water boils at 100 °C.",
    "Fig. 2 shows a circuit.",
  ]);
});

test("keeps the original document unchanged", () => {
  const studyDocument = documentFrom("Stress is the force per unit area.\n\n7");
  const copy = structuredClone(studyDocument);
  cleanDocument(studyDocument);
  assert.deepEqual(studyDocument, copy);
});

test("removes page numbers and headers and footers repeated on many pages", () => {
  const page = (number, body) => `ENG1001 Fundamentals\n\n${body}\n\nWeek 3 notes\nPage ${number} of 4`;
  const cleaned = cleanDocument(
    documentFrom(
      page(1, "Stress is the internal force per unit area."),
      page(2, "Strain is the change in length divided by the original length."),
      page(3, "Ductility is the ability to deform before breaking."),
      page(4, "Hardness is the resistance to scratching.")
    )
  );
  const allText = cleaned.pages.map((page) => page.text).join(" ");
  assert.ok(!allText.includes("ENG1001"), "header removed");
  assert.ok(!allText.includes("Week 3 notes"), "footer removed");
  assert.ok(!allText.includes("Page"), "page numbers removed");
  assert.equal(cleaned.sentences.length, 4);
  assert.equal(cleaned.stats.removedPageNumbers, 4);
});

test("keeps a repeated line that is too long to be a header", () => {
  const body = "Remember that every measurement in this course must include a unit and an uncertainty.";
  const cleaned = cleanDocument(documentFrom(body, body, body));
  assert.equal(cleaned.sentences.length, 3);
});

test("does not remove headers from documents with fewer than three pages", () => {
  const cleaned = cleanDocument(documentFrom("Course notes\n\nA resistor limits current.", "Course notes\n\nA fuse protects circuits."));
  assert.equal(cleaned.stats.removedRepeatedLines, 0);
});

test("joins a sentence that continues onto the next page and records both pages", () => {
  const cleaned = cleanDocument(
    documentFrom("Some notes here.\n\nA transformer transfers energy between two", "circuits by induction. It has two coils.")
  );
  const sentence = cleaned.sentences.find((item) => item.text.startsWith("A transformer"));
  assert.equal(sentence.text, "A transformer transfers energy between two circuits by induction.");
  assert.equal(sentence.startPage, 1);
  assert.equal(sentence.endPage, 2);
  const next = cleaned.sentences.find((item) => item.text === "It has two coils.");
  assert.equal(next.startPage, 2);
});

test("rejoins hyphenated words, keeping the hyphen only for known hyphenated words", () => {
  const cleaned = cleanDocument(
    documentFrom("A transformer uses electro-\nmagnetic induction. The stress-strain curve is useful. Engineers draw a stress-\nstrain diagram.")
  );
  const text = sentenceTexts(cleaned).join(" ");
  assert.ok(text.includes("electromagnetic induction"));
  assert.ok(text.includes("a stress-strain diagram"));
});

test("detects headings from font size measured in the document itself", () => {
  // Two documents with different sizes: the rules are ratios, so both work.
  for (const scale of [1, 1.7]) {
    const cleaned = cleanDocument({
      title: "Test",
      pages: [
        pageWithLines(1, [
          ["Introduction to circuits", 700, 24 * scale],
          ["Voltage is the energy per unit charge and it", 660, 12 * scale],
          ["drives current around a circuit.", 660 - 15 * scale, 12 * scale],
          ["Current is the rate of flow of charge through", 660 - 40 * scale, 12 * scale],
          ["a conductor.", 660 - 55 * scale, 12 * scale],
        ]),
      ],
    });
    assert.deepEqual(
      cleaned.blocks.map((block) => block.type),
      ["heading", "paragraph", "paragraph"],
      `scale ${scale}`
    );
    assert.equal(cleaned.blocks[1].text, "Voltage is the energy per unit charge and it drives current around a circuit.");
  }
});

test("treats a short stand-alone line of body text as a heading, not part of a sentence", () => {
  const cleaned = cleanDocument({
    title: "Test",
    pages: [
      pageWithLines(1, [
        ["Key terms", 700, 12],
        ["Resistance is the opposition to current in a", 670, 12],
        ["circuit.", 655, 12],
        ["Capacitance is the ability to store charge in", 625, 12],
        ["an electric field.", 610, 12],
      ]),
    ],
  });
  assert.equal(cleaned.blocks[0].type, "heading");
  assert.equal(cleaned.sentences[0].text, "Resistance is the opposition to current in a circuit.");
});

test("skips reference lists until the next heading", () => {
  const cleaned = cleanDocument(
    documentFrom(
      "Notes\n\nOhm's law states that current is proportional to voltage.\n\nReferences\n\nSmith, J. (2020). Copper is a metal. Example Press.\n\nAppendix\n\nA fuse is a safety device that melts when the current is too high."
    )
  );
  const text = sentenceTexts(cleaned).join(" ");
  assert.ok(text.includes("Ohm's law"));
  assert.ok(!text.includes("Smith"));
  assert.ok(text.includes("A fuse is a safety device"));
});

test("keeps units, symbols and technical terms exactly as extracted", () => {
  const cleaned = cleanDocument(documentFrom("The acceleration due to gravity is approximately 9.81 m/s². The resistance is 10 kΩ ± 5%."));
  assert.deepEqual(sentenceTexts(cleaned), [
    "The acceleration due to gravity is approximately 9.81 m/s².",
    "The resistance is 10 kΩ ± 5%.",
  ]);
});

test("removes bullet markers and keeps each bullet separate", () => {
  const cleaned = cleanDocument(documentFrom("• Resistance: opposition to current flow\n• Voltage: energy per unit charge"));
  assert.deepEqual(sentenceTexts(cleaned), ["Resistance: opposition to current flow", "Voltage: energy per unit charge"]);
  assert.ok(cleaned.sentences.every((sentence) => sentence.fromBullet));
});

test("an empty document gives no sentences", () => {
  assert.equal(cleanDocument(documentFrom("", "  \n ")).sentences.length, 0);
  assert.equal(cleanDocument({ title: "Empty", pages: [] }).sentences.length, 0);
});
