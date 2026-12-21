// Tests for js/unlimitedMode.js, and Unlimited Mode in js/quizEngine.js. Run with "npm test".

import assert from "node:assert/strict";
import { test } from "node:test";
import { getIncorrectCardIds, gradeQuiz } from "../js/grading.js";
import { createQuestionBank } from "../js/questionBank.js";
import { abandonQuiz, createQuiz, getCurrentQuestion, goToNextQuestion, isValidQuiz, submitAnswer } from "../js/quizEngine.js";
import { createSampleFlashcards } from "../js/sampleDeck.js";
import {
  createUnlimitedQuiz,
  getRemainingCount,
  getStreak,
  getUnlimitedResult,
  hasBeatenHighScore,
  masteryMessage,
  restartUnlimitedQuiz,
} from "../js/unlimitedMode.js";

const cards = createSampleFlashcards();
const bank = createQuestionBank(cards).questions; // 21 questions

function submit(quiz, correctly) {
  const { correctIndex } = getCurrentQuestion(quiz);
  return submitAnswer(quiz, correctly ? correctIndex : (correctIndex + 1) % 4);
}

// Answers "count" questions correctly, moving on after each.
function answerCorrectly(quiz, count) {
  let current = quiz;
  for (let index = 0; index < count; index++) {
    current = goToNextQuestion(submit(current, true));
  }
  return current;
}

test("an attempt contains every available question once, in a random order", () => {
  const quiz = createUnlimitedQuiz(bank, 0);
  assert.equal(quiz.mode, "unlimited");
  assert.equal(quiz.status, "active");
  assert.equal(quiz.questions.length, bank.length);
  assert.equal(new Set(quiz.questions.map((question) => question.id)).size, bank.length);
  const orders = new Set(Array.from({ length: 10 }, () => createUnlimitedQuiz(bank, 0).questions.map((question) => question.id).join()));
  assert.ok(orders.size > 1);
});

test("the correct answer appears in every position", () => {
  const positions = new Set(Array.from({ length: 10 }, () => createUnlimitedQuiz(bank, 0).questions.map((question) => question.correctIndex)).flat());
  assert.deepEqual([...positions].sort(), [0, 1, 2, 3]);
});

test("an incorrect first answer ends the quiz with a streak of zero", () => {
  const quiz = submit(createUnlimitedQuiz(bank, 0), false);
  assert.equal(quiz.status, "complete");
  assert.ok(Number.isFinite(quiz.finishedAt));
  const result = getUnlimitedResult(quiz);
  assert.equal(result.streak, 0);
  assert.equal(result.isMastered, false);
  assert.equal(result.isNewHighScore, false);
  assert.equal(result.missed.questionId, quiz.questions[0].id);
});

test("five correct answers, then an incorrect one: a streak of five", () => {
  let quiz = createUnlimitedQuiz(bank, 3);
  for (let streak = 1; streak <= 5; streak++) {
    quiz = submit(quiz, true);
    assert.equal(getStreak(quiz), streak, "each correct answer adds one");
    assert.equal(getRemainingCount(quiz), bank.length - streak);
    assert.equal(quiz.status, "active");
    assert.equal(hasBeatenHighScore(quiz), streak > 3);
    quiz = goToNextQuestion(quiz);
  }
  quiz = submit(quiz, false);
  const result = getUnlimitedResult(quiz);
  assert.equal(result.streak, 5);
  assert.equal(result.remaining, bank.length - 6);
  assert.equal(result.isNewHighScore, true);

  const question = quiz.questions[5];
  assert.equal(result.missed.question, question.question);
  assert.equal(result.missed.correctAnswer, question.options[question.correctIndex]);
  assert.equal(result.missed.selectedAnswer, question.options[(question.correctIndex + 1) % 4]);
  assert.equal(result.missed.sourceText, question.sourceText);
  assert.equal(result.missed.startPage, question.startPage);
  assert.deepEqual(getIncorrectCardIds(quiz), [question.cardId]);
});

test("a streak that only equals the high score is not a new one", () => {
  const quiz = submit(answerCorrectly(createUnlimitedQuiz(bank, 5), 5), false);
  assert.equal(getUnlimitedResult(quiz).isNewHighScore, false);
});

test("nothing can be answered after the quiz ends, and a question cannot be answered twice", () => {
  const ended = submit(createUnlimitedQuiz(bank, 0), false);
  assert.equal(submitAnswer(ended, 0), ended);
  assert.equal(goToNextQuestion(ended), ended);
  const answered = submit(createUnlimitedQuiz(bank, 0), true);
  assert.equal(submitAnswer(answered, 0), answered);
});

