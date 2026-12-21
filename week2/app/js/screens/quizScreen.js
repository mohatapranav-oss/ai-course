// quizScreen.js: one question at a time, answer feedback, and moving on.
//
// As on the study screen, every action takes the quiz from the session, passes it
// to a quizEngine.js function, stores the result with updateQuiz() (which saves it
// at once), then redraws the screen from the session.

import { askToConfirm } from "../confirmDialog.js";
import { getTopicFingerprint } from "../deckQuestions.js";
import { canSaveHighScores, getHighScore, recordStreak } from "../highScores.js";
import { abandonQuiz, getCurrentAnswer, getCurrentQuestion, getScore, goToNextQuestion, isLastQuestion, submitAnswer } from "../quizEngine.js";
import { getSession, isSessionSaved, updateQuiz } from "../studySession.js";
import { getRemainingCount, getStreak, hasBeatenHighScore, isUnlimited } from "../unlimitedMode.js";
import { describePages } from "./flashcardPreview.js";

const $ = (selector) => document.querySelector(selector);

const quizSection = $('[data-screen="quiz"]');
const heading = $("#quiz-heading");
const quitButton = $("#quit-quiz-button");
const quizEmpty = $("#quiz-empty");
const emptyTitle = $("#quiz-empty-title");
const emptyMessage = $("#quiz-empty-message");
const emptyLink = $("#quiz-empty-link");
const quizArea = $("#quiz-area");
const storageNote = $("#quiz-storage-note");
const unlimitedStatus = $("#unlimited-status");
const streakText = $("#unlimited-streak");
const highScoreText = $("#unlimited-high-score");
const remainingText = $("#unlimited-remaining");
const scoreNote = $("#quiz-score-note");
const standardStatus = $("#standard-status");
const positionText = $("#quiz-position");
const correctCount = $("#quiz-correct-count");
const incorrectCount = $("#quiz-incorrect-count");
const progressBar = $("#quiz-progress");
const questionText = $("#quiz-question");
const optionList = $("#quiz-options");
const submitButton = $("#submit-answer-button");
const hint = $("#quiz-hint");
const feedback = $("#quiz-feedback");
const feedbackTitle = $("#quiz-feedback-title");
const feedbackAnswer = $("#quiz-feedback-answer");
const highScoreMessage = $("#quiz-high-score-message");
const sourceDrawer = $("#quiz-source");
const sourceSummary = $("#quiz-source-summary");
const sourceText = $("#quiz-source-text");
const nextButton = $("#next-question-button");

const letters = ["A", "B", "C", "D"];

// The option chosen but not yet submitted. It is only about the display, so it is
// not saved: after a refresh the user chooses again, which is harmless because
// nothing has been submitted.
let selectedIndex = null;
// Identifies the question drawn last time, to notice when a new one appears. It
// includes the quiz's start time, because a retried quiz can begin with the same
// question as before, but with its options in a different order.
let drawnQuestionKey = null;

export function initialiseQuizScreen() {
  submitButton.addEventListener("click", submit);
  nextButton.addEventListener("click", goToNext);
  quitButton.addEventListener("click", confirmQuit);
  document.addEventListener("keydown", handleShortcut);
  document.addEventListener("flashcardschanged", () => {
    if (!quizSection.hidden) {
      render();
    }
  });
}

// Called by main.js each time the screen is opened.
export function showQuizScreen() {
  render();
}

// ---------- Actions ----------

function selectOption(index) {
  const { quiz } = getSession();
  if (!quiz || quiz.status !== "active" || getCurrentAnswer(quiz)) {
    return; // Options are locked once an answer has been submitted.
  }
  selectedIndex = index;
  render();
}

function submit() {
  const { quiz, flashcards } = getSession();
  if (!quiz || selectedIndex === null) {
    return;
  }
  // submitAnswer() ignores a second answer to the same question, so a double
  // click cannot record two answers.
  const answered = submitAnswer(quiz, selectedIndex);
  updateQuiz(answered);
  if (isUnlimited(answered)) {
    // Saved straight away, not at the end, so closing the page cannot lose it.
    recordStreak(getTopicFingerprint(flashcards), getStreak(answered), answered.questions.length);
  }
  render();
  // Move keyboard focus to the next step; the feedback is read out by screen readers.
  nextButton.focus();
}

