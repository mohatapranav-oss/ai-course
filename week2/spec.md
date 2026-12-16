# FlashQuiz - Web Application Development

## Role and context

Act as an experienced full-stack web developer, UI/UX designer and programming mentor.

I am a first-year engineering student at Monash University completing an eight-week practical AI course. This is my first web application built using Claude Code. I have experience with Python, MATLAB, basic programming concepts and Git, but limited experience with web development.

I want to understand the implementation rather than simply receive a functioning application.

## Project overview

**Application name:** FlashQuiz

**Tagline:** Learn. Recall. Master.

**Purpose:** Develop an interactive educational web application that allows students to upload PDF study materials, generate flashcards and test their understanding through interactive quizzes.

**Target audience:** University and high school students who want to revise lecture notes, textbooks and other educational materials.

## Feature 1: PDF upload and flashcard generation

- Allow users to upload a PDF from their computer.
- Provide a drag-and-drop upload area and a conventional file selection button.
- Extract readable text from the uploaded PDF.
- Identify important concepts, definitions, facts and relationships within the document.
- Generate relevant question-and-answer flashcards based on the extracted content.
- Ensure that generated answers are supported by the original document.
- Avoid duplicate, ambiguous or meaningless flashcards.
- Display the total number of successfully generated flashcards.
- Display appropriate loading indicators and error messages.
- Allow users to upload a different PDF and start a new study session.
- Do not fabricate information that is not supported by the uploaded material.

Explain the limitations of generating flashcards without an AI API. Do not pretend that rule-based extraction provides the same quality as an AI model.

## Feature 2: Flashcard study mode

Create an interactive flashcard interface with the following functionality:

- Display one flashcard at a time.
- Show the question on the front and the answer on the reverse.
- Allow users to click or tap the card to reveal the answer.
- Include smooth card-flipping animations.
- Provide Previous and Next navigation buttons.
- Display the current flashcard number and total number of flashcards.
- Include a progress bar.
- Allow users to shuffle the flashcards.
- Allow users to mark flashcards as either understood or needing further revision.
- Provide an option to begin the quiz at any time.

## Feature 3: Standard quiz mode

After studying the flashcards, allow users to test their knowledge through an interactive quiz.

Ask the user how many questions they would like to answer.

Provide the following options:

- 10 questions
- 20 questions
- 30 questions
- 50 questions
- Custom number of questions
- Unlimited mode

For standard quiz mode:

- Randomise the order of questions.
- Prefer multiple-choice questions with four options, where suitable distractors can be generated reliably.
- Ensure that only one answer is correct for each multiple-choice question.
- Randomise the position of the correct answer.
- Do not repeat questions within the same quiz.
- Display the current question number and total number of questions.
- Display a quiz progress bar.
- Provide immediate feedback after an answer is submitted.
- Highlight the correct answer when the user answers incorrectly.
- Keep track of correct and incorrect answers.
- Prevent users from submitting multiple answers to the same question.
- Allow users to exit the quiz after displaying a confirmation message.
- If the requested number of questions exceeds the available question bank, inform the user and offer the maximum available number instead.

## Feature 4: Quiz results and grading

At the end of a standard quiz, display:

- Total questions answered.
- Number of correct answers.
- Number of incorrect answers.
- Percentage score.
- Final grade.
- A summary of incorrectly answered questions with their correct answers.
- Options to retry the quiz, revise flashcards or upload a new PDF.

Use the following grading system:

| Percentage | Grade |
|---|---|
| 80% or above | High Distinction |
| 70% to below 80% | Distinction |
| 60% to below 70% | Credit |
| 50% to below 60% | Pass |
| Below 50% | Fail |

Display the following messages depending on the final result:

High Distinction:
"Congratulations! You have passed the quiz with a High Distinction"

Distinction:
"Congratulations! You have passed the quiz with a Distinction"

Credit:
"Congratulations! You have passed the quiz with a Credit"

Pass:
"Congratulations! You have passed the quiz"

Fail:
"You have failed the quiz. Keep practising and try again!"

Evaluate the grade using the unrounded percentage score to avoid incorrect classifications near grade boundaries.

## Feature 5: Unlimited quiz mode

Create a separate unlimited quiz mode that challenges users to answer as many consecutive questions correctly as possible.

Rules:

