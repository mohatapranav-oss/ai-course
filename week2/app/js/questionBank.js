// questionBank.js: turns flashcards into multiple-choice questions.
//
// Each question has one correct answer (the card's own answer) and three wrong
// answers, called distractors. A question is only kept if three RELIABLE distractors
// can be found: wrong for certain, different from each other, and believable.
// Accuracy comes before quantity, so cards without them are left out of quizzes
// (they stay in study mode).
//
// Where distractors come from:
//   1. Other flashcards whose answers are the same kind of thing. A definition gets
//      other definitions; a unit gets other units; a name gets other names.
//   2. Rules, for kinds of answer where wrong options can be made safely:
//        - a number with a unit: the same value multiplied or divided ("230 V" → "23 V")
//        - an SI unit: other SI units ("The ohm." → "The volt.")
//        - an acronym: the expansion with one word swapped for another word starting
//          with the same letter ("Random Access Memory" → "Random Access Module")
//
// The rules use a "seeded" random choice: the same card always gets the same
// distractors, which keeps the bank predictable and testable. The quiz engine
// shuffles the order of the options separately, every time a quiz starts.

import { quizSettings } from "./config.js";
import { capitaliseFirstLetter, getImportantWords, keepLettersAndDigits, measureOverlap } from "./textUtils.js";

export const exclusionReasons = {
  fewDistractors: "Not enough reliable wrong answers could be found",
  revealsAnswer: "The question contains its own answer",
  duplicate: "It asks the same question as another card",
};

// Returns { questions, excluded }. Each question:
//   { id, cardId, category, question, correctAnswer, distractors: [3 strings],
//     sourceText, startPage, endPage }
// Each excluded entry: { cardId, question, reason }.
export function createQuestionBank(flashcards, settings = quizSettings) {
  const entries = flashcards.map(describeCard);
  const questions = [];
  const excluded = [];
  const askedQuestions = new Set();

  for (const entry of entries) {
    const { card } = entry;
    const exclude = (reason) => excluded.push({ cardId: card.id, question: card.question, reason });

    const questionKey = keepLettersAndDigits(card.question);
    if (askedQuestions.has(questionKey)) {
      exclude(exclusionReasons.duplicate);
      continue;
    }
    if (keepLettersAndDigits(card.question).includes(keepLettersAndDigits(card.answer))) {
      exclude(exclusionReasons.revealsAnswer);
      continue;
    }

    const distractors = chooseDistractors(entry, entries, settings);
    if (distractors.length < settings.distractorsPerQuestion) {
      exclude(exclusionReasons.fewDistractors);
      continue;
    }

    askedQuestions.add(questionKey);
    questions.push({
      id: `question-${card.id}`,
      cardId: card.id,
      category: card.category,
      question: card.question,
      correctAnswer: card.answer,
      distractors,
      sourceText: card.sourceText,
      startPage: card.startPage,
      endPage: card.endPage,
    });
  }
  return { questions, excluded };
}

// ---------- What kind of answer does a card have? ----------

// Facts about each card that the distractor rules need, worked out once.
function describeCard(card) {
  return {
    card,
    kind: getAnswerKind(card),
    answerWords: getImportantWords(card.answer),
    termWords: getImportantWords(card.term),
    questionWords: getImportantWords(card.question),
    number: readNumber(card.answer),
  };
}

// Two answers are only compared if they are the same kind of thing.
export function getAnswerKind(card) {
  const question = card.question;
  if (card.category === "acronym") {
    return "acronym";
  }
  if (/\b(?:SI unit|units? (?:of|for)|measured in)\b/i.test(question)) {
    return "unit";
  }
  if (/\d/.test(card.answer)) {
    return "number";
  }
  if (/\b(?:known as|called|termed)\?$/.test(question)) {
    return "name";
  }
  if (["definition", "terminology", "process"].includes(card.category) && isDescriptionQuestion(question)) {
    return "description";
  }
  if (card.category === "fact") {
    // Facts are grouped by the shape of their question, such as "What is X used for?".
    const ending = question.match(/\b(used for|consist of|made (?:of|from|up of)|depend (?:on|upon)|(?:related|connected|equal|proportional) to)\?$/);
    return `fact: ${ending ? ending[1] : "other"}`;
  }
  // Laws, causes, comparisons and processes: grouped by category and question word.
  return `${card.category}: ${question.split(" ")[0]}`;
}

