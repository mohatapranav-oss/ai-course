// grading.js: grades and the question-by-question review of a finished quiz.
// Like quizEngine.js it has no page code, so every rule can be tested on its own.

import { getScore } from "./quizEngine.js";

// The grade bands, from highest to lowest. A grade applies from its "minimum"
// percentage upwards, so 79.99% is a Distinction and 80% a High Distinction.
// The messages must stay exactly as written.
export const grades = [
  { code: "HD", name: "High Distinction", minimum: 80, message: "Congratulations! You have passed the quiz with a High Distinction" },
  { code: "D", name: "Distinction", minimum: 70, message: "Congratulations! You have passed the quiz with a Distinction" },
  { code: "C", name: "Credit", minimum: 60, message: "Congratulations! You have passed the quiz with a Credit" },
  { code: "P", name: "Pass", minimum: 50, message: "Congratulations! You have passed the quiz" },
  { code: "N", name: "Fail", minimum: 0, message: "You have failed the quiz. Keep practising and try again!" },
];

// The grade for a percentage. The percentage is used UNROUNDED: 79.996 is a D,
// although it is above 79.99.
export function getGrade(percentage) {
  return grades.find((grade) => percentage >= grade.minimum) ?? grades[grades.length - 1];
}

// The full result of a finished quiz, or null when the quiz cannot be graded:
// no quiz, an abandoned or unfinished quiz, or a quiz without questions. Unlimited
// quizzes are never graded: they have a streak instead (see unlimitedMode.js).
// percentage = (correct answers / total questions) × 100
export function gradeQuiz(quiz) {
  if (!quiz || quiz.mode === "unlimited" || quiz.status !== "complete" || quiz.questions.length === 0 || quiz.answers.length !== quiz.questions.length) {
    return null;
  }
  const score = getScore(quiz);
  return { ...score, grade: getGrade(score.percentage) };
}

// One entry per question, in the order they were asked, built from the answer
// history that the quiz engine records.
export function buildReview(quiz) {
  return quiz.questions.map((question, index) => {
    const answer = quiz.answers.find((item) => item.questionId === question.id);
    return {
      number: index + 1,
      questionId: question.id,
      cardId: question.cardId,
      question: question.question,
      selectedAnswer: answer ? answer.selectedAnswer : null,
      correctAnswer: question.options[question.correctIndex],
      isCorrect: answer ? answer.isCorrect : false,
      sourceText: question.sourceText,
      startPage: question.startPage,
      endPage: question.endPage,
    };
  });
}

export const reviewFilters = ["all", "correct", "incorrect"];

export function filterReview(review, filter) {
  if (filter === "correct") {
    return review.filter((item) => item.isCorrect);
  }
  if (filter === "incorrect") {
    return review.filter((item) => !item.isCorrect);
  }
  return review;
}

// The flashcards behind the questions answered wrongly, without repeats.
export function getIncorrectCardIds(quiz) {
  return [...new Set(quiz.answers.filter((answer) => !answer.isCorrect).map((answer) => answer.cardId))];
}
