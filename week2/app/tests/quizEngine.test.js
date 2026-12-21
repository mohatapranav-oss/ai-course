// Tests for js/quizEngine.js and js/quizLength.js. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import { createQuestionBank } from "../js/questionBank.js";
import {
  abandonQuiz,
  createQuiz,
  formatPercentage,
  getCurrentAnswer,
  getCurrentQuestion,
  getScore,
  goToNextQuestion,
  isValidQuiz,
  restartQuiz,
  submitAnswer,
} from "../js/quizEngine.js";
import { fitQuestionCount, parseQuestionCount } from "../js/quizLength.js";
import { createSampleFlashcards } from "../js/sampleDeck.js";

const cards = createSampleFlashcards();
const bank = createQuestionBank(cards).questions; // 21 questions

// Answers the current question correctly or wrongly, then moves on.
function answer(quiz, correctly) {
  const question = getCurrentQuestion(quiz);
  const choice = correctly ? question.correctIndex : (question.correctIndex + 1) % 4;
  return goToNextQuestion(submitAnswer(quiz, choice));
}

function playWhole(quiz, isCorrect) {
  let current = quiz;
  for (let index = 0; current.status === "active"; index++) {
    current = answer(current, isCorrect(index));
  }
  return current;
}

test("a quiz has the requested number of different questions", () => {
  for (const count of [1, 10, 20]) {
    const quiz = createQuiz(bank, count);
    assert.equal(quiz.questions.length, count);
    assert.equal(new Set(quiz.questions.map((question) => question.id)).size, count, "no repeats");
    assert.equal(quiz.status, "active");
  }
});

test("asking for more questions than exist uses each question once", () => {
  const quiz = createQuiz(bank, 50);
  assert.equal(quiz.questions.length, 21);
  assert.equal(new Set(quiz.questions.map((question) => question.cardId)).size, 21);
});

test("an empty bank gives no quiz to answer", () => {
  const quiz = createQuiz([], 10);
  assert.equal(quiz.questions.length, 0);
  assert.equal(quiz.status, "complete");
  assert.equal(getCurrentQuestion(quiz), null);
});

test("question order is random between quizzes", () => {
  const orders = new Set();
  for (let i = 0; i < 20; i++) {
    orders.add(createQuiz(bank, 5).questions.map((question) => question.id).join());
  }
  assert.ok(orders.size > 15);
});

test("the correct answer appears in every position", () => {
  const positions = [0, 0, 0, 0];
  for (let i = 0; i < 50; i++) {
    for (const question of createQuiz(bank, 21).questions) {
      positions[question.correctIndex]++;
    }
  }
  // 1050 questions: each position should get roughly a quarter.
  assert.ok(positions.every((count) => count > 200), positions.join());
});

test("each quiz question has four options, with the answer at correctIndex", () => {
  for (const question of createQuiz(bank, 21).questions) {
    const original = bank.find((item) => item.id === question.id);
    assert.equal(question.options.length, 4);
    assert.equal(question.options[question.correctIndex], original.correctAnswer);
    assert.deepEqual([...question.options].sort(), [original.correctAnswer, ...original.distractors].sort());
  }
});

test("a correct answer and an incorrect answer are recorded and counted", () => {
  let quiz = createQuiz(bank, 3);
  const first = getCurrentQuestion(quiz);
  quiz = submitAnswer(quiz, first.correctIndex);
  assert.deepEqual(getCurrentAnswer(quiz), {
    questionId: first.id,
    cardId: first.cardId,
    selectedIndex: first.correctIndex,
    correctIndex: first.correctIndex,
    selectedAnswer: first.options[first.correctIndex],
    correctAnswer: first.options[first.correctIndex],
    isCorrect: true,
  });
  quiz = goToNextQuestion(quiz);
  const second = getCurrentQuestion(quiz);
  const wrong = (second.correctIndex + 1) % 4;
  quiz = submitAnswer(quiz, wrong);
  assert.equal(getCurrentAnswer(quiz).isCorrect, false);
  assert.equal(getCurrentAnswer(quiz).selectedAnswer, second.options[wrong]);
  assert.deepEqual(getScore(quiz), { total: 3, answered: 2, correct: 1, incorrect: 1, percentage: 100 / 3 });
});

