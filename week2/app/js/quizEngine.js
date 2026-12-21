// quizEngine.js: the rules of a quiz, with no page code.
//
// A quiz is a plain object. Every function takes a quiz and returns a NEW quiz,
// leaving the old one unchanged (like studyProgress.js). This makes the rules easy
// to test, and means a quiz can be saved and restored as it is.
//
// quiz = {
//   mode: "standard" | "unlimited",   (unlimited: see unlimitedMode.js)
//   status: "active" | "complete" | "abandoned",
//   questions: [ { id, cardId, category, question, options: [4 strings],
//                  correctIndex, sourceText, startPage, endPage } ],   in quiz order
//   position: 0,                      index of the current question
//   answers: [ { questionId, cardId, selectedIndex, correctIndex,
//                selectedAnswer, correctAnswer, isCorrect } ],      in answer order
//   attempt: 1,                       goes up by one on each retry
//   startedAt, finishedAt,            times in milliseconds (finishedAt is null until the end)
//   highScoreAtStart,                 unlimited quizzes only
// }
//
// The answers list is the "answer history". It is kept whole when the quiz ends,
// so Milestone 6 can build grades and performance reports from it.

import { shuffle } from "./questionBank.js";

export const quizStatuses = ["active", "complete", "abandoned"];

// Starts a quiz with "count" different questions picked at random from the bank.
// The order of the questions, and the order of each question's options, are random.
// "random" can be replaced in tests to make the result predictable.
export function createQuiz(bankQuestions, count, { random = Math.random, now = Date.now() } = {}) {
  const chosen = shuffle(bankQuestions, random).slice(0, Math.max(0, Math.min(count, bankQuestions.length)));
  return {
    mode: "standard",
    status: chosen.length > 0 ? "active" : "complete",
    questions: chosen.map((question) => createQuizQuestion(question, random)),
    position: 0,
    answers: [],
    attempt: 1,
    startedAt: now,
    finishedAt: chosen.length > 0 ? null : now,
  };
}

// Puts the correct answer at a random place among the three wrong ones.
function createQuizQuestion(bankQuestion, random) {
  const options = shuffle([bankQuestion.correctAnswer, ...bankQuestion.distractors], random);
  return {
    id: bankQuestion.id,
    cardId: bankQuestion.cardId,
    category: bankQuestion.category,
    question: bankQuestion.question,
    options,
    correctIndex: options.indexOf(bankQuestion.correctAnswer),
    sourceText: bankQuestion.sourceText,
    startPage: bankQuestion.startPage,
    endPage: bankQuestion.endPage,
  };
}

export function getCurrentQuestion(quiz) {
  return quiz.questions[quiz.position] ?? null;
}

// The answer given to the current question, or null if it has not been answered.
export function getCurrentAnswer(quiz) {
  const question = getCurrentQuestion(quiz);
  return question ? (quiz.answers.find((answer) => answer.questionId === question.id) ?? null) : null;
}

export function isLastQuestion(quiz) {
  return quiz.position === quiz.questions.length - 1;
}

// Records the answer to the current question. Nothing changes if the quiz is not
// active, the option does not exist, or the question was already answered, so a
// question can never be answered twice (not even by clicking twice quickly, or by
// refreshing the page, because the saved quiz already contains the answer).
//
// In Unlimited Mode the quiz is complete at once after a wrong answer, or after the
// last question. Ending it here, rather than when the user moves on, means the end
// is saved together with the answer.
export function submitAnswer(quiz, selectedIndex, now = Date.now()) {
  const question = getCurrentQuestion(quiz);
  if (quiz.status !== "active" || !question || getCurrentAnswer(quiz)) {
    return quiz;
  }
  if (!Number.isInteger(selectedIndex) || selectedIndex < 0 || selectedIndex >= question.options.length) {
    return quiz;
  }
  const answer = {
    questionId: question.id,
    cardId: question.cardId,
    selectedIndex,
    correctIndex: question.correctIndex,
    selectedAnswer: question.options[selectedIndex],
    correctAnswer: question.options[question.correctIndex],
    isCorrect: selectedIndex === question.correctIndex,
  };
  const answered = { ...quiz, answers: [...quiz.answers, answer] };
  if (quiz.mode === "unlimited" && (!answer.isCorrect || isLastQuestion(quiz))) {
    return { ...answered, status: "complete", finishedAt: now };
  }
  return answered;
}

// Moves on after an answer. After the last question, the quiz is complete.
// Nothing changes until the current question has been answered.
export function goToNextQuestion(quiz, now = Date.now()) {
  if (quiz.status !== "active" || !getCurrentAnswer(quiz)) {
    return quiz;
  }
  if (isLastQuestion(quiz)) {
    return { ...quiz, status: "complete", finishedAt: now };
  }
  return { ...quiz, position: quiz.position + 1 };
}

// Counts for the score display. The percentage is of all questions in the quiz,
// kept unrounded, so grading (grading.js) can compare it with exact boundaries.
// It is calculated as (correct × 100) / total rather than (correct / total) × 100:
// the same formula, but multiplying first keeps whole-number results exact. For
// example (29 / 50) × 100 gives 57.99999999999999 on a computer, while
// (29 × 100) / 50 gives exactly 58. Whenever the true percentage is a whole number,
// this order gives it exactly, so a score on a grade boundary is never misjudged.
export function getScore(quiz) {
  const correct = quiz.answers.filter((answer) => answer.isCorrect).length;
  const total = quiz.questions.length;
  return {
    total,
    answered: quiz.answers.length,
    correct,
    incorrect: quiz.answers.length - correct,
    percentage: total === 0 ? 0 : (correct * 100) / total,
  };
}

