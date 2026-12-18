// cardValidator.js: checks flashcards from ANY generator before they reach the user.
//
// A generator only suggests cards. This file decides which ones are kept:
//   1. Reject cards that break a rule (each rejection has a reason).
//   2. Score the rest: start from the generator's score and subtract points
//      for warning signs. Cards below the configured minimum are left out.
//   3. Remove duplicates, keeping the better-scoring card.
//
// The score measures how well a card passed these automatic checks.
// It is NOT a measured probability that the answer is correct.

import {
  countWords,
  getImportantWords,
  getWords,
  keepLettersAndDigits,
  measureOverlap,
} from "./textUtils.js";

export const cardCategories = [
  "definition",
  "terminology",
  "acronym",
  "law",
  "cause and effect",
  "numerical fact",
  "comparison",
  "process",
  "fact",
];

// Shown to the user to explain why possible cards were left out.
export const rejectionReasons = {
  missingInformation: "Missing information",
  notOnPage: "Source text not found on its PDF page",
  answerNotInSource: "Answer not found in the source text",
  unclearQuestion: "Unclear question",
  incomplete: "Incomplete or too short",
  tooLong: "Too long",
  revealsAnswer: "Question gives away the answer",
  equation: "Equation or symbols that may not be read reliably",
  damagedValue: "Possibly damaged numbers or units",
  citation: "Reference or citation",
  needsContext: "Needs a figure, table or earlier text",
  lowScore: "Quality score below the minimum",
  duplicate: "Duplicate of another card",
};

// Takes candidate cards, the original document and the settings from config.js.
// Returns { cards, rejected: [{ card, reason }] }.
export function validateCards(candidates, studyDocument, settings) {
  const documentText = prepareDocumentText(studyDocument);
  const rejected = [];
  const scored = [];

  candidates.forEach((candidate, order) => {
    const reason = findRejectionReason(candidate, documentText, settings);
    if (reason) {
      rejected.push({ card: candidate, reason });
      return;
    }
    const card = scoreCard(candidate, documentText);
    if (card.qualityScore < settings.minimumQualityScore) {
      rejected.push({ card, reason: rejectionReasons.lowScore });
      return;
    }
    scored.push({ card, order });
  });

  const kept = removeDuplicates(scored, settings, rejected);
  return { cards: kept.map(({ card }) => card), rejected };
}

// Counts how many cards were rejected for each reason, for the summary on screen.
export function countRejectionReasons(rejected) {
  const counts = new Map();
  for (const { reason } of rejected) {
    counts.set(reason, (counts.get(reason) ?? 0) + 1);
  }
  return counts;
}

// ---------- The document, prepared once ----------

function prepareDocumentText(studyDocument) {
  return {
    pageCount: studyDocument.pages.length,
    // Letters and digits only, page by page, for checking that source text exists.
    pages: new Map(studyDocument.pages.map((page) => [page.pageNumber, keepLettersAndDigits(page.text)])),
    // Every word of the document, for counting how often a term appears.
    wordIndex: buildWordIndex(studyDocument.pages.map((page) => page.text).join(" ")),
  };
}