function isDescriptionQuestion(question) {
  return /^(?:What (?:is|are)\b(?!.*\b(?:known as|called|termed)\?$)|How (?:is|are|can) .+ defined\?$|What (?:does|do) .+ refer to\?$)/.test(question);
}

// ---------- Choosing distractors ----------

function chooseDistractors(entry, entries, settings) {
  const random = createSeededRandom(entry.card.id);
  const fromCards = rankCardCandidates(entry, entries, settings);
  let candidates;

  switch (entry.kind) {
    case "acronym":
      // Other acronyms' expansions start with the wrong letters, so they are easy
      // to rule out. Swapping one word keeps the right letters, which is fairer.
      candidates = makeAcronymVariants(entry.card, random);
      break;
    case "unit": {
      const siCandidates = makeUnitVariants(entry.card.answer, entries);
      candidates = siCandidates ?? fromCards;
      break;
    }
    case "number":
      candidates = [...fromCards.filter((text) => readNumber(text)?.unit === entry.number?.unit), ...makeNumberVariants(entry.card.answer, entry.number, random)];
      break;
    case "name":
      candidates = [...fromCards, ...termsAsNames(entry, entries, settings)];
      break;
    default:
      candidates = fromCards;
  }

  // Keep the first candidates that differ clearly from the answer and from each other.
  const chosen = [];
  for (const text of candidates) {
    if (chosen.length === settings.distractorsPerQuestion) {
      break;
    }
    const isClearlyDifferent = [entry.card.answer, ...chosen].every((other) => !areEquivalent(text, other, settings));
    if (isClearlyDifferent && !echoesQuestion(text, entry.card.question)) {
      chosen.push(text);
    }
  }
  return chosen;
}

// Other cards' answers of the same kind, most believable first.
function rankCardCandidates(entry, entries, settings) {
  const scored = [];
  entries.forEach((other, index) => {
    if (other === entry || other.kind !== entry.kind || !isSafeDistractorCard(entry, other, settings)) {
      return;
    }
    scored.push({ text: other.card.answer, score: scoreSimilarity(entry, other), index });
  });
  // Highest score first; equal scores keep the deck's order.
  scored.sort((a, b) => b.score - a.score || a.index - b.index);
  return scored.map((candidate) => candidate.text);
}

// A card's answer must never be offered as wrong when it could in fact be right.
function isSafeDistractorCard(entry, other, settings) {
  const { card } = entry;
  // Two cards about the same thing ("What is current?" asked twice) could both be right.
  if (areSimilarTerms(entry.termWords, other.termWords, card.term, other.card.term)) {
    return false;
  }
  // Equivalent questions with different answers are ambiguous.
  if (measureOverlap(entry.questionWords, other.questionWords) >= settings.equivalentQuestionSimilarity) {
    return false;
  }
  // If the other answer appears in this card's own source sentence, it may be true too.
  if (keepLettersAndDigits(card.sourceText).includes(keepLettersAndDigits(other.card.answer))) {
    return false;
  }
  return true;
}

function areSimilarTerms(firstWords, secondWords, firstTerm, secondTerm) {
  const first = keepLettersAndDigits(firstTerm);
  const second = keepLettersAndDigits(secondTerm);
  if (first === second || first.includes(second) || second.includes(first)) {
    return true;
  }
  return measureOverlap(firstWords, secondWords) >= 0.5;
}

// Higher scores for answers that look like the correct one: same category, same
// first word ("A ...", "The ..."), similar length, a related topic, a nearby page.
function scoreSimilarity(entry, other) {
  const answer = entry.card.answer;
  const otherAnswer = other.card.answer;
  const firstWord = (text) => text.split(" ")[0].toLowerCase();
  const answerLength = answer.split(" ").length;
  const otherLength = otherAnswer.split(" ").length;

  let score = 0;
  if (entry.card.category === other.card.category) score += 3;
  if (firstWord(answer) === firstWord(otherAnswer)) score += 2;
  score += 2 * (1 - Math.abs(answerLength - otherLength) / Math.max(answerLength, otherLength));
  score += 2 * measureOverlap(entry.answerWords, other.answerWords);
  if (Math.abs(entry.card.startPage - other.card.startPage) <= 1) score += 1;
  return score;
}

