// textCleaner.js: turns the text extracted from a PDF into clean sentences,
// each labelled with the PDF page (or pages) it came from.
//
// It never changes the document it is given: every step builds new text.
// The original extraction stays available for the "Extracted text" preview
// and for the validator, which checks every card against it.
//
// The steps:
//   1. Measure the layout: the usual font size and the usual gap between lines.
//   2. Remove page numbers, and headers and footers repeated on many pages.
//   3. Group lines into headings, paragraphs and bullet points.
//   4. Rejoin lines that the PDF broke, including words split by a hyphen.
//   5. Skip reference lists.
//   6. Split paragraphs into sentences.

import { countWords, replaceLigatures } from "./textUtils.js";

// These are ratios, not measurements, so they adapt to any PDF's own sizes.
const headingSizeRatio = 1.15; // 15% larger than the usual text means a heading
const paragraphGapRatio = 1.3; // a gap 30% larger than usual means a new paragraph
const fallbackParagraphGapRatio = 2; // without enough lines to measure, compare with font size
const edgeLineCount = 3; // lines at the top and bottom of each page checked for headers and footers
const repeatedLineShare = 0.4; // a line on at least 40% of pages is a header or footer...
const minimumPagesForRepeats = 3; // ...when the PDF has at least 3 pages...
const maxHeaderWords = 10; // ...and the line is short, as headers and footers are

// Matches text that is only a page number: "7", "Page 7", "7 of 20", "- 7 -", "vii".
// The "|" symbol means "or", so this is three patterns in one. The last one only
// accepts properly formed Roman numerals, so a word such as "civil" is not removed.
const pageNumberPattern =
  /^(?:(?:page|p\.|slide)\s*)?\d{1,4}(?:\s*(?:of|\/)\s*\d{1,4})?$|^[-–—]\s*\d{1,4}\s*[-–—]$|^(?=[ivxlc])c{0,3}(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})$/i;

// Headings that start a reference list. "3. References" is matched too.
const referencesHeadingPattern =
  /^(?:\d+(?:\.\d+)*\.?\s+)?(?:references|bibliography|works cited|reference list|further reading|sources|citations)$/i;

// Small connecting words that never end a heading. \b marks the edge of a word.
const connectingWordAtEnd = /\b(?:a|an|the|of|to|in|on|at|by|for|with|from|and|or|but|as|is|are|that|which|between|into|than)$/i;

// Bullet markers: symbols such as • or –, "1." or "1)", and "a)" or "(a)".
// The marker is removed, and the text after it starts a new block.
const bulletPattern = /^(?:[•·▪▫◦‣⁃∙●○■□►▶➢✓✔*\-–—]|\(?\d{1,2}[.)]|\(?[a-z][.)]|[-])\s+/u;

// Words followed by a full stop that does not end a sentence, such as "e.g." or "Fig.".
const abbreviations = new Set(
  (
    "e.g i.e vs cf approx fig figs eq eqs eqn eqns no nos vol vols pp p dr mr mrs ms prof st " +
    "al ch sec ref refs inc ltd co jr sr dept est min max temp avg resp"
  ).split(" ")
);

// Takes { title, pages: [{ pageNumber, text, lines? }] } and returns:
//   { title, pages: [{ pageNumber, text }], blocks, sentences, capitalisedWords, stats }
// "lines" (with layout) comes from pdfReader.js. Without it, as in the automated
// tests, the cleaner works from the plain text and treats blank lines as paragraph breaks.
export function cleanDocument(studyDocument) {
  const stats = { removedPageNumbers: 0, removedRepeatedLines: 0, headings: 0, skippedReferenceBlocks: 0 };
  const pages = studyDocument.pages.map((page) => ({ pageNumber: page.pageNumber, lines: readLines(page) }));

  const layout = measureLayout(pages);
  removePageNumbersAndRepeatedLines(pages, stats);

  const hyphenatedWords = collectHyphenatedWords(studyDocument.pages);
  const blocks = buildBlocks(pages, layout, hyphenatedWords, stats);
  const sentences = blocks
    .filter((block) => block.type !== "heading" && !block.inReferences)
    .flatMap(splitIntoSentences);

  return {
    title: studyDocument.title,
    pages: describeCleanPages(studyDocument.pages, blocks),
    blocks,
    sentences,
    capitalisedWords: collectCapitalisedWords(sentences),
    stats: {
      ...stats,
      sentences: sentences.length,
      completeSentences: sentences.filter((sentence) => sentence.isComplete).length,
    },
  };
}

// ---------- 1. Reading lines and measuring the layout ----------

