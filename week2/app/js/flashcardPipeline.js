// flashcardPipeline.js: the route from extracted text to finished flashcards.
//
//   study document → textCleaner → generator → cardValidator → flashcards
//
// The generator is chosen on the import line below. A different generator, such
// as a future AI one, only has to accept the cleaned document and return cards
// in the same shape. The cleaner and validator stay the same, so every card is
// still checked against the PDF.

import { validateCards } from "./cardValidator.js";
import { flashcardSettings } from "./config.js";
import { cleanDocument } from "./textCleaner.js";
import { generateCards } from "./generators/ruleBasedGenerator.js";

// Returns { cards, rejected, stats }.
// onProgress(sentencesChecked, totalSentences) reports progress; signal can stop the work.
export async function createFlashcards(studyDocument, { onProgress, signal, settings = flashcardSettings } = {}) {
  const cleanedDocument = cleanDocument(studyDocument);
  const candidates = await generateCards(cleanedDocument, { onProgress, signal });
  signal?.throwIfAborted();

  const { cards, rejected } = validateCards(candidates, studyDocument, settings);

  return {
    // Each card gets an id that is unique within this deck: card-1, card-2, ...
    cards: cards.map((card, index) => ({ id: `card-${index + 1}`, ...withoutId(card) })),
    rejected,
    stats: {
      sentences: cleanedDocument.sentences.length,
      candidates: candidates.length,
      kept: cards.length,
      ...cleanedDocument.stats,
    },
  };
}

function withoutId(card) {
  const { id, ...rest } = card;
  return rest;
}
