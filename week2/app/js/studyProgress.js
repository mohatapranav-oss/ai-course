// studyProgress.js: the rules of study mode, with no page code.
//
// Study progress is a plain object (so it can be saved as text in sessionStorage):
//   {
//     order:       card ids in the order they are studied (changes when shuffled)
//     revisionIds: card ids in the current revision round (only in revision mode)
//     mode:        "all" or "revision"
//     position:    index of the current card in the active list
//     flipped:     true when the answer side is showing
//     marks:       { cardId: "understood" | "revision" }, a missing id means "not yet reviewed"
//   }
//
// Every function takes the progress and returns a NEW progress object rather than
// changing the old one. This makes each step easy to test and to save.
//
// Marks are stored by card id, not by position. That is why shuffling cannot lose
// them, and why marking a card twice cannot count it twice: the second mark simply
// replaces the first, and the counts are worked out from the marks every time.

export const markTypes = ["understood", "revision"];

export function createStudyProgress(cards) {
  return {
    order: cards.map((card) => card.id),
    revisionIds: [],
    mode: "all",
    position: 0,
    flipped: false,
    marks: {},
  };
}

// ---------- Reading the progress ----------

// The cards being studied right now: the whole deck, or the revision round.
export function getActiveIds(progress) {
  return progress.mode === "revision" ? progress.revisionIds : progress.order;
}

export function getCurrentCardId(progress) {
  return getActiveIds(progress)[progress.position] ?? null;
}

export function isFirstCard(progress) {
  return progress.position === 0;
}

export function isLastCard(progress) {
  return progress.position >= getActiveIds(progress).length - 1;
}

// Returns "understood", "revision" or "unreviewed".
export function getMark(progress, cardId) {
  return progress.marks[cardId] ?? "unreviewed";
}

// Counts are always calculated from the marks, never added up step by step,
// so they cannot drift out of step with the marks.
export function countMarks(progress) {
  const counts = { understood: 0, revision: 0, unreviewed: 0 };
  for (const cardId of progress.order) {
    counts[getMark(progress, cardId)]++;
  }
  return counts;
}

export function isEveryCardReviewed(progress) {
  return progress.order.length > 0 && countMarks(progress).unreviewed === 0;
}

export function hasAnyMarks(progress) {
  return Object.keys(progress.marks).length > 0;
}

// ---------- Changing the progress ----------

export function flipCard(progress) {
  return { ...progress, flipped: !progress.flipped };
}

// Moving always shows the new card's question first.
export function goToNext(progress) {
  return isLastCard(progress) ? progress : { ...progress, position: progress.position + 1, flipped: false };
}

export function goToPrevious(progress) {
  return isFirstCard(progress) ? progress : { ...progress, position: progress.position - 1, flipped: false };
}

// "Return to first card": keeps every mark and the current order.
export function returnToFirstCard(progress) {
  return { ...progress, position: 0, flipped: false };
}

// mark is "understood", "revision" or "unreviewed" (which removes the mark).
export function markCard(progress, cardId, mark) {
  if (!progress.order.includes(cardId)) {
    return progress;
  }
  const marks = { ...progress.marks };
  if (markTypes.includes(mark)) {
    marks[cardId] = mark;
  } else {
    delete marks[cardId];
  }
  return { ...progress, marks };
}

// Shuffles the active list with the Fisher–Yates method: go from the last card to
// the first, swapping each with a randomly chosen card at or before it. Every order
// is equally likely. "random" can be replaced in tests to give a fixed result.
export function shuffleCards(progress, random = Math.random) {
  const shuffled = [...getActiveIds(progress)];
  for (let index = shuffled.length - 1; index > 0; index--) {
    const other = Math.floor(random() * (index + 1));
    [shuffled[index], shuffled[other]] = [shuffled[other], shuffled[index]];
  }
  const listName = progress.mode === "revision" ? "revisionIds" : "order";
  return { ...progress, [listName]: shuffled, position: 0, flipped: false };
}

// Starts a round of only the cards marked "Needs revision", in the current order.
// Cards marked "Understood" during the round stay in it until the round ends,
// so cards never disappear while being looked at.
export function startRevision(progress) {
  const revisionIds = progress.order.filter((cardId) => progress.marks[cardId] === "revision");
  if (revisionIds.length === 0) {
    return progress;
  }
  return { ...progress, mode: "revision", revisionIds, position: 0, flipped: false };
}

// Revises a chosen set of cards, such as those answered wrongly in a quiz: each is
// marked "Needs revision", and a revision round starts with exactly these cards, in
// the current deck order. Marks on all other cards are kept. Unknown ids are ignored.
export function reviseCards(progress, cardIds) {
  const wanted = new Set(cardIds);
  const revisionIds = progress.order.filter((cardId) => wanted.has(cardId));
  if (revisionIds.length === 0) {
    return progress;
  }
  const marks = { ...progress.marks };
  for (const cardId of revisionIds) {
    marks[cardId] = "revision";
  }
  return { ...progress, marks, mode: "revision", revisionIds, position: 0, flipped: false };
}

// Back to the whole deck, staying on the same card if possible.
export function showFullDeck(progress) {
  const currentId = getCurrentCardId(progress);
  const position = Math.max(0, progress.order.indexOf(currentId));
  return { ...progress, mode: "all", revisionIds: [], position, flipped: false };
}

// "Restart study session": clears every mark and returns to the original order.
export function restartStudy(cards) {
  return createStudyProgress(cards);
}

// ---------- Checking saved progress ----------

// Saved progress comes back from browser storage, which could have been changed or
// left over from an older version of FlashQuiz. It is only used if it fits the cards.
export function isValidStudyProgress(progress, cards) {
  if (!progress || typeof progress !== "object") {
    return false;
  }
  const cardIds = cards.map((card) => card.id);
  const knownIds = new Set(cardIds);
  const { order, revisionIds, mode, position, marks } = progress;

  const isSameSet =
    Array.isArray(order) &&
    order.length === cardIds.length &&
    new Set(order).size === order.length &&
    order.every((cardId) => knownIds.has(cardId));
  const isValidRevision =
    Array.isArray(revisionIds) &&
    new Set(revisionIds).size === revisionIds.length &&
    revisionIds.every((cardId) => knownIds.has(cardId)) &&
    (mode === "all" ? revisionIds.length === 0 : mode === "revision" && revisionIds.length > 0);
  const activeLength = mode === "revision" ? revisionIds?.length : order?.length;
  const isValidPosition =
    Number.isInteger(position) && position >= 0 && (activeLength === 0 ? position === 0 : position < activeLength);
  const isValidMarks =
    marks !== null &&
    typeof marks === "object" &&
    !Array.isArray(marks) &&
    Object.entries(marks).every(([cardId, mark]) => knownIds.has(cardId) && markTypes.includes(mark));

  return isSameSet && isValidRevision && isValidPosition && isValidMarks && typeof progress.flipped === "boolean";
}
