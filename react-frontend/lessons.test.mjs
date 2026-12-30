import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {lessons} from "./src/services/lessons.js";

const skills = JSON.parse(execFileSync("../.venv/Scripts/python.exe",[
  "-B", "-c",
  "import json,sys;sys.path.insert(0,'../backend');from careers import CAREERS;print(json.dumps(sorted(set.union(*CAREERS.values()))))"
], {encoding:"utf8"}));
assert.deepEqual(Object.keys(lessons).sort(),skills);
for (const lesson of Object.values(lessons)) {
  assert.equal(lesson.length,3);
  assert.ok(lesson.every(part=>part.trim().length>20));
}
console.log("All",skills.length,"skills have lessons, exercises and self-checks");