// Two answers are "equivalent" when they are the same apart from small words, or
// one contains all the important words of the other ("Heating" and "Heating in
// moving parts"). Equivalent answers can never be offered side by side.
export function areEquivalent(first, second, settings = quizSettings) {
  const firstLetters = keepLettersAndDigits(first);
  const secondLetters = keepLettersAndDigits(second);
  if (firstLetters === secondLetters) {
    return true;
  }
  const firstNumber = readNumber(first);
  const secondNumber = readNumber(second);
  if (firstNumber && secondNumber) {
    // Different values are different answers, even if the words match.
    return firstNumber.value === secondNumber.value && firstNumber.unit === secondNumber.unit;
  }
  const firstWords = getImportantWords(first);
  const secondWords = getImportantWords(second);
  if (firstWords.size === 0 || secondWords.size === 0) {
    return false;
  }
  const isSubset = (small, large) => [...small].every((word) => large.has(word));
  return (
    isSubset(firstWords, secondWords) ||
    isSubset(secondWords, firstWords) ||
    measureOverlap(firstWords, secondWords) >= settings.equivalentAnswerSimilarity
  );
}

// A wrong option should not just repeat words from the question.
function echoesQuestion(text, question) {
  return keepLettersAndDigits(question).includes(keepLettersAndDigits(text));
}

// For "What is ... known as?" questions: the terms of other cards make good wrong names.
function termsAsNames(entry, entries, settings) {
  return entries
    .filter((other) => other !== entry && other.kind === "description" && isSafeDistractorCard(entry, other, settings))
    // The description in the question must not also describe this term.
    .filter((other) => measureOverlap(entry.questionWords, other.answerWords) < 0.5)
    .map((other) => formatLikeAnswer(capitaliseFirstLetter(other.card.term)));
}

function formatLikeAnswer(text) {
  return /[.!?]$/.test(text) ? text : `${text}.`;
}

// ---------- Rule-made distractors: numbers ----------

// Reads the first number in an answer and the unit after it.
// "Approximately 9.81 m/s²." gives { value: 9.81, text: "9.81", unit: "m/s²", ... }.
// Returns null for answers without a number, and for ranges and powers of ten,
// which cannot be changed safely.
export function readNumber(text) {
  const match = text.match(/(?<![\d.,])(\d[\d,]*(?:\.\d+)?)(?:\s?([^\s\d.,;]\S*))?/);
  if (!match) {
    return null;
  }
  const isRange = /\d\s*(?:-|–|to|and)\s*\d/.test(text);
  const isPowerOfTen = /[×x]\s?10/.test(text);
  return {
    value: Number(match[1].replace(/,/g, "")),
    text: match[1],
    unit: (match[2] ?? "").replace(/[.,;]+$/, ""),
    index: match.index,
    canVary: Boolean(match[2]) && !isRange && !isPowerOfTen,
  };
}

// The correct value multiplied or divided by a factor, keeping the wording and unit.
// The factors are mixed differently for each card, so the correct answer is not
// always the middle value, which would give it away.
function makeNumberVariants(answer, number, random) {
  if (!number?.canVary) {
    return [];
  }
  const variants = [];
  for (const factor of shuffle([0.1, 0.2, 0.5, 2, 5, 10], random)) {
    const formatted = formatNumberLike(number.value * factor, number.text);
    if (formatted && Number(formatted.replace(/,/g, "")) !== number.value) {
      // Put the new value in place of the original one, keeping the rest of the answer.
      variants.push(answer.slice(0, number.index) + formatted + answer.slice(number.index + number.text.length));
    }
  }
  return variants;
}