function readLines(page) {
  if (Array.isArray(page.lines)) {
    return page.lines
      .map((line) => ({ ...line, text: tidyLine(line.text) }))
      .filter((line) => line.text);
  }

  // Plain text only: remember which lines follow a blank line.
  const lines = [];
  let afterBlankLine = true;
  for (const rawLine of page.text.split(/\r?\n/)) {
    const text = tidyLine(rawLine);
    if (text) {
      lines.push({ text, y: null, fontSize: null, startsParagraph: afterBlankLine });
    }
    afterBlankLine = !text;
  }
  return lines;
}

// Tidies one line without changing its meaning: joined letters (ligatures) are split,
// invisible characters removed, and runs of spaces become one space.
function tidyLine(text) {
  return replaceLigatures(text)
    .replace(/[​-‍﻿]/g, "")
    .replace(/­$/, "-") // a soft hyphen at a line break is a real break
    .replace(/­/g, "")
    .replace(/[\s ]+/g, " ")
    .trim();
}

// Finds the usual font size and the usual gap between lines in this PDF.
// Nothing is assumed in advance: both are measured from the document itself.
function measureLayout(pages) {
  // The body font size is the size used by the most characters.
  const charactersBySize = new Map();
  for (const line of pages.flatMap((page) => page.lines)) {
    if (line.fontSize > 0) {
      const size = Math.round(line.fontSize * 2) / 2;
      charactersBySize.set(size, (charactersBySize.get(size) ?? 0) + line.text.length);
    }
  }
  if (charactersBySize.size === 0) {
    return { bodyFontSize: null, lineGap: null };
  }
  const bodyFontSize = [...charactersBySize].sort((a, b) => b[1] - a[1])[0][0];

  // Gaps between neighbouring lines of body text. Within a paragraph the gap is
  // the line spacing; between paragraphs it is larger. Most gaps are line spacing,
  // so we take a low value from the list (the 25th percentile).
  const gaps = [];
  for (const page of pages) {
    for (let i = 1; i < page.lines.length; i++) {
      const [above, below] = [page.lines[i - 1], page.lines[i]];
      if (isBodySize(above, bodyFontSize) && isBodySize(below, bodyFontSize) && above.y > below.y) {
        gaps.push(above.y - below.y);
      }
    }
  }
  gaps.sort((a, b) => a - b);
  const lineGap = gaps.length >= 3 ? gaps[Math.floor(gaps.length * 0.25)] : null;

  return { bodyFontSize, lineGap };
}

function isBodySize(line, bodyFontSize) {
  return Math.abs(line.fontSize - bodyFontSize) <= bodyFontSize * 0.1;
}

// ---------- 2. Page numbers, headers and footers ----------

// The lines near the top and bottom of a page, where headers and footers sit.
function getEdgeLines(page) {
  const { lines } = page;
  if (lines.length <= edgeLineCount * 2) {
    return lines;
  }
  return [...lines.slice(0, edgeLineCount), ...lines.slice(-edgeLineCount)];
}

// Digits become "#", so "Week 3 · Page 4" and "Week 3 · Page 5" count as the same line.
function getRepeatKey(text) {
  return text.toLowerCase().replace(/\d+/g, "#");
}

function removePageNumbersAndRepeatedLines(pages, stats) {
  // Count how many pages have each line near their top or bottom.
  const pagesWithLine = new Map();
  for (const page of pages) {
    for (const key of new Set(getEdgeLines(page).map((line) => getRepeatKey(line.text)))) {
      pagesWithLine.set(key, (pagesWithLine.get(key) ?? 0) + 1);
    }
  }
  const neededPages = Math.max(minimumPagesForRepeats, Math.ceil(pages.length * repeatedLineShare));

  for (const page of pages) {
    const edgeLines = new Set(getEdgeLines(page));
    page.lines = page.lines.filter((line) => {
      if (!edgeLines.has(line)) {
        return true;
      }
      if (pageNumberPattern.test(line.text)) {
        stats.removedPageNumbers++;
        return false;
      }
      if (
        pages.length >= minimumPagesForRepeats &&
        countWords(line.text) <= maxHeaderWords &&
        pagesWithLine.get(getRepeatKey(line.text)) >= neededPages
      ) {
        stats.removedRepeatedLines++;
        return false;
      }
      return true;
    });
  }
}

// ---------- 3 and 4. Building headings, paragraphs and bullet points ----------

