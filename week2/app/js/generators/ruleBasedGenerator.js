// ruleBasedGenerator.js: makes flashcards by matching sentence patterns.
//
// Every generator has the same shape, so another one (for example, an AI one)
// can replace this file by changing one import in flashcardPipeline.js:
//
//   generateCards(cleanedDocument, { onProgress, signal })  →  Promise of cards
//
// A card from a generator is a "candidate". cardValidator.js then checks it,
// whichever generator made it. Each candidate looks like:
//   { category, term, question, answer, sourceText, startPage, endPage,
//     qualityScore, qualityNotes }
//
// How it works: each rule is a regular expression (a pattern for text) that
// describes one way of writing a fact, such as "X is defined as Y". The rules
// are tried in order on every sentence, and the first one that fits makes a card.
// Answers are always copied from the sentence; only the first letter may be
// capitalised and a full stop added. Nothing is invented.

import { capitaliseFirstLetter, countWords, getWords, lowercaseFirstLetter } from "../textUtils.js";

// ---------- Checking the parts a rule finds ----------

// Words that cannot start a clear subject. "This is a resistor" does not say what "this" is.
const unclearFirstWords = new Set(
  (
    "this that these those it its they their them there here he she we you i such which what who " +
    "each every another other others one some many most all both any none several few former latter " +
    "above below following first second third next then also however therefore thus hence so but and or " +
    "if when while although because since as in on at for with by from to of during after before " +
    "under over between into through without within than"
  ).split(" ")
);

// Nouns too general to be the subject of a definition: "The main problem is the cost."
const vagueNouns = new Set(
  (
    "problem problems issue issues result results answer answers reason reasons aim aims goal goals " +
    "purpose idea ideas thing things way ways key main example examples question questions " +
    "advantage advantages disadvantage disadvantages benefit benefits solution solutions case cases " +
    "same rest remainder outcome outcomes conclusion focus topic lecture chapter section week figure " +
    "table diagram graph image slide part step steps only best other last latter former following"
  ).split(" ")
);

// Words showing that a "subject" is really a clause, as in "The value that it has".
const clauseWords = new Set(
  (
    "is are was were be been being has have had will would can could should may might must " +
    "do does did that which who whom whose where when if because while although not"
  ).split(" ")
);

// Labels that look like key terms but are not: "Example: ...", "Note: ...".
const labelWords = new Set(
  (
    "note notes example examples answer solution hint tip warning summary definition figure fig table " +
    "source step question exercise task remember recall important caution reading aim aims objective " +
    "objectives outcome outcomes key topic chapter section part week lecture module unit lesson activity " +
    "problem problems recap overview contents introduction conclusion"
  ).split(" ")
);

// Starting words of a meaning too general to define anything: "an important factor".
const vagueMeaningStarts =
  /^(?:a|an|the) (?:same|most|best|first|second|last|next|only|main|key|major|important|good|great|big|common|following|reason|problem|result|case|answer|way|thing|one)\b/i;