// Rounds to the same number of significant figures as the original (at least two),
// so "9.81" becomes "98.1" or "1.96", not "1.9620000000000002".
function formatNumberLike(value, originalText) {
  const digits = originalText.replace(/[,.]/g, "").replace(/^0+/, "");
  const significant = Math.min(4, Math.max(2, digits.replace(/0+$/, "").length));
  const rounded = Number(value.toPrecision(significant));
  const text = String(rounded);
  if (/e/i.test(text) || rounded === 0) {
    return null;
  }
  return originalText.includes(",") ? rounded.toLocaleString("en-AU") : text;
}

// ---------- Rule-made distractors: SI units ----------

// [singular, plural, area of science]
const siUnits = [
  ["newton", "newtons", "mechanics"],
  ["pascal", "pascals", "mechanics"],
  ["joule", "joules", "energy"],
  ["watt", "watts", "energy"],
  ["volt", "volts", "electricity"],
  ["ampere", "amperes", "electricity"],
  ["ohm", "ohms", "electricity"],
  ["coulomb", "coulombs", "electricity"],
  ["farad", "farads", "electricity"],
  ["henry", "henries", "electricity"],
  ["siemens", "siemens", "electricity"],
  ["tesla", "teslas", "magnetism"],
  ["weber", "webers", "magnetism"],
  ["hertz", "hertz", "waves"],
  ["kelvin", "kelvins", "heat"],
  ["metre", "metres", "mechanics"],
  ["kilogram", "kilograms", "mechanics"],
  ["second", "seconds", "mechanics"],
];

// Recognises answers such as "The ohm.", "Watts." or "the newton".
function findSiUnit(answer) {
  const match = answer.trim().match(/^(the )?(\p{L}+)\.?$/iu);
  if (!match) {
    return null;
  }
  const word = match[2].toLowerCase();
  const unit = siUnits.find(([singular, plural]) => word === singular || word === plural);
  if (!unit) {
    return null;
  }
  return {
    unit,
    hasThe: Boolean(match[1]),
    isPlural: word === unit[1] && word !== unit[0],
    isCapitalised: /^\p{Lu}/u.test(answer.trim()),
    endsWithStop: answer.trim().endsWith("."),
  };
}

// Every quantity has exactly one SI unit, so any other SI unit is certainly wrong.
// Units from the same area of science come first, then units used elsewhere in the deck.
function makeUnitVariants(answer, entries) {
  const found = findSiUnit(answer);
  if (!found) {
    return null;
  }
  const inDeck = new Set(entries.map((entry) => findSiUnit(entry.card.answer)?.unit[0]).filter(Boolean));
  const others = siUnits
    .filter((unit) => unit !== found.unit)
    .map((unit, index) => ({ unit, score: (unit[2] === found.unit[2] ? 4 : 0) + (inDeck.has(unit[0]) ? 2 : 0), index }))
    .sort((a, b) => b.score - a.score || a.index - b.index);

  return others.map(({ unit }) => {
    let word = found.isPlural ? unit[1] : unit[0];
    if (found.hasThe) {
      word = `${found.isCapitalised ? "The" : "the"} ${word}`;
    } else if (found.isCapitalised) {
      word = capitaliseFirstLetter(word);
    }
    return found.endsWithStop ? `${word}.` : word;
  });
}

// ---------- Rule-made distractors: acronyms ----------

