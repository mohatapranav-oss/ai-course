// textUtils.js: small text helpers shared by the cleaner, the generator and the validator.

// Some PDFs store "fi" or "fl" as a single joined character, called a ligature.
// Splitting them back lets "ﬁeld" match "field".
const ligatures = { "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st" };

export function replaceLigatures(text) {
  return text.replace(/[ﬀ-ﬆ]/g, (character) => ligatures[character] ?? character);
}

// Splits text into words at spaces. "100 °C" counts as two words.
export function getWords(text) {
  return text.trim().split(/\s+/).filter(Boolean);
}

export function countWords(text) {
  return getWords(text).length;
}

// Keeps only letters and digits, in lower case. Used to check that one piece of
// text appears in another even when spaces, line breaks or hyphens differ.
// \p{L} means "any letter in any language" and \p{N} "any digit".
export function keepLettersAndDigits(text) {
  return replaceLigatures(text)
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]/gu, "");
}

export function capitaliseFirstLetter(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function lowercaseFirstLetter(text) {
  return text.charAt(0).toLowerCase() + text.slice(1);
}

// Common words that carry little meaning on their own. Ignoring them lets us
// compare the important words of two answers.
const minorWords = new Set(
  (
    "a an the of to in on at by for with from into onto over under about as and or but nor so " +
    "is are was were be been being it its this that these those which who whom whose what " +
    "there their they them its than then also very can could may might must should would will " +
    "do does did has have had not no any all each such per"
  ).split(" ")
);

export function isMinorWord(word) {
  return minorWords.has(word.toLowerCase());
}

// The meaningful words of a piece of text, in lower case, with a plural "s" removed,
// so "Capacitors store charge" and "a capacitor stores charge" share their words.
export function getImportantWords(text) {
  // A word is letters and digits, plus an optional "'s", so "Young's" stays one word.
  const words = replaceLigatures(text).toLowerCase().match(/[\p{L}\p{N}]+(?:['’]\p{L}+)?/gu) ?? [];
  return new Set(words.filter((word) => !minorWords.has(word)).map(removePluralEnding));
}

function removePluralEnding(word) {
  const isPlural = word.length > 3 && word.endsWith("s") && !word.endsWith("ss") && !/['’]/.test(word);
  return isPlural ? word.slice(0, -1) : word;
}

// The share of words two sets have in common, from 0 (none) to 1 (all).
// This is called Jaccard similarity: shared words divided by all distinct words.
export function measureOverlap(firstWords, secondWords) {
  if (firstWords.size === 0 && secondWords.size === 0) {
    return 1;
  }
  let shared = 0;
  for (const word of firstWords) {
    if (secondWords.has(word)) {
      shared++;
    }
  }
  return shared / (firstWords.size + secondWords.size - shared);
}