// Splits text into lower-case words, the same way for the document and for terms.
function splitIntoWords(text) {
  return text.toLowerCase().match(/[\p{L}\p{N}]+(?:['’]\p{L}+)?/gu) ?? [];
}

// A word index lists where each word appears, like the index at the back of a book.
// Building it once makes looking up thousands of terms fast, instead of searching
// the whole document again for every card.
function buildWordIndex(text) {
  const words = splitIntoWords(text);
  const positions = new Map();
  words.forEach((word, position) => {
    if (!positions.has(word)) {
      positions.set(word, []);
    }
    positions.get(word).push(position);
  });
  return { words, positions };
}

// ---------- 1. Rejection rules ----------
// Returns the reason for rejecting a card, or null if it passes every rule.
function findRejectionReason(card, documentText, settings) {
  if (!hasRequiredFields(card, documentText.pageCount)) {
    return rejectionReasons.missingInformation;
  }
  if (!isSourceOnStatedPages(card, documentText)) {
    return rejectionReasons.notOnPage;
  }
  if (settings.answerMustAppearInSource && !isAnswerInSource(card)) {
    return rejectionReasons.answerNotInSource;
  }
  if (isUnclearQuestion(card.question)) {
    return rejectionReasons.unclearQuestion;
  }
  if (countWords(card.answer) > settings.maxAnswerWords || countWords(card.question) > settings.maxQuestionWords) {
    return rejectionReasons.tooLong;
  }
  if (isIncomplete(card)) {
    return rejectionReasons.incomplete;
  }
  if (revealsAnswer(card)) {
    return rejectionReasons.revealsAnswer;
  }
  if (looksLikeEquation(card.question) || looksLikeEquation(card.answer)) {
    return rejectionReasons.equation;
  }
  if (hasPossiblyDamagedValue(`${card.question} ${card.answer}`)) {
    return rejectionReasons.damagedValue;
  }
  if (looksLikeCitation(card.sourceText) || looksLikeCitation(card.answer)) {
    return rejectionReasons.citation;
  }
  if (needsContext(card)) {
    return rejectionReasons.needsContext;
  }
  return null;
}

function hasRequiredFields(card, pageCount) {
  const isText = (value) => typeof value === "string" && value.trim() !== "";
  const isPage = (value) => Number.isInteger(value) && value >= 1 && value <= pageCount;

  return (
    isText(card.question) &&
    card.question.trim().endsWith("?") &&
    isText(card.answer) &&
    isText(card.term) &&
    isText(card.sourceText) &&
    cardCategories.includes(card.category) &&
    isPage(card.startPage) &&
    isPage(card.endPage) &&
    card.endPage >= card.startPage &&
    card.endPage - card.startPage <= 1
  );
}

// The source text must really be on the page it claims, which catches a generator
// citing a sentence that does not exist. Spaces, line breaks and hyphens are ignored,
// because cleaning rejoins lines. A sentence spanning two pages must start on the
// first page and finish on the second (a header or footer may sit between them).
function isSourceOnStatedPages(card, documentText) {
  const source = keepLettersAndDigits(card.sourceText);
  const firstPage = documentText.pages.get(card.startPage) ?? "";

  if (card.startPage === card.endPage) {
    return source.length > 0 && firstPage.includes(source);
  }
  // Try every place the sentence could have been split between the two pages.
  const secondPage = documentText.pages.get(card.endPage) ?? "";
  for (let split = 1; split < source.length; split++) {
    if (firstPage.includes(source.slice(0, split)) && secondPage.includes(source.slice(split))) {
      return true;
    }
  }
  return false;
}

// The answer must be copied from the source. Only the first letter's capital and
// a final full stop may differ.
function isAnswerInSource(card) {
  const answer = card.answer.trim().replace(/\.$/, "");
  const withSmallFirstLetter = answer.charAt(0).toLowerCase() + answer.slice(1);
  return answer.length > 0 && (card.sourceText.includes(answer) || card.sourceText.includes(withSmallFirstLetter));
}

// "What does it involve?" cannot be answered without knowing what "it" is.
const pronouns = new Set("this these those it its they them their he she him her".split(" "));

function isUnclearQuestion(question) {
  const words = getWords(question.toLowerCase().replace(/[?,]/g, ""));
  return words.slice(1).some((word) => pronouns.has(word));
}

// Words that cannot end a complete answer: "the energy stored in the".
const unfinishedEndings = new Set(
  "a an the of to in on at by for with from and or but as that which than whose into".split(" ")
);

// Categories whose answers explain something, so need at least two words.
const explanatoryCategories = new Set(["definition", "terminology", "law", "process", "comparison", "cause and effect"]);

function isIncomplete(card) {
  const answerWords = getWords(card.answer.replace(/[.!?]+$/, ""));
  const lastWord = answerWords.at(-1)?.toLowerCase() ?? "";
  const bracketsMatch = (text) =>
    (text.match(/\(/g) ?? []).length === (text.match(/\)/g) ?? []).length &&
    (text.match(/\[/g) ?? []).length === (text.match(/\]/g) ?? []).length;

  return (
    answerWords.length === 0 ||
    (explanatoryCategories.has(card.category) && answerWords.length < 2) ||
    unfinishedEndings.has(lastWord) ||
    !bracketsMatch(card.answer) ||
    !bracketsMatch(card.question) ||
    countWords(card.sourceText) < 4 ||
    (card.category === "numerical fact" && !/\d/.test(card.answer))
  );
}

// A question gives away its answer when most of the answer's important words are
// already in the question, or when a definition repeats the term being defined.
function revealsAnswer(card) {
  const answerWords = getImportantWords(card.answer);
  const questionWords = getImportantWords(card.question);
  if (answerWords.size > 0) {
    const alreadyInQuestion = [...answerWords].filter((word) => questionWords.has(word)).length;
    if (alreadyInQuestion / answerWords.size >= 0.6) {
      return true;
    }
  }
  // "What is a resistor?" → "A resistor that ..." defines the term with itself.
  // (In "What is the ratio of stress to strain known as?" the term is only in the
  // answer, which is correct, so the question must contain the term too.)
  if (["definition", "terminology"].includes(card.category)) {
    const termWords = splitIntoWords(card.term.replace(/^(?:the|a|an) /i, ""));
    return (
      containsWordSequence(splitIntoWords(card.answer), termWords) &&
      containsWordSequence(splitIntoWords(card.question), termWords)
    );
  }
  return false;
}

// True when the words of "sequence" appear together, in order, inside "words".
function containsWordSequence(words, sequence) {
  if (sequence.length === 0) {
    return false;
  }
  for (let start = 0; start + sequence.length <= words.length; start++) {
    if (sequence.every((word, offset) => words[start + offset] === word)) {
      return true;
    }
  }
  return false;
}

// Equations cannot be read reliably from extracted text: symbols, subscripts and
// fractions are often lost. A card is rejected if it contains a relation sign, or if
// many of its "words" are single letters or symbols, as in "F = m a" or "v t / d".
function looksLikeEquation(text) {
  if (/[=≠≤≥≈∑∫√∂∇±]/.test(text)) {
    return true;
  }
  const words = getWords(text.replace(/[?.,;:]/g, " "));
  // A single letter straight after a number is a unit, as in "230 V", not a symbol.
  const symbolLike = words.filter(
    (word, index) =>
      (/^\p{L}$/u.test(word) && !/^[aAI]$/.test(word) && !/\d$/.test(words[index - 1] ?? "")) ||
      /^[+\-−×÷*/^]$/.test(word)
  );
  return symbolLike.length >= 2 && symbolLike.length / words.length >= 0.25;
}

// Signs that numbers or units were damaged when the PDF's text was extracted.
// For example, "3 × 10⁸" often arrives as "3 × 108", which is a very different number.
const damagedValuePatterns = [
  /[×✕]\s*10\s*[-−]?\d/, // "× 108" or "× 10 8": a lost power of ten
  /\d\s*x\s*10\s*[-−]?\d/i, // "3 x 108" (a genuine "2 x 100" is also rejected, to be safe)
  /[�-]/, // a character the PDF could not translate into text
  /[\p{L}\p{N}]\?[\p{L}\p{N}]/u, // "3?10": a symbol replaced by a question mark
  /\b(?:m|s|kg|g|mol|K|J|W|N|Pa|A|V|C|cm|mm|km|Hz|L)\s?[-−]\d\b/, // "s-1": a lost negative power
  /(?:\d\s?|\/)(?:m|cm|mm|km|s|g|kg|N|J|W|Pa|mol|L)[234]\b/, // "25 m2", "m/s2": a lost squared or cubed
];

function hasPossiblyDamagedValue(text) {
  return damagedValuePatterns.some((pattern) => pattern.test(text));
}

// Reference lists and citations are not study material.
function looksLikeCitation(text) {
  return (
    /\bet al\.|\bdoi\b|doi\.org|https?:\/\/|www\.|\bISBN\b|\bpp?\.\s?\d/i.test(text) ||
    /\[\d+(?:\s*[,–-]\s*\d+)*\]/.test(text) || // [12] or [3, 4]
    /^\p{Lu}[\p{L}'-]+,\s(?:\p{Lu}\.\s?)+.*\(\d{4}\)/u.test(text) // Smith, J. (2020) ...
  );
}

// Answers that point to something the card cannot show.
function needsContext(card) {
  const text = `${card.question} ${card.answer}`;
  // An answer starting "It ..." usually refers to earlier text. In a comparison,
  // "How does a diode differ from a resistor?" → "It conducts in one direction",
  // "it" is the diode named in the question, so that is allowed.
  const startsWithPronoun =
    /^(?:it|they|this|these|those|its|their)\b/i.test(card.answer) && card.category !== "comparison";
  return (
    startsWithPronoun ||
    /\b(?:fig(?:ure)?s?\.?|tables?|eq(?:uation)?s?\.?|eqn\.?|appendix|slide)\s*\(?\d/i.test(text) ||
    /\b(?:shown|see|seen|given|listed|described) (?:above|below|earlier|previously)\b/i.test(text) ||
    /\b(?:the following|as follows|this (?:figure|diagram|graph|table|equation|example))\b/i.test(text)
  );
}

// ---------- 2. Scoring ----------
// Starts from the generator's own score and subtracts points for warning signs.
// Each deduction is recorded in qualityNotes, so the score can be explained.
function scoreCard(candidate, documentText) {
  let score = Number.isFinite(candidate.qualityScore) ? candidate.qualityScore : 100;
  const notes = [...(candidate.qualityNotes ?? [])];
  const deduct = (points, note) => {
    score -= points;
    notes.push(note);
  };

  const answerWords = countWords(candidate.answer);
  if (answerWords > 25) {
    deduct(10, "Long answer");
  }
  if (countWords(candidate.term) > 4) {
    deduct(5, "Long term");
  }
  if (candidate.endPage !== candidate.startPage) {
    deduct(5, "Sentence continues onto the next page");
  }
  if (getWords(candidate.answer.toLowerCase().replace(/[.,;:]/g, "")).some((word) => pronouns.has(word))) {
    deduct(10, "Answer may depend on surrounding text");
  }
  if (countTermMentions(candidate.term, documentText.wordIndex) < 2) {
    deduct(5, "Term not mentioned elsewhere in the PDF");
  }

  return { ...candidate, qualityScore: Math.max(0, Math.min(100, score)), qualityNotes: notes };
}

// How often a term appears in the document as whole words. A term mentioned
// several times is more likely to be an important idea.
// It finds each place the term's first word appears, then checks the words after it.
function countTermMentions(term, wordIndex) {
  const termWords = splitIntoWords(term.replace(/^(?:the|a|an) /i, ""));
  if (termWords.length === 0) {
    return 0;
  }
  const starts = wordIndex.positions.get(termWords[0]) ?? [];
  return starts.filter((start) => termWords.every((word, offset) => wordIndex.words[start + offset] === word)).length;
}

// ---------- 3. Duplicates ----------
// Two cards are duplicates only when they ask the SAME question (ignoring "a",
// "the" and plurals) AND most of their answer words are the same. Cards about
// different terms are never merged, even if their answers are similar, because
// they test different concepts.
function removeDuplicates(scoredCards, settings, rejected) {
  // Best first: highest score, then earliest in the document.
  const best = [...scoredCards].sort((a, b) => b.card.qualityScore - a.card.qualityScore || a.order - b.order);
  const keptByQuestion = new Map();
  const kept = [];

  for (const entry of best) {
    const questionKey = [...getImportantWords(entry.card.question)].sort().join(" ");
    const answerWords = getImportantWords(entry.card.answer);
    const sameQuestion = keptByQuestion.get(questionKey) ?? [];

    const duplicate = sameQuestion.some(
      (other) => measureOverlap(answerWords, other) >= settings.duplicateAnswerSimilarity
    );
    if (duplicate) {
      rejected.push({ card: entry.card, reason: rejectionReasons.duplicate });
      continue;
    }
    sameQuestion.push(answerWords);
    keptByQuestion.set(questionKey, sameQuestion);
    kept.push(entry);
  }
  // Back into document order.
  return kept.sort((a, b) => a.order - b.order);
}
