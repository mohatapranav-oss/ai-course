// Tests for js/generators/ruleBasedGenerator.js. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import { generateCards, generateCardsFromSentence } from "../js/generators/ruleBasedGenerator.js";

// Words the document capitalises mid-sentence (names). Empty unless a test needs one.
const context = { capitalisedWords: new Set(["Earth"]) };

// Runs one sentence through the rules and returns the main card (or undefined).
function cardFor(text, { fromBullet = false } = {}) {
  const cards = generateCardsFromSentence({ text, startPage: 3, endPage: 3, fromBullet }, context);
  return cards.at(-1);
}

function assertCard(text, category, question, answer) {
  const card = cardFor(text);
  assert.ok(card, `expected a card for: ${text}`);
  assert.equal(card.category, category);
  assert.equal(card.question, question);
  assert.equal(card.answer, answer);
  assert.equal(card.sourceText, text);
  assert.equal(card.startPage, 3);
}

// ---------- The examples given in the Milestone 3 request ----------

test("example: Young's modulus definition", () => {
  assertCard(
    "Young's modulus is the ratio of stress to strain within the linear elastic region of a material.",
    "definition",
    "What is Young's modulus?",
    "The ratio of stress to strain within the linear elastic region of a material."
  );
});

test("example: RAM acronym", () => {
  assertCard("RAM stands for Random Access Memory.", "acronym", "What does RAM stand for?", "Random Access Memory.");
});

test("example: SI unit of resistance", () => {
  assertCard(
    "The SI unit of electrical resistance is the ohm.",
    "fact",
    "What is the SI unit of electrical resistance?",
    "The ohm."
  );
});

// ---------- One test per kind of card ----------

test("definitions: 'is defined as', 'refers to' and 'is known as'", () => {
  assertCard(
    "Voltage is defined as the energy transferred per unit of charge.",
    "definition",
    "How is voltage defined?",
    "The energy transferred per unit of charge."
  );
  assertCard(
    "Impedance refers to the total opposition to alternating current.",
    "definition",
    "What does impedance refer to?",
    "The total opposition to alternating current."
  );
  assertCard(
    "The ratio of stress to strain is known as Young's modulus.",
    "definition",
    "What is the ratio of stress to strain known as?",
    "Young's modulus."
  );
});

test("scientific terminology written as 'Term: meaning'", () => {
  assertCard(
    "Resistance: the opposition a material offers to the flow of electric current.",
    "terminology",
    "What is meant by resistance?",
    "The opposition a material offers to the flow of electric current."
  );
  // Bullet points without a full stop are allowed for key terms.
  assert.equal(cardFor("Capacitance – the ability to store charge", { fromBullet: true }).question, "What is meant by capacitance?");
});

test("acronyms written in brackets, including hyphenated words", () => {
  const cards = generateCardsFromSentence(
    { text: "A light-emitting diode (LED) converts electrical energy into light.", startPage: 1, endPage: 1 },
    context
  );
  assert.equal(cards[0].question, "What does LED stand for?");
  assert.equal(cards[0].answer, "Light-emitting diode.");
  const cpu = generateCardsFromSentence(
    { text: "The central processing unit (CPU) is the part of a computer that executes instructions.", startPage: 1, endPage: 1 },
    context
  );
  assert.equal(cpu[0].answer, "Central processing unit.");
  assert.equal(cpu[1].question, "What is the central processing unit (CPU)?");
});

test("brackets that do not match the words before them are not acronyms", () => {
  const cards = generateCardsFromSentence(
    { text: "The sensor output (ADC) is sampled every second.", startPage: 1, endPage: 1 },
    context
  );
  assert.ok(!cards.some((card) => card.category === "acronym"));
});

test("laws and principles", () => {
  assertCard(
    "Hooke's law states that the extension of a spring is proportional to the applied force.",
    "law",
    "What does Hooke's law state?",
    "The extension of a spring is proportional to the applied force."
  );
  assertCard(
    "The principle of conservation of energy states that energy cannot be created or destroyed.",
    "law",
    "What does the principle of conservation of energy state?",
    "Energy cannot be created or destroyed."
  );
});

test("numerical facts keep their units and wording exactly", () => {
  assertCard(
    "The boiling point of water at sea level is 100 °C.",
    "numerical fact",
    "What is the boiling point of water at sea level?",
    "100 °C."
  );
  assertCard(
    "The acceleration due to gravity at the Earth's surface is approximately 9.81 m/s².",
    "numerical fact",
    "What is the acceleration due to gravity at the Earth's surface?",
    "Approximately 9.81 m/s²."
  );
  assertCard("Copper has a density of 8.96 g/cm³.", "numerical fact", "What is the density of copper?", "8.96 g/cm³.");
  assertCard("Power is measured in watts.", "fact", "What is power measured in?", "Watts.");
});