test("a question cannot be answered twice", () => {
  const quiz = createQuiz(bank, 2);
  const once = submitAnswer(quiz, 0);
  assert.equal(submitAnswer(once, 1), once);
  assert.equal(submitAnswer(once, 0), once);
  assert.equal(once.answers.length, 1);
});

test("invalid answers are ignored", () => {
  const quiz = createQuiz(bank, 2);
  for (const choice of [-1, 4, 1.5, "1", null, undefined]) {
    assert.equal(submitAnswer(quiz, choice), quiz);
  }
});

test("you cannot move on without answering", () => {
  const quiz = createQuiz(bank, 2);
  assert.equal(goToNextQuestion(quiz), quiz);
});

test("functions never change the quiz they are given", () => {
  const quiz = createQuiz(bank, 3);
  const copy = structuredClone(quiz);
  goToNextQuestion(submitAnswer(quiz, 0));
  restartQuiz(quiz);
  abandonQuiz(quiz);
  assert.deepEqual(quiz, copy);
});

test("perfect score, zero score and completion", () => {
  const perfect = playWhole(createQuiz(bank, 10), () => true);
  assert.equal(perfect.status, "complete");
  assert.deepEqual(getScore(perfect), { total: 10, answered: 10, correct: 10, incorrect: 0, percentage: 100 });
  assert.ok(Number.isFinite(perfect.finishedAt));

  const zero = playWhole(createQuiz(bank, 10), () => false);
  assert.deepEqual(getScore(zero), { total: 10, answered: 10, correct: 0, incorrect: 10, percentage: 0 });

  const mixed = playWhole(createQuiz(bank, 7), (index) => index % 2 === 0);
  assert.equal(getScore(mixed).correct, 4);
  assert.equal(formatPercentage(getScore(mixed).percentage), "57.14%");
});

test("a finished quiz accepts no more answers", () => {
  const done = playWhole(createQuiz(bank, 2), () => true);
  assert.equal(submitAnswer(done, 0), done);
  assert.equal(goToNextQuestion(done), done);
});

test("the complete answer history is kept in order", () => {
  const done = playWhole(createQuiz(bank, 5), (index) => index !== 2);
  assert.equal(done.answers.length, 5);
  assert.deepEqual(done.answers.map((item) => item.questionId), done.questions.map((question) => question.id));
  assert.deepEqual(done.answers.map((item) => item.isCorrect), [true, true, false, true, true]);
});

test("percentages", () => {
  assert.equal(formatPercentage(100), "100%");
  assert.equal(formatPercentage(0), "0%");
  assert.equal(formatPercentage(200 / 3), "66.66%");
  assert.equal(formatPercentage(85), "85%");
  assert.equal(formatPercentage(57.5), "57.5%");
  // Never rounded up across a grade boundary:
  assert.equal(formatPercentage(79.99), "79.99%");
  assert.equal(formatPercentage(69.99), "69.99%");
  assert.equal(formatPercentage(59.99), "59.99%");
  assert.equal(formatPercentage(49.99), "49.99%");
  assert.equal(formatPercentage(79.996), "79.99%");
  assert.equal(formatPercentage(79.9999), "79.99%");
  // Whole numbers stay whole, and exact boundaries are shown exactly.
  assert.equal(formatPercentage(80), "80%");
  assert.equal(formatPercentage(70), "70%");
  assert.equal(formatPercentage(50), "50%");
});

test("retrying uses the same questions, newly shuffled, with a fresh score", () => {
  const done = playWhole(createQuiz(bank, 10), () => false);
  const retry = restartQuiz(done);
  assert.equal(retry.status, "active");
  assert.equal(retry.attempt, 2);
  assert.deepEqual(retry.answers, []);
  assert.deepEqual(retry.questions.map((question) => question.id).sort(), done.questions.map((question) => question.id).sort());
  for (const question of retry.questions) {
    const before = done.questions.find((item) => item.id === question.id);
    assert.equal(question.options[question.correctIndex], before.options[before.correctIndex]);
  }
});