// Common technical words, by first letter, used to make believable wrong expansions.
const wordsByLetter = {
  a: ["Analog", "Automatic", "Active", "Advanced", "Array", "Access", "Application"],
  b: ["Binary", "Bus", "Basic", "Battery", "Board", "Bridge"],
  c: ["Control", "Central", "Circuit", "Current", "Computer", "Code", "Cycle"],
  d: ["Digital", "Data", "Direct", "Device", "Display", "Dynamic", "Drive"],
  e: ["Electronic", "Electric", "Energy", "External", "Engine", "Error"],
  f: ["Frequency", "Field", "Fixed", "Flow", "Function", "Fast"],
  g: ["General", "Graphic", "Ground", "Gate", "Global"],
  h: ["High", "Hardware", "Heat", "Hybrid", "Host"],
  i: ["Input", "Integrated", "Internal", "Interface", "Instrument", "Induction"],
  j: ["Joint", "Junction"],
  k: ["Kinetic", "Key", "Kernel"],
  l: ["Logic", "Linear", "Load", "Low", "Line", "Level"],
  m: ["Memory", "Module", "Magnetic", "Main", "Micro", "Motor", "Mode"],
  n: ["Network", "Node", "Number", "Natural", "Neutral"],
  o: ["Output", "Open", "Optical", "Operating", "Order"],
  p: ["Power", "Program", "Process", "Primary", "Panel", "Pulse", "Parallel"],
  q: ["Quality", "Quantum", "Query"],
  r: ["Random", "Read", "Remote", "Resistance", "Rapid", "Register", "Relay"],
  s: ["System", "Signal", "Serial", "Static", "Storage", "Source", "Switch"],
  t: ["Transfer", "Time", "Thermal", "Terminal", "Transistor", "Total"],
  u: ["Universal", "Unit", "User", "Uniform"],
  v: ["Voltage", "Virtual", "Variable", "Visual", "Vector"],
  w: ["Wave", "Wireless", "Wide", "Work"],
  z: ["Zero", "Zone"],
};

// Describing words in the list above. The last word of an expansion is normally a
// noun ("memory", "board"), so these are only used for earlier words.
const describingWords = new Set(
  ("Analog Automatic Active Advanced Binary Basic Central Digital Direct Dynamic Electronic Electric External " +
    "Fixed Fast General Graphic Global High Hybrid Integrated Internal Kinetic Linear Low Magnetic Main Micro " +
    "Natural Neutral Open Optical Operating Primary Parallel Quantum Random Remote Rapid Serial Static Thermal " +
    "Total Universal Uniform Virtual Variable Visual Wireless Wide Zero").split(" ")
);

// "Random Access Memory" → "Random Access Module", "Rapid Access Memory", ...
// Each variant changes one word, keeping its first letter and the answer's style
// of capitals, so it still fits the acronym. Words joined by hyphens are left alone,
// because they can supply more than one letter of the acronym.
function makeAcronymVariants(card, random) {
  const words = card.answer.replace(/\.$/, "").split(" ");
  const replaceable = words
    .map((word, index) => index)
    .filter((index) => /^\p{L}+$/u.test(words[index]) && wordsByLetter[words[index][0].toLowerCase()]);

  // Every possible one-word change, grouped by the position changed.
  const changesByPosition = shuffle(replaceable, random).map((index) => {
    const original = words[index];
    const isLastWord = index === words.length - 1;
    const options = shuffle(wordsByLetter[original[0].toLowerCase()], random).filter(
      (option) =>
        !(isLastWord && describingWords.has(option)) &&
        !words.some((word) => word.toLowerCase() === option.toLowerCase())
    );
    return options.map((option) => {
      const replacement = /^\p{Lu}/u.test(original) ? option : option.toLowerCase();
      return `${words.map((word, position) => (position === index ? replacement : word)).join(" ")}.`;
    });
  });

  // Take one change from each position in turn, so the variants differ in different places.
  const variants = [];
  for (let round = 0; changesByPosition.some((changes) => round < changes.length); round++) {
    for (const changes of changesByPosition) {
      if (round < changes.length) {
        variants.push(changes[round]);
      }
    }
  }
  return variants;
}

// ---------- Seeded randomness ----------

// Turns text into a repeatable sequence of "random" numbers between 0 and 1.
// (A small, well-known generator called mulberry32.)
function createSeededRandom(text) {
  let seed = 0;
  for (const character of text) {
    seed = (Math.imul(seed, 31) + character.codePointAt(0)) | 0;
  }
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let value = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    value = (value + Math.imul(value ^ (value >>> 7), 61 | value)) ^ value;
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

// Fisher–Yates shuffle (the same method as studyProgress.js) on a copy.
export function shuffle(items, random = Math.random) {
  const copy = [...items];
  for (let index = copy.length - 1; index > 0; index--) {
    const other = Math.floor(random() * (index + 1));
    [copy[index], copy[other]] = [copy[other], copy[index]];
  }
  return copy;
}
