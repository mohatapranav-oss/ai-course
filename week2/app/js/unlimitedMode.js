// unlimitedMode.js: the rules that are special to Unlimited Mode, with no page code.
//
// An unlimited quiz is an ordinary quiz object (see quizEngine.js) holding EVERY
// question in the bank, in a random order, with mode: "unlimited". The engine asks
// the questions and checks the answers exactly as in a standard quiz. The only
// difference is in submitAnswer(): the first wrong answer ends the quiz.
//
// One extra value is stored: highScoreAtStart, the high score when the attempt
// began. Comparing the streak with it tells us whether this attempt beat it.

import { buildReview } from "./grading.js";
import { createQuiz, restartQuiz } from "./quizEngine.js";

// This message must stay exactly as written.
export const masteryMessage = "Congratulations! You have mastered this topic";

export function isUnlimited(quiz) {
  return quiz?.mode === "unlimited";
}

export function createUnlimitedQuiz(bankQuestions, highScore, options) {
  const quiz = createQuiz(bankQuestions, bankQuestions.length, options);
  return { ...quiz, mode: "unlimited", highScoreAtStart: highScore };
}

// A new attempt: every question again in a new order, with the streak back at 0.
export function restartUnlimitedQuiz(quiz, highScore, options) {
  return { ...restartQuiz(quiz, options), highScoreAtStart: highScore };
}

// The streak is the number of correct answers, because a wrong one ends the quiz.
// It is counted from the saved answers rather than stored, so it can never disagree
// with them.
export function getStreak(quiz) {
  return quiz.answers.filter((answer) => answer.isCorrect).length;
}

// Questions not answered yet, including the one on the screen until it is answered.
export function getRemainingCount(quiz) {
  return quiz.questions.length - quiz.answers.length;
}

export function hasBeatenHighScore(quiz) {
  return getStreak(quiz) > quiz.highScoreAtStart;
}

// The result of a finished attempt, or null if there is nothing to show: no quiz,
// a standard quiz, an unfinished quiz, or an empty question bank (which must never
// count as mastery).
export function getUnlimitedResult(quiz) {
  if (!isUnlimited(quiz) || quiz.status !== "complete" || quiz.questions.length === 0) {
    return null;
  }
  const streak = getStreak(quiz);
  const missedIndex = quiz.answers.findIndex((answer) => !answer.isCorrect);
  return {
    streak,
    total: quiz.questions.length,
    remaining: getRemainingCount(quiz),
    isMastered: streak === quiz.questions.length,
    isNewHighScore: hasBeatenHighScore(quiz),
    highScoreAtStart: quiz.highScoreAtStart,
    // The question answered wrongly, in the same form as the standard quiz review.
    missed: missedIndex === -1 ? null : buildReview(quiz)[missedIndex],
  };
}
