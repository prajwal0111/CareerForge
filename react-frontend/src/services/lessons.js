// Ordered by prerequisites within each career track.
export const lessons = {
  git: [
    "A commit records the staged snapshot. A branch names a line of work.",
    "Create a practice repository with a README. Make two commits on a feature branch and merge them into the main branch.",
    "Use the commit history to identify when each change appeared. Can you explain what was staged?"
  ],
  python: [
    "Use a dictionary to count repeated values. Read a missing count with counts.get(key, 0) before adding one.",
    "Write a function that groups synthetic job postings by required skill and returns the three most common skills.",
    "Check an empty list, a tie and repeated skills in a single posting. Decide how duplicates should count."
  ],
  html: [
    "Landmarks such as main and nav describe page structure. A label tied to an input ID gives the field an accessible name.",
    "Build a job search form with a role field, a location filter and a submit button.",
    "Can you reach every field by keyboard and focus it by clicking its label?"
  ],
  css: [
    "A grid with repeat(auto-fit, minmax(min(100%, 15rem), 1fr)) fits as many flexible columns as the container allows.",
    "Style a list of job cards using a grid. Include a very long title and a visible focus outline.",
    "Compare 320 and 1024 pixel layouts. Look for horizontal scrolling and clipped text."
  ],
  javascript: [
    "filter selects matching entries and map transforms each entry. Both return a new array.",
    "Filter a synthetic job list by role and sort the matches by deadline. Show a message when no matches remain.",
    "Try mixed case, empty input and an expired posting. Check that the original list is unchanged."
  ],
  react: [
    "Keep the search term in state and derive matching items during rendering. Give each list item a stable key.",
    "Turn the search form into a component and add a saved-jobs toggle for each card.",
    "Save a job, filter it out and clear the filter. Does the correct card remain saved?"
  ],
  sql: [
    "A LEFT JOIN retains rows without matches. COUNT(child.id) skips null IDs while COUNT(*) counts every joined row.",
    "Design students and applications tables. Write a query listing each student and the number of applications.",
    "Use two students with zero and three applications. Confirm both appear with the expected counts."
  ],
  statistics: [
    "The median splits ordered observations in half. Extreme values can shift the mean much more than the median.",
    "Compare mean and median preparation times for 2, 3, 3, 4 and 18 hours. Explain which better represents a typical week.",
    "The mean is 6 and the median is 3. Remove 18 and explain how each statistic changes."
  ],
  pandas: [
    "Use isna to find missing values and groupby to aggregate by category. A missing score and a zero score mean different things.",
    "Create a small application tracker with role, interview score and status. Summarize mean scores and missing counts per role.",
    "Manually check a group containing zero, ten and one missing score. Its observed mean should be five."
  ],
  ml: [
    "Split examples into training and evaluation sets before learning preprocessing rules. Compare the model with a simple baseline.",
    "Design a classifier for synthetic job titles. Outline a majority-class baseline and a keyword model on the same held-out examples.",
    "Build a confusion matrix. Which category has the most missed examples? Check for duplicate titles across splits."
  ],
  "deep learning": [
    "A dense layer learns weights and biases. Nonlinear activations let stacked layers capture relationships a linear model cannot.",
    "Sketch a network with 4 inputs, 3 hidden units and 1 output. Label the activation and count the trainable parameters.",
    "Including biases gives 4 × 3 + 3 + 3 × 1 + 1 = 19. Explain what a rising validation loss might indicate."
  ],
  fastapi: [
    "A request model describes accepted input. FastAPI validates it before calling the route handler.",
    "Design a local skill-matching endpoint with a required role and a list of skills. Write an example request and response.",
    "Specify expected responses for a valid list, a missing role and a malformed list. Which errors require business rules?"
  ]
};