function goToNext() {
  const { quiz } = getSession();
  if (!quiz) {
    return;
  }
  const next = goToNextQuestion(quiz);
  updateQuiz(next);
  if (next.status === "complete") {
    window.location.hash = "#results";
    return;
  }
  render();
  questionText.focus();
}

async function confirmQuit() {
  const { quiz } = getSession();
  if (!quiz || quiz.status !== "active") {
    return;
  }
  const confirmed = await askToConfirm({
    title: "Quit this quiz?",
    message: isUnlimited(quiz)
      ? `Your current streak of ${getStreak(quiz)} will end, and this quiz will not appear in your results. Your personal high score is kept.`
      : "Your answers so far will not be kept, and this quiz will not appear in your results.",
    acceptLabel: "Quit quiz",
    cancelLabel: "Keep going",
  });
  // Only quit the same quiz that was showing when the question was asked.
  if (confirmed && getSession().quiz === quiz) {
    updateQuiz(abandonQuiz(quiz));
    window.location.hash = "#setup";
  }
}

// Keys 1 to 4 choose an option. They only work on the quiz screen, before the
// answer is submitted, with no dialogue open, no Ctrl, Alt or Command key held,
// and not while typing in a text box.
function handleShortcut(event) {
  if (quizSection.hidden || quizArea.hidden || event.defaultPrevented || event.repeat) {
    return;
  }
  if (event.ctrlKey || event.altKey || event.metaKey || document.querySelector("dialog[open]")) {
    return;
  }
  const target = event.target instanceof Element ? event.target : document.body;
  if (target.closest("input, textarea, select, [contenteditable]")) {
    return;
  }
  const index = ["1", "2", "3", "4"].indexOf(event.key);
  const question = getCurrentQuestion(getSession().quiz);
  if (index >= 0 && question && index < question.options.length && !getCurrentAnswer(getSession().quiz)) {
    event.preventDefault();
    selectOption(index);
    optionList.querySelectorAll("button")[index].focus();
  }
}

// ---------- Drawing the screen ----------
// Questions and answers come from a PDF, so they are only ever set with textContent.