// Returns true when a phrase can be the clear subject of a question.
function isClearSubject(phrase, maxWords = 6) {
  const words = getWords(phrase);
  const lowerWords = words.map((word) => word.toLowerCase());

  return (
    words.length >= 1 &&
    words.length <= maxWords &&
    !unclearFirstWords.has(lowerWords[0]) &&
    !lowerWords.some((word) => clauseWords.has(word)) &&
    !(["the", "a", "an"].includes(lowerWords[0]) && lowerWords.slice(1).some((word) => vagueNouns.has(word))) &&
    !/[,;:!?"“”]/.test(phrase) &&
    hasBalancedBrackets(phrase) &&
    /\p{L}{2}/u.test(phrase)
  );
}

function hasBalancedBrackets(text) {
  return (text.match(/\(/g) ?? []).length === (text.match(/\)/g) ?? []).length;
}

// True when the first letters match, as with "RAM" and "Random Access Memory".
function startsWithSameLetter(acronym, expansion) {
  return expansion.replace(/^["'“‘(]/, "").charAt(0).toLowerCase() === acronym.charAt(0).toLowerCase();
}

// ---------- Writing questions and answers ----------

// Writes a subject the way it would appear mid-sentence: "Electric current" becomes
// "electric current" and "A resistor" becomes "a resistor". Names keep their capital:
// possessives such as "Young's modulus", words in capitals such as "RAM", and words
// the document capitalises mid-sentence, such as "Earth".
function asMidSentence(phrase, context) {
  const [, firstWord, possessive] = phrase.match(/^(\p{Lu}\p{Ll}*)(['’]s)?(?=\s|$)/u) ?? [];
  if (!firstWord || possessive || (firstWord.length > 1 && context.capitalisedWords.has(firstWord))) {
    return phrase;
  }
  return lowercaseFirstLetter(phrase);
}

// The term a card is about, without a leading "a", "an" or "the".
function asTerm(phrase, context) {
  return asMidSentence(phrase, context).replace(/^(?:the|a|an) /i, "");
}

// "is" and "has" go with one thing, "are" and "have" with several.
function doesOrDo(verb) {
  return /^(?:are|have|were)$/.test(verb) || !/s$/.test(verb) ? "do" : "does";
}

// ---------- The rules ----------
// Each rule has a category, a starting confidence (how often this pattern makes
// a good card), a pattern, and a build function that returns the card's parts,
// or null if the parts are not good enough.
//
// Reading the patterns:
//   ^ and $        the start and end of the sentence
//   (?<name>...)   a named group: the part of the sentence we want to keep
//   .+?            one or more of any character, as few as possible
//   (?:a|b)        either "a" or "b", without keeping it
//   \p{Lu}         any capital letter;  \d  any digit;  \s  a space

// A number, with an optional "about", decimal places, "× 10^8" and a unit after it.
const valuePattern =
  "(?:(?:approximately|about|roughly|around|nearly|almost|exactly|over|under|less than|more than|greater than|at least|at most|up to) )?" +
  "[-−+]?\\d[\\d,]*(?:\\.\\d+)?(?:\\s?[×x]\\s?10(?:\\^[-−]?\\d+|[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+))?(?:\\s?[^\\s\\d].*)?";

const rules = [
  {
    // "RAM stands for Random Access Memory."
    category: "acronym",
    confidence: 100,
    pattern:
      /^(?:[Tt]he (?:acronym|abbreviation) )?(?<acronym>\p{Lu}[\p{L}\d&]{0,7}[\p{Lu}\d]) (?:stands for|is short for|is an (?:abbreviation|acronym) (?:of|for)) (?<expansion>.+)$/u,
    build: ({ acronym, expansion }) =>
      startsWithSameLetter(acronym, expansion) && countWords(expansion) <= 8
        ? { term: acronym, question: `What does ${acronym} stand for?`, answer: expansion }
        : null,
  },
  {
    // "The SI unit of electrical resistance is the ohm."
    category: "fact",
    confidence: 100,
    pattern:
      /^(?<lead>[Tt]he (?:(?:SI|S\.I\.|standard|base|derived|metric|imperial) )?units? (?:of|for) )(?<quantity>[^,;:]+?) (?<verb>is|are) (?<unit>[^,;:]+)$/u,
    build: ({ lead, quantity, verb, unit }, context) =>
      isClearSubject(quantity) && countWords(unit) <= 6
        ? {
            term: asTerm(quantity, context),
            question: `What ${verb} ${lowercaseFirstLetter(lead)}${asMidSentence(quantity, context)}?`,
            answer: unit,
          }
        : null,
  },
  {
    // "Power is measured in watts."
    category: "fact",
    confidence: 95,
    pattern: /^(?<subject>.+?) (?<verb>is|are) measured in (?<unit>[^,;:]+)$/u,
    build: ({ subject, verb, unit }, context) =>
      isClearSubject(subject) && countWords(unit) <= 6
        ? {
            term: asTerm(subject, context),
            question: `What ${verb} ${asMidSentence(subject, context)} measured in?`,
            answer: unit,
          }
        : null,
  },
  {
    // "Ohm's law states that the current is proportional to the voltage."
    category: "law",
    confidence: 95,
    pattern:
      /^(?<law>.+?\b(?:law|laws|principle|theorem|rule|postulate)(?: of [^,;]+?)?) (?<verb>states|state|says|say|tells us|tell us|asserts|assert) that (?<statement>.+)$/u,
    build: ({ law, verb }, context, groups) =>
      isClearSubject(law, 10)
        ? {
            term: asTerm(law, context),
            question: `What ${doesOrDo(verb.split(" ")[0])} ${asMidSentence(law, context)} state?`,
            answer: groups.statement,
          }
        : null,
  },
  {
    // "The boiling point of water at sea level is 100 °C."
    category: "numerical fact",
    confidence: 90,
    pattern: new RegExp(`^(?<subject>.+?) (?<verb>is|are|was|were) (?<value>${valuePattern})$`, "u"),
    build: ({ subject, verb, value }, context) =>
      isClearSubject(subject, 10) && countWords(value) <= 8
        ? {
            term: asTerm(subject, context),
            question: `What ${verb} ${asMidSentence(subject, context)}?`,
            answer: value,
          }
        : null,
  },
  {
    // "Copper has a density of 8.96 g/cm³."
    category: "numerical fact",
    confidence: 90,
    pattern: new RegExp(
      `^(?<owner>.+?) (?:has|have) an? (?<quantity>[\\p{L} -]{2,40}?) of (?<value>${valuePattern})$`,
      "u"
    ),
    build: ({ owner, quantity, value }, context) =>
      isClearSubject(owner) && isClearSubject(quantity, 4) && countWords(value) <= 8
        ? {
            term: `${quantity} of ${asTerm(owner, context)}`,
            question: `What is the ${quantity} of ${asMidSentence(owner, context)}?`,
            answer: value,
          }
        : null,
  },
  {
    // "The difference between AC and DC is that AC changes direction."
    category: "comparison",
    confidence: 90,
    pattern:
      /^(?<lead>[Tt]he (?:main |key )?difference between) (?<first>.+?) and (?<second>.+?) is (?:that )?(?<difference>.+)$/u,
    build: ({ lead, first, second, difference }, context) =>
      isClearSubject(first) && isClearSubject(second)
        ? {
            term: `${asTerm(first, context)} and ${asTerm(second, context)}`,
            question: `What is ${lowercaseFirstLetter(lead)} ${asMidSentence(first, context)} and ${second}?`,
            answer: difference,
          }
        : null,
  },
  {
    // "A diode differs from a resistor in that it conducts in one direction only."
    category: "comparison",
    confidence: 85,
    pattern: /^(?<first>.+?) (?<verb>differs|differ) from (?<second>.+?) in that (?<difference>.+)$/u,
    build: ({ first, verb, second, difference }, context) =>
      isClearSubject(first) && isClearSubject(second)
        ? {
            term: `${asTerm(first, context)} and ${asTerm(second, context)}`,
            question: `How ${doesOrDo(verb)} ${asMidSentence(first, context)} differ from ${second}?`,
            answer: difference,
          }
        : null,
  },
  {
    // "Unlike a resistor, a capacitor stores energy."
    category: "comparison",
    confidence: 80,
    pattern: /^(?:Unlike|In contrast to|Compared (?:with|to)) (?<other>[^,]+), (?<clause>.+)$/u,
    build: ({ other, clause }) => {
      const subject = findClauseSubject(clause);
      return subject && isClearSubject(other) && isClearSubject(subject.text)
        ? {
            term: `${subject.text.replace(/^(?:the|a|an) /i, "")} and ${other.replace(/^(?:the|a|an) /i, "")}`,
            question: `How ${subject.plural ? "do" : "does"} ${subject.text} differ from ${other}?`,
            answer: clause,
          }
        : null;
    },
  },
  {
    // "Resistance: the opposition to the flow of current" (also with a spaced dash).
    category: "terminology",
    confidence: 90,
    allowsIncompleteSentence: true,
    pattern: /^(?<term>[^:–—]{2,60}?)\s*(?::|\s[–—-]\s)\s*(?<meaning>.+)$/u,
    build: ({ term, meaning }, context) =>
      isClearSubject(term, 5) &&
      !labelWords.has(term.toLowerCase().replace(/\s*\d+$/, "")) &&
      !/^\d/.test(term) &&
      countWords(meaning) >= 3
        ? {
            term: asTerm(term, context),
            question: `What is meant by ${asMidSentence(term, context)}?`,
            answer: meaning,
          }
        : null,
  },
  {
    // "Voltage is defined as the energy transferred per unit charge."
    category: "definition",
    confidence: 100,
    pattern: /^(?<subject>.+?) (?<verb>is|are|can be) defined as (?<meaning>.+)$/u,
    build: ({ subject, verb, meaning }, context) =>
      isClearSubject(subject)
        ? {
            term: asTerm(subject, context),
            question: `How ${verb === "can be" ? "can" : verb} ${asMidSentence(subject, context)} ${verb === "can be" ? "be " : ""}defined?`,
            answer: meaning,
          }
        : null,
  },
  {
    // "Impedance refers to the total opposition to alternating current."
    category: "definition",
    confidence: 95,
    pattern: /^(?<subject>.+?) (?<verb>refers|refer) to (?<meaning>.+)$/u,
    build: ({ subject, verb, meaning }, context) =>
      isClearSubject(subject)
        ? {
            term: asTerm(subject, context),
            question: `What ${doesOrDo(verb)} ${asMidSentence(subject, context)} refer to?`,
            answer: meaning,
          }
        : null,
  },
  {
    // "The ratio of stress to strain is known as Young's modulus."
    category: "definition",
    confidence: 95,
    pattern: /^(?<description>(?:[Tt]he|An?) .+?) (?<verb>is|are) (?<naming>known as|called|termed) (?<name>.+)$/u,
    build: ({ description, verb, naming, name }) => {
      // The description may be long and may contain "which" ("the rate at which ..."),
      // but it must not point back to earlier text with "this", "it" or "they".
      const descriptionWords = getWords(description).map((word) => word.toLowerCase());
      const isClearDescription =
        descriptionWords.length <= 15 &&
        !descriptionWords.some((word) => ["this", "these", "those", "it", "its", "they", "their"].includes(word)) &&
        !vagueNouns.has(descriptionWords[1]) &&
        !/[;:!?]/.test(description);
      return isClearDescription && isClearSubject(name)
        ? {
            term: name,
            question: `What ${verb} ${lowercaseFirstLetter(description)} ${naming === "known as" ? "known as" : naming}?`,
            answer: name,
          }
        : null;
    },
  },
  {
    // "Young's modulus is the ratio of stress to strain."  "A resistor is a component that ..."
    category: "definition",
    confidence: 100,
    pattern:
      /^(?<subject>.+?) (?<verb>is|are) (?<meaning>(?:a|an|the|one of the|a type of|a kind of|a form of) .+)$/u,
    build: ({ subject, verb, meaning }, context) =>
      isClearSubject(subject) && !vagueMeaningStarts.test(meaning) && countWords(meaning) >= 4
        ? {
            term: asTerm(subject, context),
            question: `What ${verb} ${asMidSentence(subject, context)}?`,
            answer: meaning,
            category: /^(?:a|the) process\b/i.test(meaning) ? "process" : "definition",
          }
        : null,
  },
  {
    // "Semiconductors are materials whose conductivity lies between ..."
    category: "definition",
    confidence: 90,
    pattern:
      /^(?<subject>[\p{L}' -]+?s) are (?<meaning>\p{Ll}+s (?:that|which|who|whose|with|in|of|used|made) .+)$/u,
    build: ({ subject, meaning }, context) =>
      isClearSubject(subject, 4) && countWords(meaning) >= 4
        ? { term: asTerm(subject, context), question: `What are ${asMidSentence(subject, context)}?`, answer: meaning }
        : null,
  },
  {
    // "Annealing involves heating a metal and cooling it slowly."
    category: "process",
    confidence: 90,
    pattern: /^(?<subject>.+?) (?<verb>involves|involve) (?<steps>.+)$/u,
    build: ({ subject, verb, steps }, context) =>
      isClearSubject(subject)
        ? {
            term: asTerm(subject, context),
            question: `What ${doesOrDo(verb)} ${asMidSentence(subject, context)} involve?`,
            answer: steps,
          }
        : null,
  },
  {
    // "Resonance occurs when the driving frequency equals the natural frequency."
    category: "process",
    confidence: 90,
    pattern: /^(?<subject>.+?) (?<verb>occurs|occur|happens|happen) (?<condition>when .+)$/u,
    build: ({ subject, verb, condition }, context) =>
      isClearSubject(subject)
        ? {
            term: asTerm(subject, context),
            question: `When ${doesOrDo(verb)} ${asMidSentence(subject, context)} ${verb.replace(/s$/, "")}?`,
            answer: condition,
          }
        : null,
  },
  {
    // "A transformer works by electromagnetic induction."
    category: "process",
    confidence: 85,
    pattern: /^(?<subject>.+?) (?<verb>works|work|operates|operate) (?<method>by .+)$/u,
    build: ({ subject, verb, method }, context) =>
      isClearSubject(subject)
        ? {
            term: asTerm(subject, context),
            question: `How ${doesOrDo(verb)} ${asMidSentence(subject, context)} ${verb.replace(/s$/, "")}?`,
            answer: method,
          }
        : null,
  },
  {
    // "The first step in welding is cleaning the surfaces."
    category: "process",
    confidence: 90,
    pattern:
      /^(?<lead>[Tt]he (?:first|second|third|fourth|final|last) (?:step|stage|phase)) (?<preposition>in|of) (?<process>.+?) is (?<step>.+)$/u,
    build: ({ lead, preposition, process, step }, context) =>
      isClearSubject(process)
        ? {
            term: asTerm(process, context),
            question: `What is ${lowercaseFirstLetter(lead)} ${preposition} ${asMidSentence(process, context)}?`,
            answer: step,
          }
        : null,
  },
  {
    // "Friction causes heating in moving parts."
    category: "cause and effect",
    confidence: 85,
    pattern: /^(?<cause>.+?) (?<verb>causes|cause|leads to|lead to|results in|result in) (?<effect>.+)$/u,
    build: ({ cause, verb, effect }, context) => {
      const [firstVerbWord, ...rest] = verb.split(" ");
      const baseVerb = [firstVerbWord.replace(/s$/, ""), ...rest].join(" ");
      return isClearSubject(cause, 8)
        ? {
            term: asTerm(cause, context),
            question: `What ${doesOrDo(firstVerbWord)} ${asMidSentence(cause, context)} ${baseVerb}?`,
            answer: effect,
          }
        : null;
    },
  },
  {
    // "Corrosion is caused by a reaction between a metal and its environment."
    category: "cause and effect",
    confidence: 85,
    pattern: /^(?<effect>.+?) (?<verb>is|are) (?<link>caused by|due to) (?<cause>.+)$/u,
    build: ({ effect, verb, link, cause }, context) =>
      isClearSubject(effect, 8)
        ? {
            term: asTerm(effect, context),
            question:
              link === "caused by"
                ? `What causes ${asMidSentence(effect, context)}?`
                : `What ${verb} ${asMidSentence(effect, context)} due to?`,
            answer: cause,
          }
        : null,
  },
  {
    // "A series circuit consists of components connected along a single path."
    category: "fact",
    confidence: 90,
    pattern: /^(?<subject>.+?) (?<verb>consists|consist) of (?<parts>.+)$/u,
    build: ({ subject, verb, parts }, context) =>
      isClearSubject(subject)
        ? {
            term: asTerm(subject, context),
            question: `What ${doesOrDo(verb)} ${asMidSentence(subject, context)} consist of?`,
            answer: parts,
          }
        : null,
  },
  {
    // "Bronze is made of copper and tin."
    category: "fact",
    confidence: 90,
    pattern: /^(?<subject>.+?) (?<verb>is|are) (?<made>made up of|made of|composed of) (?<parts>.+)$/u,
    build: ({ subject, verb, made, parts }, context) =>
      isClearSubject(subject)
        ? {
            term: asTerm(subject, context),
            question: `What ${verb} ${asMidSentence(subject, context)} ${made}?`,
            answer: parts,
          }
        : null,
  },
  {
    // "A multimeter is used to measure voltage."  "Copper is used for wiring."
    category: "fact",
    confidence: 85,
    pattern: /^(?<subject>.+?) (?<verb>is|are) used (?<purpose>(?:to|for) .+)$/u,
    build: ({ subject, verb, purpose }, context) =>
      isClearSubject(subject)
        ? {
            term: asTerm(subject, context),
            question: `What ${verb} ${asMidSentence(subject, context)} used for?`,
            // "to measure voltage" is kept whole; "for wiring" loses its "for".
            answer: purpose.replace(/^for /, ""),
          }
        : null,
  },
  {
    // "The resistance of a wire depends on its length."
    category: "fact",
    confidence: 85,
    pattern: /^(?<subject>.+?) (?<verb>depends|depend) (?<preposition>on|upon) (?<what>.+)$/u,
    build: ({ subject, verb, preposition, what }, context) =>
      isClearSubject(subject, 8)
        ? {
            term: asTerm(subject, context),
            question: `What ${doesOrDo(verb)} ${asMidSentence(subject, context)} depend ${preposition}?`,
            answer: what,
          }
        : null,
  },
  {
    // "The pressure of a gas is inversely proportional to its volume."
    category: "fact",
    confidence: 85,
    pattern: /^(?<subject>.+?) (?<verb>is|are) (?<kind>(?:directly |inversely )?proportional) to (?<what>.+)$/u,
    build: ({ subject, verb, kind, what }, context) =>
      isClearSubject(subject, 8)
        ? {
            term: asTerm(subject, context),
            question: `What ${verb} ${asMidSentence(subject, context)} ${kind} to?`,
            answer: what,
          }
        : null,
  },
];

// Finds the subject at the start of a clause, such as "a capacitor" in
// "a capacitor stores energy". It looks for the first verb: a helping verb such
// as "is" or "can", or a word ending in "s" after a short subject.
// Returns { text, plural } or null when no subject can be found reliably.
const helpingVerbs = new Set("is are has have can cannot does do must will may should".split(" "));

function findClauseSubject(clause) {
  const words = getWords(clause);
  // After "a", "an" or "the" the next word is part of the subject, never the verb.
  const firstPossibleVerb = /^(?:a|an|the)$/i.test(words[0]) ? 2 : 1;

  for (let index = 1; index < Math.min(words.length, 6); index++) {
    const word = words[index].toLowerCase();
    // [^s]s$ means "ends in s but not ss", which skips words such as "process".
    if (helpingVerbs.has(word) || (index >= firstPossibleVerb && /^[a-z]+[^s]s$/.test(word))) {
      return {
        text: words.slice(0, index).join(" "),
        plural: ["are", "have", "do"].includes(word),
      };
    }
  }
  return null;
}

// ---------- Acronyms in brackets ----------

// Finds "random access memory (RAM)" anywhere in a sentence. It walks backwards
// from the bracket, matching each word's first letter to the acronym's letters,
// so "The central processing unit (CPU)" gives "central processing unit".
const minorAcronymWords = new Set(["of", "and", "the", "for", "in", "on", "to", "a", "an", "&"]);

function findBracketedAcronyms(text) {
  const found = [];
  for (const match of text.matchAll(/\((?<acronym>\p{Lu}[\p{Lu}\d&]{1,7})s?\)/gu)) {
    const letters = [...match.groups.acronym.replace(/[^\p{Lu}]/gu, "")];
    const wordsBefore = getWords(text.slice(0, match.index));
    let letterIndex = letters.length - 1;
    let wordIndex = wordsBefore.length - 1;

    while (letterIndex >= 0 && wordIndex >= 0) {
      const word = wordsBefore[wordIndex];
      // "light-emitting" supplies two letters: l and e.
      const initials = word.split("-").map((part) => part.charAt(0).toUpperCase());
      const expected = letters.slice(letterIndex - initials.length + 1, letterIndex + 1).join("");
      if (initials.join("") === expected) {
        letterIndex -= initials.length;
      } else if (initials[0] === letters[letterIndex]) {
        letterIndex -= 1;
      } else if (!minorAcronymWords.has(word.toLowerCase()) || letterIndex === letters.length - 1) {
        break;
      }
      wordIndex--;
    }

    if (letterIndex < 0) {
      const expansion = wordsBefore.slice(wordIndex + 1).join(" ");
      if (/^[\p{L}][\p{L} -]+$/u.test(expansion)) {
        found.push({ acronym: match.groups.acronym, expansion });
      }
    }
  }
  return found;
}

// ---------- Running the rules ----------

// Linking words removed from the start of a sentence. They do not change the fact itself.
const linkingStart =
  /^(?:However|Therefore|Thus|Hence|Furthermore|Moreover|In addition|Also|In other words|Note that|Recall that|Remember that),?\s+/;

// Turns a sentence into the statement the rules are tried on.
function prepareStatement(sentence) {
  let text = sentence.text.trim();
  if (/\?["'”’)\]]*$/.test(text)) {
    return null; // Questions in the notes are not facts.
  }
  const isComplete = /[.!]["'”’)\]]*$/.test(text) || sentence.fromBullet;
  text = text.replace(/[.!]+$/, "");
  const withoutLinkingWord = text.replace(linkingStart, "");
  // "However, steel rusts" becomes "Steel rusts".
  if (withoutLinkingWord !== text) {
    text = capitaliseFirstLetter(withoutLinkingWord);
  }
  return { text, isComplete };
}

function makeCard(parts, category, confidence, sentence) {
  const notes = [];
  let score = confidence;
  if (confidence < 100) {
    notes.push("Less reliable sentence pattern");
  }
  if (sentence.fromBullet) {
    score -= 5;
    notes.push("From a bullet point");
  }
  return {
    category: parts.category ?? category,
    term: parts.term.trim(),
    question: parts.question.replace(/\s+/g, " ").trim(),
    answer: formatAnswer(parts.answer),
    sourceText: sentence.text,
    startPage: sentence.startPage,
    endPage: sentence.endPage,
    qualityScore: score,
    qualityNotes: notes,
  };
}

// Copies the answer as written, with a capital first letter and a final full stop.
function formatAnswer(text) {
  const trimmed = text.trim().replace(/[\s,;:]+$/, "");
  const capitalised = capitaliseFirstLetter(trimmed);
  return /[.!?]$/.test(capitalised) ? capitalised : `${capitalised}.`;
}

// Returns the candidate cards for one sentence: at most one from the main rules,
// plus one for each acronym written in brackets.
export function generateCardsFromSentence(sentence, context) {
  const statement = prepareStatement(sentence);
  if (!statement) {
    return [];
  }
  const cards = [];

  if (statement.isComplete) {
    for (const { acronym, expansion } of findBracketedAcronyms(statement.text)) {
      cards.push(
        makeCard(
          { term: acronym, question: `What does ${acronym} stand for?`, answer: expansion },
          "acronym",
          95,
          sentence
        )
      );
    }
  }

  for (const rule of rules) {
    if (!statement.isComplete && !rule.allowsIncompleteSentence) {
      continue;
    }
    const match = statement.text.match(rule.pattern);
    const parts = match && rule.build({ ...match.groups }, context, match.groups);
    if (parts) {
      cards.push(makeCard(parts, rule.category, rule.confidence, sentence));
      break;
    }
  }
  return cards;
}

// Lets the browser update the page (for example, the progress bar) between batches.
function waitForNextTask() {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

export async function generateCards(cleanedDocument, { onProgress = () => {}, signal } = {}) {
  const { sentences, capitalisedWords } = cleanedDocument;
  const context = { capitalisedWords };
  const cards = [];
  const batchSize = 200;

  for (let index = 0; index < sentences.length; index++) {
    if (index % batchSize === 0) {
      onProgress(index, sentences.length);
      await waitForNextTask();
      signal?.throwIfAborted();
    }
    cards.push(...generateCardsFromSentence(sentences[index], context));
  }
  onProgress(sentences.length, sentences.length);
  return cards;
}