test("cause and effect", () => {
  assertCard("Friction causes heating in moving parts.", "cause and effect", "What does friction cause?", "Heating in moving parts.");
  assertCard(
    "Corrosion is caused by a reaction between a metal and oxygen.",
    "cause and effect",
    "What causes corrosion?",
    "A reaction between a metal and oxygen."
  );
  assertCard(
    "High temperatures lead to faster chemical reactions.",
    "cause and effect",
    "What do high temperatures lead to?",
    "Faster chemical reactions."
  );
});

test("comparisons", () => {
  assertCard(
    "Unlike a resistor, a capacitor stores energy in an electric field.",
    "comparison",
    "How does a capacitor differ from a resistor?",
    "A capacitor stores energy in an electric field."
  );
  assertCard(
    "The difference between AC and DC is that AC changes direction periodically.",
    "comparison",
    "What is the difference between AC and DC?",
    "AC changes direction periodically."
  );
});

test("processes", () => {
  assertCard(
    "Annealing involves heating a metal and cooling it slowly.",
    "process",
    "What does annealing involve?",
    "Heating a metal and cooling it slowly."
  );
  assertCard(
    "Resonance occurs when the driving frequency equals the natural frequency.",
    "process",
    "When does resonance occur?",
    "When the driving frequency equals the natural frequency."
  );
  assertCard(
    "Electrolysis is the process of splitting a compound using electricity.",
    "process",
    "What is electrolysis?",
    "The process of splitting a compound using electricity."
  );
});

test("other important facts: composition, use and dependence", () => {
  assertCard(
    "A series circuit consists of components connected along a single path.",
    "fact",
    "What does a series circuit consist of?",
    "Components connected along a single path."
  );
  assertCard(
    "A multimeter is used to measure voltage, current and resistance.",
    "fact",
    "What is a multimeter used for?",
    "To measure voltage, current and resistance."
  );
  assertCard("Bronze is made of copper and tin.", "fact", "What is bronze made of?", "Copper and tin.");
});

// ---------- Sentences that must NOT become cards ----------

test("vague subjects give no card", () => {
  for (const text of [
    "This is a very important idea for the exam.",
    "It is measured in volts.",
    "They are used to protect circuits.",
    "The main problem is the cost of the material.",
    "Another example is a capacitor.",
    "There are three types of beam.",
  ]) {
    assert.equal(cardFor(text), undefined, text);
  }
});

test("questions, fragments and headings give no card", () => {
  for (const text of [
    "What is the SI unit of force?",
    "The resistance of a wire increases with",
    "Stress and strain",
    "Figure 2: A simple series circuit",
    "Example: a simple beam",
  ]) {
    assert.equal(cardFor(text), undefined, text);
  }
});

test("linking words such as 'However,' are removed without changing the answer", () => {
  assertCard("However, steel is an alloy of iron and carbon.", "definition", "What is steel?", "An alloy of iron and carbon.");
});

test("capitals: ordinary words are lowered, names are kept", () => {
  assert.equal(cardFor("Electric current is the rate of flow of electric charge.").question, "What is electric current?");
  assert.equal(cardFor("A resistor is a component that limits current.").question, "What is a resistor?");
  assert.equal(cardFor("Ohm's law states that current is proportional to voltage.").question, "What does Ohm's law state?");
  assert.equal(cardFor("DC stands for direct current.").question, "What does DC stand for?");
});

test("bullet points get a slightly lower starting score", () => {
  const paragraph = cardFor("Stress is the internal force per unit area.");
  const bullet = cardFor("Stress is the internal force per unit area.", { fromBullet: true });
  assert.ok(bullet.qualityScore < paragraph.qualityScore);
});

test("generateCards reports progress and can be stopped", async () => {
  const sentences = Array.from({ length: 450 }, (_, index) => ({
    text: `Component${index} is a part that stores energy in field ${index}.`,
    startPage: 1,
    endPage: 1,
  }));
  const progress = [];
  const cards = await generateCards({ sentences, capitalisedWords: new Set() }, { onProgress: (done, total) => progress.push([done, total]) });
  assert.equal(cards.length, 450);
  assert.deepEqual(progress.at(-1), [450, 450]);
  assert.ok(progress.length >= 3);

  const controller = new AbortController();
  controller.abort();
  await assert.rejects(generateCards({ sentences, capitalisedWords: new Set() }, { signal: controller.signal }));
});