// A block is a heading, a paragraph or a bullet point:
//   { type, text, startPage, pageStarts: [{ offset, pageNumber }], inReferences }
// pageStarts records where in the text each page begins, so a sentence that
// continues onto the next page can be given both page numbers.
function buildBlocks(pages, layout, hyphenatedWords, stats) {
  const blocks = [];
  let block = null;
  let inReferences = false;

  for (const page of pages) {
    page.lines.forEach((line, index) => {
      const previousLine = page.lines[index - 1];
      const nextLine = page.lines[index + 1];

      if (isHeading(line, previousLine, nextLine, layout)) {
        // Everything after a "References" heading is skipped, until the next heading.
        inReferences = referencesHeadingPattern.test(line.text);
        blocks.push({ type: "heading", text: line.text, startPage: page.pageNumber, pageStarts: [], inReferences });
        stats.headings++;
        block = null;
        return;
      }

      const bulletMarker = line.text.match(bulletPattern);
      const text = bulletMarker ? line.text.slice(bulletMarker[0].length) : line.text;
      if (!text) {
        return;
      }

      const continues = bulletMarker
        ? false
        : index === 0
          ? continuesOntoNextPage(block, page.pageNumber)
          : block !== null && !startsNewParagraph(previousLine, line, layout);

      if (continues) {
        appendLine(block, text, page.pageNumber, hyphenatedWords);
      } else {
        block = {
          type: bulletMarker ? "bullet" : "paragraph",
          text,
          startPage: page.pageNumber,
          pageStarts: [{ offset: 0, pageNumber: page.pageNumber }],
          inReferences,
        };
        if (inReferences) {
          stats.skippedReferenceBlocks++;
        }
        blocks.push(block);
      }
    });
  }
  return blocks;
}

