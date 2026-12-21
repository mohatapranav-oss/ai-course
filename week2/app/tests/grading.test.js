// Tests for js/grading.js. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import { buildReview, filterReview, getGrade, getIncorrectCardIds, gradeQuiz, grades } from "../js/grading.js";
import { abandonQuiz, createQuiz, formatPercentage, getCurrentQuestion, goToNextQuestion, submitAnswer } from "../js/quizEngine.js";

// A bank of n simple questions, enough to make any percentage.
const makeBank = (count) =>
  Array.from({ length: count }, (_, index) => ({
    id: `question-card-${index + 1}`,
    cardId: `card-${index + 1}`,
    category: "definition",
    question: `What is term ${index + 1}?`,
    correctAnswer: `Answer ${index + 1}.`,
    distractors: [`Wrong ${index + 1}a.`, `Wrong ${index + 1}b.`, `Wrong ${index + 1}c.`],
    sourceText: `Term ${index + 1} is answer ${index + 1}.`,
    startPage: (index % 3) + 1,
    endPage: (index % 3) + 1,
  }));

// Plays a whole quiz of "total" questions, answering "correct" of them correctly.
function playQuiz(total, correct, { wrongAt } = {}) {
  let quiz = createQuiz(makeBank(total), total);
  for (let index = 0; quiz.status === "active"; index++) {
    const question = getCurrentQuestion(quiz);
    const isCorrect = wrongAt ? !wrongAt.includes(index) : index < correct;
    quiz = goToNextQuestion(submitAnswer(quiz, isCorrect ? question.correctIndex : (question.correctIndex + 1) % 4));
  }
  return quiz;
}

const messages = {
  HD: "Congratulations! You have passed the quiz with a High Distinction",
  D: "Congratulations! You have passed the quiz with a Distinction",
  C: "Congratulations! You have passed the quiz with a Credit",
  P: "Congratulations! You have passed the quiz",
  N: "You have failed the quiz. Keep practising and try again!",
};

test("the grade messages are exactly as specified", () => {
  for (const grade of grades) {
    assert.equal(grade.message, messages[grade.code], grade.code);
  }
  assert.deepEqual(
    grades.map((grade) => [grade.code, grade.name]),
    [["HD", "High Distinction"], ["D", "Distinction"], ["C", "Credit"], ["P", "Pass"], ["N", "Fail"]]
  );
});

test("grade boundaries", () => {
  const expected = {
    100: "HD", 80: "HD",
    79: "D", 70: "D",
    69: "C", 60: "C",
    59: "P", 50: "P",
    49: "N", 0: "N",
  };
  for (const [percentage, code] of Object.entries(expected)) {
    assert.equal(getGrade(Number(percentage)).code, code, `${percentage}%`);
  }
});

test("fractional percentages just below a boundary get the lower grade", () => {
  const expected = { 79.99: "D", 69.99: "C", 59.99: "P", 49.99: "N", 80.01: "HD", 50.0001: "P", 79.999999: "D" };
  for (const [percentage, code] of Object.entries(expected)) {
    assert.equal(getGrade(Number(percentage)).code, code, `${percentage}%`);
  }
});

test("finished quizzes are graded from their real answers at every boundary", () => {
  // [questions, correct, expected percentage, expected grade]
  const cases = [
    [10, 10, 100, "HD"],
    [10, 8, 80, "HD"],
    [100, 79, 79, "D"],
    [10, 7, 70, "D"],
    [100, 69, 69, "C"],
    [10, 6, 60, "C"],
    [100, 59, 59, "P"],
    [10, 5, 50, "P"],
    [100, 49, 49, "N"],
    [10, 0, 0, "N"],
  ];
  for (const [total, correct, percentage, code] of cases) {
    const result = gradeQuiz(playQuiz(total, correct));
    assert.equal(result.correct, correct);
    assert.equal(result.incorrect, total - correct);
    assert.equal(result.total, total);
    assert.equal(result.percentage, percentage, `${correct}/${total}`);
    assert.equal(result.grade.code, code, `${correct}/${total}`);
    assert.equal(result.grade.message, messages[code]);
  }
});

test("real quizzes just below a boundary: 7999/10000, 6999/10000, 4999/10000", () => {
  // Built directly (answering 10,000 questions one by one would be slow).
  for (const [correct, code] of [[7999, "D"], [6999, "C"], [5999, "P"], [4999, "N"]]) {
    const total = 10000;
    const questions = Array.from({ length: total }, (_, index) => ({ id: `q${index}`, cardId: `c${index}`, options: ["a", "b", "c", "d"], correctIndex: 0 }));
    const answers = questions.map((question, index) => ({ questionId: question.id, cardId: question.cardId, isCorrect: index < correct }));
    const result = gradeQuiz({ status: "complete", questions, answers });
    assert.equal(result.percentage, correct / 100);
    assert.equal(result.grade.code, code, `${correct / 100}%`);
  }
});