test("abandoning ends an active quiz", () => {
  const quiz = submitAnswer(createQuiz(bank, 5), 0);
  const abandoned = abandonQuiz(quiz);
  assert.equal(abandoned.status, "abandoned");
  assert.equal(abandoned.answers.length, 1, "the history so far is kept in the object");
  assert.equal(submitAnswer(goToNextQuestion(abandoned), 0), goToNextQuestion(abandoned));
});

test("valid quizzes pass the restore check at every stage", () => {
  let quiz = createQuiz(bank, 3);
  assert.ok(isValidQuiz(quiz, cards));
  quiz = submitAnswer(quiz, 1);
  assert.ok(isValidQuiz(quiz, cards), "answered, waiting for Next");
  quiz = goToNextQuestion(quiz);
  assert.ok(isValidQuiz(quiz, cards));
  quiz = playWhole(quiz, () => true);
  assert.ok(isValidQuiz(quiz, cards), "complete");
});

test("damaged quizzes fail the restore check", () => {
  const quiz = goToNextQuestion(submitAnswer(createQuiz(bank, 3), 0));
  const damaged = [
    null,
    { ...quiz, mode: "unlimited" },
    { ...quiz, status: "paused" },
    { ...quiz, questions: [] },
    { ...quiz, position: 2 }, // skipped a question
    { ...quiz, position: -1 },
    { ...quiz, answers: [] }, // position 1 without an answer to question 1
    { ...quiz, answers: [...quiz.answers, quiz.answers[0]] }, // the same answer twice
    { ...quiz, answers: [{ ...quiz.answers[0], isCorrect: !quiz.answers[0].isCorrect }] }, // score changed
    { ...quiz, answers: [{ ...quiz.answers[0], selectedIndex: 7 }] },
    { ...quiz, questions: quiz.questions.map((question, index) => (index === 0 ? { ...question, correctIndex: 9 } : question)) },
    { ...quiz, questions: quiz.questions.map((question, index) => (index === 1 ? { ...question, options: ["a", "a", "b", "c"] } : question)) },
    { ...quiz, questions: quiz.questions.map((question, index) => (index === 2 ? { ...question, cardId: "card-from-another-deck" } : question)) },
    { ...quiz, status: "complete" }, // complete with unanswered questions
    { ...quiz, attempt: 0 },
  ];
  for (const item of damaged) {
    assert.equal(isValidQuiz(item, cards), false, JSON.stringify(item)?.slice(0, 120));
  }
});

// ---------- Quiz length ----------

test("custom lengths: whole numbers from 1 upwards are accepted", () => {
  assert.deepEqual(parseQuestionCount("1"), { count: 1 });
  assert.deepEqual(parseQuestionCount(" 15 "), { count: 15 });
  assert.deepEqual(parseQuestionCount("007"), { count: 7 });
  assert.deepEqual(parseQuestionCount("500"), { count: 500 });
});

test("custom lengths: negative, zero, decimal, empty and non-numerical values are rejected", () => {
  const cases = {
    "": "Enter the number of questions you want.",
    "   ": "Enter the number of questions you want.",
    "-5": "The number of questions cannot be negative.",
    "- 3": "The number of questions cannot be negative.",
    0: "Choose at least 1 question.",
    "000": "Choose at least 1 question.",
    "2.5": "Enter a whole number, without decimals.",
    "10.0": "Enter a whole number, without decimals.",
    ".5": "Enter a whole number, without decimals.",
    ten: "Enter the number using digits only, for example 15.",
    "1e3": "Enter the number using digits only, for example 15.",
    "+5": "Enter the number using digits only, for example 15.",
    "5 questions": "Enter the number using digits only, for example 15.",
    "<b>5</b>": "Enter the number using digits only, for example 15.",
  };
  for (const [text, message] of Object.entries(cases)) {
    assert.deepEqual(parseQuestionCount(text), { error: message }, JSON.stringify(text));
  }
});

test("requests larger than the bank are limited to the maximum available", () => {
  assert.deepEqual(fitQuestionCount(10, 21), { count: 10, isLimited: false });
  assert.deepEqual(fitQuestionCount(21, 21), { count: 21, isLimited: false });
  assert.deepEqual(fitQuestionCount(30, 21), { count: 21, isLimited: true });
  assert.deepEqual(fitQuestionCount(50, 0), { count: 0, isLimited: true });
});
