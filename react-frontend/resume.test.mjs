import assert from "node:assert/strict";
import {matchSkills} from "./src/services/resume.js";
const skills = ["python", "git", "ml", "deep learning", "sql"];
assert.deepEqual(matchSkills("Python, PYTHON. Machine-learning and deep\nlearning", skills),
                 ["python", "ml", "deep learning"]);
assert.deepEqual(matchSkills("digital HTML NoSQL", skills), []);
assert.deepEqual(matchSkills("", skills), []);