function isHeading(line, previousLine, nextLine, layout) {
  const { text } = line;
  const wordCount = countWords(text);

  if (referencesHeadingPattern.test(text)) {
    return true;
  }
  if (wordCount > 15) {
    return false;
  }
  // Clearly larger than the usual text, even if it ends with "?" (a slide title).
  if (layout.bodyFontSize && line.fontSize >= layout.bodyFontSize * headingSizeRatio) {
    return true;
  }
  // Otherwise, headings rarely end with punctuation.
  if (/[.!?;,]["'”’)\]]*$/.test(text)) {
    return false;
  }
  // Written in capitals, such as "KEY TERMS".
  const letters = text.replace(/[^\p{L}]/gu, "");
  if (letters.length >= 4 && letters === letters.toUpperCase() && letters !== letters.toLowerCase()) {
    return true;
  }
  // A short line on its own, starting with a capital or a number, followed by a new
  // line that also starts with one. Lines containing ":" or a dash may be key terms,
  // such as "Resistance: the opposition to current", so they are not headings.
  // A line ending in a word such as "the" or "between", or the last line of a page,
  // is more likely a sentence that continues on the next line or page.
  const standsAlone =
    wordCount <= 8 &&
    nextLine !== undefined &&
    !/:|\s[–—-]\s/.test(text) &&
    !connectingWordAtEnd.test(text) &&
    /^[\p{Lu}\p{N}]/u.test(text) &&
    /^[\p{Lu}\p{N}"'“‘(•·▪◦‣●○■►▶➢*\-–—]/u.test(nextLine.text);
  if (!standsAlone) {
    return false;
  }
  if (line.y === null) {
    // Plain text: the line must begin a paragraph.
    return line.startsParagraph;
  }
  // With layout: there must be extra space above or below it.
  return (
    !previousLine ||
    !nextLine ||
    startsNewParagraph(previousLine, line, layout) ||
    startsNewParagraph(line, nextLine, layout)
  );
}

function startsNewParagraph(previousLine, line, layout) {
  if (line.y === null) {
    return line.startsParagraph;
  }
  const gap = previousLine.y - line.y;
  // A gap of zero or less means the text moved up the page, for example into a new column.
  if (gap <= 0) {
    return true;
  }
  // A change of font size also starts a new block.
  if (Math.abs(previousLine.fontSize - line.fontSize) > Math.max(previousLine.fontSize, line.fontSize) * 0.15) {
    return true;
  }
  return layout.lineGap
    ? gap > layout.lineGap * paragraphGapRatio
    : gap > line.fontSize * fallbackParagraphGapRatio;
}

// The first line of a page continues the last block of the previous page when that
// block did not finish its sentence: "... is measured in" / "degrees Celsius."
function continuesOntoNextPage(block, pageNumber) {
  return (
    block !== null &&
    block.type !== "heading" &&
    block.pageStarts.at(-1).pageNumber === pageNumber - 1 &&
    !/[.!?:]["'”’)\]]*$/.test(block.text)
  );
}

function appendLine(block, text, pageNumber, hyphenatedWords) {
  const joinedText = joinLines(block.text, text, hyphenatedWords);
  if (block.pageStarts.at(-1).pageNumber !== pageNumber) {
    // Record where the new page's text begins inside this block.
    block.pageStarts.push({ offset: joinedText.length - text.length, pageNumber });
  }
  block.text = joinedText;
}

// Joins two lines of the same paragraph. A word broken with a hyphen at the end
// of a line ("electro-" / "magnetic") is rejoined. The hyphen is kept only if the
// same hyphenated word appears elsewhere in the PDF, such as "stress-strain".
function joinLines(before, after, hyphenatedWords) {
  const brokenWord = before.match(/(\p{L}+)-$/u);
  const nextWord = after.match(/^\p{Ll}\p{L}*/u);

  if (brokenWord && nextWord) {
    const hyphenated = `${brokenWord[1]}-${nextWord[0]}`.toLowerCase();
    return hyphenatedWords.has(hyphenated) ? before + after : before.slice(0, -1) + after;
  }
  return `${before} ${after}`;
}

// Hyphenated words written on a single line, such as "stress-strain".
function collectHyphenatedWords(originalPages) {
  const words = new Set();
  for (const page of originalPages) {
    for (const word of replaceLigatures(page.text).matchAll(/\p{L}+(?:-\p{L}+)+/gu)) {
      words.add(word[0].toLowerCase());
    }
  }
  return words;
}

// ---------- 6. Sentences ----------

// A possible sentence end: ".", "!" or "?" (and any closing quote or bracket),
// followed by a space and then a capital letter, a digit, or an opening quote or bracket.
// (?=...) is a "lookahead": it checks what comes next without including it in the match.
const sentenceEndPattern = /[.!?]+["'”’)\]]*(?=\s+["'“‘(\[]?[\p{Lu}\p{N}])/gu;

function splitIntoSentences(block) {
  const sentences = [];
  const { text } = block;
  let start = 0;

  for (const match of text.matchAll(sentenceEndPattern)) {
    if (match[0] === "." && endsWithAbbreviation(text.slice(0, match.index))) {
      continue;
    }
    const end = match.index + match[0].length;
    addSentence(sentences, block, start, end);
    start = end;
  }
  addSentence(sentences, block, start, text.length);
  return sentences;
}

// True for "e.g", "Fig", or an initial such as the "J" of "Isaac J. Newton".
// A capital after a number or a small word ends a sentence: "is 230 V. The ..."
function endsWithAbbreviation(textBeforeFullStop) {
  const words = textBeforeFullStop.split(/\s+/);
  // Opening brackets and quotes are ignored, so "(e.g" counts as "e.g".
  const lastWord = words.at(-1).replace(/^["'“‘(\[]+/, "");
  const wordBefore = words.at(-2) ?? "";
  if (abbreviations.has(lastWord.toLowerCase())) {
    return true;
  }
  // "°C" is a whole word, so it is not mistaken for an initial.
  return /^\p{Lu}$/u.test(lastWord) && (wordBefore === "" || /^\p{Lu}/u.test(wordBefore));
}

function addSentence(sentences, block, start, end) {
  const rawText = block.text.slice(start, end);
  const text = rawText.trim();
  // Fewer than three words cannot be a meaningful statement.
  if (countWords(text) < 3 || !/\p{L}/u.test(text)) {
    return;
  }
  const textStart = start + rawText.indexOf(text);
  sentences.push({
    text,
    startPage: getPageAt(block, textStart),
    endPage: getPageAt(block, textStart + text.length - 1),
    fromBullet: block.type === "bullet",
    // Complete: ends like a sentence, or is a bullet point. Fragments are kept
    // only because a key term ("Resistance: ...") may lack a full stop.
    isComplete: /[.!?]["'”’)\]]*$/.test(text) || block.type === "bullet",
  });
}

function getPageAt(block, offset) {
  let pageNumber = block.startPage;
  for (const pageStart of block.pageStarts) {
    if (pageStart.offset <= offset) {
      pageNumber = pageStart.pageNumber;
    }
  }
  return pageNumber;
}

// ---------- Extra information for generators ----------

// Words written with a capital letter in the middle of a sentence, such as "Earth"
// in "the Earth's surface". They are probably names. The generator keeps their capital
// when they start a question's subject, and lowers other words: a sentence that starts
// "Friction causes ..." gives "What does friction cause?".
// (?<=\s) is a "lookbehind": the word must come after a space, so not at the start.
function collectCapitalisedWords(sentences) {
  const words = new Set();
  for (const sentence of sentences) {
    for (const word of sentence.text.matchAll(/(?<=\s)\p{Lu}\p{Ll}+/gu)) {
      words.add(word[0]);
    }
  }
  return words;
}

// The cleaned text of each page, as blocks separated by blank lines. The rule-based
// generator uses sentences instead, but a future generator could use this.
function describeCleanPages(originalPages, blocks) {
  return originalPages.map(({ pageNumber }) => ({
    pageNumber,
    text: blocks
      .filter((block) => block.startPage === pageNumber && !block.inReferences)
      .map((block) => block.text)
      .join("\n\n"),
  }));
}