- Present one randomly selected question at a time.
- Continue presenting questions for as long as the user answers correctly.
- End the session immediately when the user answers incorrectly.
- Increase the current streak by one for every correct answer.
- Display the current streak prominently.
- Display the user's personal high score.
- Automatically update the high score whenever the previous record is exceeded.
- Save the high score using browser localStorage so it persists after closing or refreshing the website.
- Associate topic-specific high scores with the relevant document or question bank.
- Do not repeat questions during the same session.

When the user answers incorrectly, display:

- Final score.
- Personal high score.
- Correct answer to the failed question.
- Whether a new high score was achieved.
- Options to retry or return to flashcard study mode.

If the user correctly answers every available question without making a mistake, end the session successfully and display this exact message:

"Congratulations! You have mastered this topic"

## UI/UX design requirements

Create a modern, visually appealing and professional educational website.

The design should include:

- A clean navigation bar containing the FlashQuiz logo.
- A prominent landing page introducing the application.
- A modern navy, indigo and purple colour palette with white accents.
- Clean and readable typography.
- Rounded cards and buttons.
- Subtle shadows and animations.
- Interactive hover effects.
- Clear visual hierarchy.
- Responsive layouts for desktops, tablets and mobile phones.
- Green feedback for correct answers.
- Red feedback for incorrect answers.
- Accessible colour contrast and keyboard navigation.
- A consistent visual design throughout the application.

Avoid excessive animations, visual clutter and unnecessary design elements.

## Application screens

Organise the application into five logical screens:

1. Home and PDF upload screen.
2. Flashcard study screen.
3. Quiz configuration screen.
4. Active quiz screen.
5. Results and performance screen.

Users should be able to navigate between these screens without unnecessarily reloading the website.

## Technical requirements

- Use HTML5, CSS3 and vanilla JavaScript.
- Use PDF.js or another suitable browser-compatible library for PDF text extraction.
- Ensure the application can be deployed using GitHub Pages.
- Do not require a backend server for the initial version.
- Do not use paid APIs or require API keys in the initial version.
- Do not expose credentials or sensitive information.
- Process uploaded documents locally in the browser wherever possible.
- Use localStorage for persistent high scores and relevant study preferences.
- Use descriptive camelCase variable and function names.
- Avoid unnecessary hardcoding.
- Organise the code into logical, reusable functions.
- Include appropriate error handling and input validation.
- Use comments to explain complex logic.
- Avoid unnecessary libraries and frameworks.
- Make the code understandable to a first-year engineering student.

## Edge cases

Ensure that the application handles:

- Invalid file formats.
- Empty or corrupted PDFs.
- Password-protected PDFs.
- Scanned PDFs containing no extractable text.
- PDFs with insufficient educational content.
- Duplicate questions.
- Invalid custom question counts.
- Requested question counts exceeding the available questions.
- Quiz abandonment.
- Perfect scores.
- A score of zero.
- Exact grading boundary values.
- Exhaustion of all available questions in unlimited mode.
- Browser refreshes and unavailable localStorage.

## Success criteria

The project will be considered successful if:

1. Users can upload supported PDF documents and generate meaningful flashcards.
2. Users can interactively study the generated flashcards.
3. Users can configure and complete quizzes using the specified question counts.
4. Quiz scores and grades are calculated accurately.
5. Unlimited mode continues until the first incorrect answer or until all questions are exhausted.
6. High scores persist between browser sessions.
7. The topic mastery message appears when appropriate.
8. The application works on desktop and mobile browsers.
9. The website can be deployed through GitHub Pages.
10. I can understand and explain the major components of the implementation.

## Development workflow

Do not begin writing code immediately.

First:

1. Inspect my existing repository.
2. Evaluate the feasibility of every requested feature.
3. Explain any technical limitations, particularly PDF-based question generation without an AI API.
4. Propose the application architecture.
5. Propose the directory and file structure.
6. Explain the libraries required and why they are necessary.
7. Divide implementation into small, independently testable milestones.
8. Define acceptance tests for each milestone.
9. Identify the minimum viable product and any optional improvements.
10. Present your complete implementation plan and wait for my approval.

After I approve the plan:

- Implement only one milestone at a time.
- Explain each file you create or modify.
- Explain unfamiliar programming concepts to me.
- Provide instructions for testing each milestone.
- Stop after each milestone so I can inspect and test the application.
- Do not proceed to the next milestone without my approval.
- Do not commit or push changes without my explicit approval.
- Do not modify files outside the application directory unless I explicitly authorise it.

The objective is not merely to build FlashQuiz, but to help me understand how a complete web application is designed, implemented, tested and deployed.