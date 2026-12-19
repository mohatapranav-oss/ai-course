// config.js: values that control the app, kept together so they are easy to change.

export const pdfLimits = {
  maxFileSizeMb: 50,
  maxPageCount: 300,
  // Below this many letters and numbers, there is too little text to study from.
  // Scanned pages are pictures of text, so they usually contain none at all.
  minReadableCharacters: 50,
};

export const flashcardSettings = {
  // Every card starts at 100 and loses points for warning signs (see cardValidator.js).
  // Cards scoring below this are left out. Raise it for fewer, safer cards;
  // lower it for more cards that need more checking.
  minimumQualityScore: 60,

  // Longer answers are hard to learn from and more likely to be mismatched.
  maxAnswerWords: 40,
  maxQuestionWords: 30,

  // Two cards asking the same question are duplicates when at least this share
  // of their important answer words is the same (0 = nothing shared, 1 = identical).
  duplicateAnswerSimilarity: 0.6,

  // An answer must be copied from its source sentence. Only the first capital
  // letter and the final full stop may differ.
  answerMustAppearInSource: true,

  // Below this many cards, the app explains why so few were found.
  fewCardsWarning: 5,
};

export const quizSettings = {
  // Every question has one correct answer and this many wrong ones.
  distractorsPerQuestion: 3,

  // Two answers count as the same answer (so they can never appear side by side)
  // when at least this share of their important words is the same.
  equivalentAnswerSimilarity: 0.8,

  // Two questions count as the same question at this share of shared words.
  // A card asking the same question can never supply wrong answers for another.
  equivalentQuestionSimilarity: 0.8,

  // The quiz lengths offered on the setup screen. "Custom" allows any other number.
  questionCountChoices: [10, 20, 30, 50],
};