test("scores that are not whole numbers use the unrounded value", () => {
  // [questions, correct, grade]: 66.67% C, 33.33% N, 57.14% P, 71.43% D, 85.71% HD
  for (const [total, correct, code] of [[3, 2, "C"], [3, 1, "N"], [7, 4, "P"], [7, 5, "D"], [7, 6, "HD"]]) {
    const result = gradeQuiz(playQuiz(total, correct));
    assert.equal(result.percentage, (correct * 100) / total);
    assert.equal(result.grade.code, code, `${correct}/${total}`);
  }
});

test("unfinished, abandoned, empty or missing quizzes get no grade", () => {
  const unfinished = submitAnswer(createQuiz(makeBank(5), 5), 0);
  assert.equal(gradeQuiz(unfinished), null);
  assert.equal(gradeQuiz(abandonQuiz(unfinished)), null);
  assert.equal(gradeQuiz(createQuiz([], 5)), null);
  assert.equal(gradeQuiz(null), null);
  // "complete" but with a missing answer (damaged data) is not graded either.
  const done = playQuiz(4, 4);
  assert.equal(gradeQuiz({ ...done, answers: done.answers.slice(1) }), null);
});

test("the review lists every question in order with the right answers", () => {
  const quiz = playQuiz(5, 0, { wrongAt: [1, 3] });
  const review = buildReview(quiz);
  assert.equal(review.length, 5);
  review.forEach((item, index) => {
    const question = quiz.questions[index];
    const answer = quiz.answers[index];
    assert.equal(item.number, index + 1);
    assert.equal(item.question, question.question);
    assert.equal(item.cardId, question.cardId);
    assert.equal(item.selectedAnswer, question.options[answer.selectedIndex]);
    assert.equal(item.correctAnswer, question.options[question.correctIndex]);
    assert.equal(item.isCorrect, ![1, 3].includes(index));
    assert.equal(item.sourceText, question.sourceText);
    assert.equal(item.startPage, question.startPage);
  });
  // A wrong answer shows a different selected and correct answer.
  assert.notEqual(review[1].selectedAnswer, review[1].correctAnswer);
  assert.equal(review[0].selectedAnswer, review[0].correctAnswer);
});

test("review filters", () => {
  const review = buildReview(playQuiz(6, 0, { wrongAt: [0, 2, 5] }));
  assert.equal(filterReview(review, "all").length, 6);
  assert.deepEqual(filterReview(review, "correct").map((item) => item.number), [2, 4, 5]);
  assert.deepEqual(filterReview(review, "incorrect").map((item) => item.number), [1, 3, 6]);
  const perfect = buildReview(playQuiz(3, 3));
  assert.deepEqual(filterReview(perfect, "incorrect"), []);
});

test("the cards behind wrong answers are found once each", () => {
  const quiz = playQuiz(6, 0, { wrongAt: [0, 2, 5] });
  const expected = [0, 2, 5].map((index) => quiz.questions[index].cardId);
  assert.deepEqual(getIncorrectCardIds(quiz), expected);
  assert.deepEqual(getIncorrectCardIds(playQuiz(4, 4)), []);
});

test("the displayed percentage always shows the same grade as the awarded one", () => {
  // Every possible score in quizzes of 1 to 500 questions, plus scores just below
  // each boundary: the number shown must fall in the band of the grade awarded.
  const percentages = [];
  for (let total = 1; total <= 500; total++) {
    for (let correct = 0; correct <= total; correct++) {
      percentages.push((correct * 100) / total);
    }
  }
  for (const boundary of [50, 60, 70, 80]) {
    percentages.push(boundary - 0.01, boundary - 0.001, boundary - 0.0001, boundary - 1e-7, boundary);
  }
  for (const percentage of percentages) {
    const shown = Number(formatPercentage(percentage).replace("%", ""));
    assert.equal(getGrade(shown).code, getGrade(percentage).code, `${percentage} shown as ${shown}`);
    assert.ok(shown <= percentage + 1e-9, "never shown higher than the real score");
    assert.ok(percentage - shown < 0.01 + 1e-9, "at most 0.01 lower");
    assert.ok(/^\d+(\.\d{1,2})?%$/.test(formatPercentage(percentage)), "at most two decimal places");
  }
});

test("near-boundary scores in finished quizzes: 7999/10000 is shown as 79.99%, not 80%", () => {
  for (const [correct, shown, code] of [[7999, "79.99%", "D"], [6999, "69.99%", "C"], [4999, "49.99%", "N"], [8000, "80%", "HD"]]) {
    const total = 10000;
    const questions = Array.from({ length: total }, (_, index) => ({ id: `q${index}`, cardId: `c${index}`, options: ["a", "b", "c", "d"], correctIndex: 0 }));
    const answers = questions.map((question, index) => ({ questionId: question.id, cardId: question.cardId, isCorrect: index < correct }));
    const result = gradeQuiz({ status: "complete", questions, answers });
    assert.equal(formatPercentage(result.percentage), shown);
    assert.equal(result.grade.code, code);
  }
});