// The percentage for display: at most two decimal places, CUT OFF (truncated)
// rather than rounded. Rounding could push a score up across a grade boundary:
// 79.996% would round to "80%" although it is a Distinction. Truncating can only
// lower the displayed number, and never below the boundary the true score has
// reached, because every boundary is a whole number. So the displayed number
// always lies in the same grade band as the true score.
//   80 → "80%"   66.666… → "66.66%"   79.996 → "79.99%"   57.142… → "57.14%"
// The grade itself is always decided from the unrounded percentage (grading.js).
export function formatPercentage(percentage) {
  // The tiny 1e-9 guards against a whole number stored as, say, 6999.999999999999
  // after multiplying by 100, which would otherwise be cut down to 69.99.
  const truncated = Math.floor(percentage * 100 + 1e-9) / 100;
  return `${truncated}%`;
}

// Retry: the same questions, in a new random order with newly shuffled options.
export function restartQuiz(quiz, { random = Math.random, now = Date.now() } = {}) {
  const bankQuestions = quiz.questions.map((question) => ({
    ...question,
    correctAnswer: question.options[question.correctIndex],
    distractors: question.options.filter((option, index) => index !== question.correctIndex),
  }));
  const fresh = createQuiz(bankQuestions, bankQuestions.length, { random, now });
  return { ...fresh, mode: quiz.mode, attempt: quiz.attempt + 1 };
}

// Gives up the quiz. The answers so far are kept in the returned object, but the
// session (studySession.js) does not store an abandoned quiz.
export function abandonQuiz(quiz, now = Date.now()) {
  return quiz.status === "active" ? { ...quiz, status: "abandoned", finishedAt: now } : quiz;
}

// Checks a quiz restored after a refresh. Everything must fit together, or the
// quiz is thrown away: a damaged quiz could otherwise let a question be answered
// again, or show answers that do not belong to its questions.
export function isValidQuiz(quiz, flashcards) {
  if (quiz === null || typeof quiz !== "object" || !["standard", "unlimited"].includes(quiz.mode) || !quizStatuses.includes(quiz.status)) {
    return false;
  }
  const { questions, answers, position } = quiz;
  if (!Array.isArray(questions) || questions.length === 0 || !Array.isArray(answers)) {
    return false;
  }
  const cardIds = new Set(flashcards.map((card) => card.id));
  const questionIds = new Set();
  for (const question of questions) {
    if (!isValidQuestion(question, cardIds) || questionIds.has(question.id)) {
      return false;
    }
    questionIds.add(question.id);
  }

  // Answers must follow the question order, one per question, up to the current one.
  if (answers.length > questions.length) {
    return false;
  }
  const answersMatch = answers.every((answer, index) => {
    const question = questions[index];
    return (
      answer !== null &&
      typeof answer === "object" &&
      answer.questionId === question.id &&
      answer.cardId === question.cardId &&
      Number.isInteger(answer.selectedIndex) &&
      answer.selectedIndex >= 0 &&
      answer.selectedIndex < question.options.length &&
      answer.correctIndex === question.correctIndex &&
      answer.selectedAnswer === question.options[answer.selectedIndex] &&
      answer.correctAnswer === question.options[question.correctIndex] &&
      answer.isCorrect === (answer.selectedIndex === question.correctIndex)
    );
  });
  if (!answersMatch || !Number.isInteger(position) || !Number.isInteger(quiz.attempt) || quiz.attempt < 1) {
    return false;
  }
  if (!Number.isFinite(quiz.startedAt) || !(quiz.finishedAt === null || Number.isFinite(quiz.finishedAt))) {
    return false;
  }
  if (quiz.mode === "unlimited") {
    return isValidUnlimitedState(quiz);
  }
  if (quiz.status === "complete") {
    return answers.length === questions.length && position === questions.length - 1;
  }
  // While active, the current question is either the next to answer, or the one
  // just answered (waiting for "Next").
  return position >= 0 && position < questions.length && (answers.length === position || answers.length === position + 1);
}

// An unlimited quiz ends at the first wrong answer or after the last question, and at
// no other time. So a wrong answer can only be the last one, in a finished quiz.
function isValidUnlimitedState({ status, questions, answers, position, highScoreAtStart }) {
  if (!Number.isInteger(highScoreAtStart) || highScoreAtStart < 0) {
    return false;
  }
  const firstWrong = answers.findIndex((answer) => !answer.isCorrect);
  const hasEnded = firstWrong !== -1 || answers.length === questions.length;
  if (firstWrong !== -1 && firstWrong !== answers.length - 1) {
    return false;
  }
  if (hasEnded) {
    return status === "complete" && position === answers.length - 1;
  }
  return status === "active" && position >= 0 && (answers.length === position || answers.length === position + 1);
}

function isValidQuestion(question, cardIds) {
  const isText = (value) => typeof value === "string" && value.trim() !== "";
  return (
    question !== null &&
    typeof question === "object" &&
    isText(question.id) &&
    cardIds.has(question.cardId) &&
    isText(question.question) &&
    isText(question.sourceText) &&
    Array.isArray(question.options) &&
    question.options.length === 4 &&
    question.options.every(isText) &&
    new Set(question.options).size === 4 &&
    Number.isInteger(question.correctIndex) &&
    question.correctIndex >= 0 &&
    question.correctIndex < 4 &&
    Number.isInteger(question.startPage) &&
    Number.isInteger(question.endPage)
  );
}