function render() {
  const { flashcards, quiz } = getSession();

  if (!quiz) {
    showEmpty(
      "No quiz in progress",
      flashcards.length > 0
        ? "Choose how many questions you want, then start a quiz."
        : "Upload a PDF and generate flashcards, or try the sample deck. Then set up a quiz.",
      flashcards.length > 0 ? { href: "#setup", text: "Set up a quiz" } : { href: "#home", text: "Back to home" }
    );
    return;
  }
  // An unlimited quiz is complete as soon as its last answer is submitted. That
  // question stays on the screen, locked, so its feedback can be read.
  if (quiz.status === "complete" && !isUnlimited(quiz)) {
    showEmpty("Quiz finished", "You have answered every question in this quiz.", { href: "#results", text: "See your results" });
    return;
  }

  quizEmpty.hidden = true;
  quizArea.hidden = false;
  quitButton.hidden = quiz.status !== "active";
  storageNote.hidden = isSessionSaved();

  const question = getCurrentQuestion(quiz);
  const answer = getCurrentAnswer(quiz);
  const score = getScore(quiz);

  const questionKey = `${quiz.startedAt} ${quiz.attempt} ${question.id} ${question.options.join("|")}`;
  if (drawnQuestionKey !== questionKey) {
    drawnQuestionKey = questionKey;
    selectedIndex = null;
    buildOptions(question);
    sourceDrawer.open = false;
  }

  renderUnlimitedStatus(quiz, flashcards);
  positionText.textContent = `Question ${quiz.position + 1} of ${score.total}`;
  progressBar.max = score.total;
  progressBar.value = score.answered;
  correctCount.textContent = score.correct;
  incorrectCount.textContent = score.incorrect;
  questionText.textContent = question.question;

  const buttons = optionList.querySelectorAll("button");
  buttons.forEach((button, index) => {
    const status = button.querySelector(".option-status");
    const isCorrect = index === question.correctIndex;
    const isChosen = answer ? index === answer.selectedIndex : index === selectedIndex;
    // Once answered, every option is locked (disabled) and the result is shown with
    // words and symbols as well as colour.
    button.disabled = Boolean(answer);
    button.setAttribute("aria-pressed", String(isChosen));
    button.classList.toggle("is-selected", isChosen && !answer);
    button.classList.toggle("is-correct", Boolean(answer) && isCorrect);
    button.classList.toggle("is-incorrect", Boolean(answer) && isChosen && !isCorrect);
    status.textContent = !answer ? "" : isCorrect ? (isChosen ? "✓ Your answer: correct" : "✓ Correct answer") : isChosen ? "✗ Your answer" : "";
  });

  submitButton.hidden = Boolean(answer);
  submitButton.disabled = selectedIndex === null;
  hint.hidden = Boolean(answer);

  feedback.hidden = !answer;
  sourceDrawer.hidden = !answer;
  nextButton.hidden = !answer;
  if (answer) {
    feedback.classList.toggle("is-correct", answer.isCorrect);
    feedback.classList.toggle("is-incorrect", !answer.isCorrect);
    feedbackTitle.textContent = answer.isCorrect ? "✓ Correct. Well done!" : "✗ Incorrect";
    feedbackAnswer.textContent = answer.isCorrect
      ? "You chose the right answer."
      : `The correct answer is: ${answer.correctAnswer}`;
    sourceSummary.textContent = `Source text (${describePages(question)})`;
    sourceText.textContent = question.sourceText;
    nextButton.textContent = isLastQuestion(quiz) || quiz.status === "complete" ? "See results" : "Next question";
    renderHighScoreMessage(quiz, answer);
  }

  // A button that has just become disabled loses keyboard focus; keep it on the screen.
  if (document.activeElement?.disabled) {
    nextButton.focus();
  }
}

// The heading and the streak, high score and questions left.
function renderUnlimitedStatus(quiz, flashcards) {
  const unlimited = isUnlimited(quiz);
  heading.textContent = unlimited ? "Unlimited Mode" : "Quiz";
  unlimitedStatus.hidden = !unlimited;
  standardStatus.hidden = unlimited;
  scoreNote.hidden = !unlimited || canSaveHighScores();
  if (unlimited) {
    streakText.textContent = getStreak(quiz);
    highScoreText.textContent = getHighScore(getTopicFingerprint(flashcards));
    remainingText.textContent = getRemainingCount(quiz);
  }
}

// Shown after each correct answer that takes the streak past the old high score.
function renderHighScoreMessage(quiz, answer) {
  const isNewHighScore = isUnlimited(quiz) && answer.isCorrect && hasBeatenHighScore(quiz);
  highScoreMessage.hidden = !isNewHighScore;
  highScoreMessage.textContent = isNewHighScore ? `★ New personal high score: ${getStreak(quiz)}` : "";
}

function buildOptions(question) {
  const items = question.options.map((option, index) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "quiz-option";
    const letter = document.createElement("span");
    letter.className = "option-letter";
    letter.setAttribute("aria-hidden", "true");
    letter.textContent = letters[index];
    const text = document.createElement("span");
    text.className = "option-text";
    text.textContent = option;
    const status = document.createElement("span");
    status.className = "option-status";
    button.append(letter, text, status);
    button.addEventListener("click", () => selectOption(index));
    item.append(button);
    return item;
  });
  optionList.replaceChildren(...items);
}

function showEmpty(title, message, link) {
  drawnQuestionKey = null;
  selectedIndex = null;
  heading.textContent = "Quiz";
  // Remove the previous quiz's text, even though it is hidden.
  optionList.replaceChildren();
  for (const element of [questionText, feedbackTitle, feedbackAnswer, highScoreMessage, sourceText]) {
    element.textContent = "";
  }
  quizArea.hidden = true;
  quitButton.hidden = true;
  quizEmpty.hidden = false;
  emptyTitle.textContent = title;
  emptyMessage.textContent = message;
  emptyLink.href = link.href;
  emptyLink.textContent = link.text;
}