test("answering every question correctly masters the topic, with no repeats", () => {
  let quiz = createUnlimitedQuiz(bank, 0);
  const asked = [];
  while (quiz.status === "active") {
    asked.push(getCurrentQuestion(quiz).id);
    quiz = goToNextQuestion(submit(quiz, true));
  }
  assert.equal(asked.length, bank.length);
  assert.equal(new Set(asked).size, bank.length);
  const result = getUnlimitedResult(quiz);
  assert.equal(result.isMastered, true);
  assert.equal(result.streak, bank.length);
  assert.equal(result.missed, null);
  assert.equal(masteryMessage, "Congratulations! You have mastered this topic");
});

test("a mistake on the very last question is not mastery", () => {
  const quiz = submit(answerCorrectly(createUnlimitedQuiz(bank, 0), bank.length - 1), false);
  const result = getUnlimitedResult(quiz);
  assert.equal(result.streak, bank.length - 1);
  assert.equal(result.isMastered, false);
  assert.equal(result.remaining, 0);
});

test("an empty bank gives no result and no mastery", () => {
  const quiz = createUnlimitedQuiz([], 0);
  assert.notEqual(quiz.status, "active");
  assert.equal(getUnlimitedResult(quiz), null);
});

test("a single-question bank: mastery with one correct answer, zero with a wrong one", () => {
  const one = bank.slice(0, 1);
  const mastered = getUnlimitedResult(submit(createUnlimitedQuiz(one, 0), true));
  assert.equal(mastered.isMastered, true);
  assert.equal(mastered.streak, 1);
  const failed = getUnlimitedResult(submit(createUnlimitedQuiz(one, 0), false));
  assert.equal(failed.isMastered, false);
  assert.equal(failed.streak, 0);
});

test("unlimited quizzes never get a grade, and standard ones never get a streak result", () => {
  const mastered = answerCorrectly(createUnlimitedQuiz(bank, 0), bank.length);
  assert.equal(mastered.status, "complete");
  assert.equal(gradeQuiz(mastered), null);
  assert.equal(gradeQuiz(submit(createUnlimitedQuiz(bank, 0), false)), null);
  const standard = answerCorrectly(createQuiz(bank, 3), 3);
  assert.equal(getUnlimitedResult(standard), null);
  assert.equal(gradeQuiz(standard).grade.code, "HD");
});

test("a standard quiz still continues after a wrong answer", () => {
  const quiz = submit(createQuiz(bank, 3), false);
  assert.equal(quiz.status, "active");
  assert.equal(goToNextQuestion(quiz).position, 1);
});

test("a retry starts again from zero with every question and the current high score", () => {
  const ended = submit(answerCorrectly(createUnlimitedQuiz(bank, 0), 4), false);
  const retry = restartUnlimitedQuiz(ended, 4);
  assert.equal(getStreak(retry), 0);
  assert.equal(retry.mode, "unlimited");
  assert.equal(retry.status, "active");
  assert.equal(retry.attempt, 2);
  assert.equal(retry.highScoreAtStart, 4);
  assert.deepEqual(retry.questions.map((q) => q.id).sort(), ended.questions.map((q) => q.id).sort());
});

test("an unfinished or abandoned attempt has no result", () => {
  const active = submit(createUnlimitedQuiz(bank, 0), true);
  assert.equal(getUnlimitedResult(active), null);
  assert.equal(getUnlimitedResult(abandonQuiz(active)), null);
  assert.equal(getUnlimitedResult(null), null);
});

test("valid attempts pass the restore check at every stage", () => {
  let quiz = createUnlimitedQuiz(bank, 2);
  while (quiz.status === "active") {
    assert.ok(isValidQuiz(quiz, cards));
    quiz = submit(quiz, true);
    assert.ok(isValidQuiz(quiz, cards));
    quiz = goToNextQuestion(quiz);
  }
  assert.ok(isValidQuiz(quiz, cards), "mastered");
  assert.ok(isValidQuiz(submit(createUnlimitedQuiz(bank, 0), false), cards), "wrong first answer");
  assert.ok(isValidQuiz(submit(answerCorrectly(createUnlimitedQuiz(bank, 0), 5), false), cards), "ended at five");
});

test("damaged attempts fail the restore check", () => {
  const ended = submit(answerCorrectly(createUnlimitedQuiz(bank, 0), 2), false);
  const halfway = answerCorrectly(createUnlimitedQuiz(bank, 0), 2);
  const damaged = {
    "a wrong answer in a quiz still going": { ...ended, status: "active", finishedAt: null },
    "moved on after a wrong answer": { ...ended, status: "active", finishedAt: null, position: 3 },
    "finished without a mistake or every question": { ...halfway, status: "complete", finishedAt: 1 },
    "a wrong answer in the middle": { ...ended, answers: [ended.answers[0], ended.answers[2], ended.answers[1]] },
    "a missing high score": { ...halfway, highScoreAtStart: undefined },
    "a negative high score": { ...halfway, highScoreAtStart: -1 },
    "an unknown mode": { ...halfway, mode: "endless" },
    "the wrong position": { ...ended, position: 0 },
  };
  for (const [name, quiz] of Object.entries(damaged)) {
    assert.equal(isValidQuiz(quiz, cards), false, name);
  }
});
