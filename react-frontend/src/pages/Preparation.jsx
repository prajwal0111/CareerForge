import {lessons} from "../services/lessons";
import Coding from "./Coding";
import {matchSkills} from "../services/resume";
import {useState, useEffect} from "react";
import {Link} from "react-router";
import {preparation, readDocx} from "../services/api";

const tasks = {
  interview: [
    ["hr", "Describe a disagreement on a team. How did you resolve it?",
      "Check your answer for context, your own action and a measurable outcome."],
    ["technical", "Walk through a bug you diagnosed in a project.",
      "Did you explain the reproduction steps, root cause, fix and regression test?"]
  ]
};

function Resume({careers,token}) {
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  async function loadFile(event) {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    fail("");
    if (!file.name.toLowerCase().endsWith(".docx") || file.size > 2097152) {
      fail("Choose a DOCX file up to 2 MiB.");
      return;
    }
    wait(true);
    try { edit((await readDocx(token,file)).text); }
    catch (e) { fail(e.message); }
    finally { wait(false); }
  }
  const [career, choose] = useState(Object.keys(careers)[0]);
  const [text, edit] = useState("");
  const found = matchSkills(text, careers[career]);
  return <>
    <h1>Resume review</h1>
    <p>Local keyword check. Pasted text stays in this tab. DOCX imports go to the local server for in-memory body text extraction. PDF and AI review are unavailable.</p>
    <select aria-label="Target career" value={career} onChange={e=>choose(e.target.value)}>
      {Object.keys(careers).map(c=><option key={c}>{c}</option>)}
    </select>
    <label>Replace text from DOCX (up to 2 MiB)
      <input type="file" accept=".docx" disabled={busy} onChange={loadFile}/>
    </label>
    {busy && <p role="status">Reading document…</p>}
    {error && <p role="alert">{error}</p>}
    <textarea disabled={busy} aria-label="Resume text" placeholder="Paste resume text" rows="9" value={text} onChange={e=>edit(e.target.value)}/>
    {text.trim() && <article>
      <h2>{found.length} of {careers[career].length} keywords found</h2>
      <p>Found · {found.join(", ") || "None"}</p>
      <p>Missing · {careers[career].filter(s=>!found.includes(s)).join(", ") || "None"}</p>
      {!/\b(projects?|experience)\b/i.test(text) && <p>Add a projects or experience section.</p>}
      {!/\d+%/.test(text) && <p>Quantify an outcome where possible, such as a percentage improvement.</p>}
      <Link to="/skill-analyzer" state={{career,skills:found.join(", ")}}>Review skills and create a roadmap →</Link>
    </article>}
  </>
}

export default function Preparation({page, token, user}) {
  const [data, set] = useState(null);
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const [feedback, show] = useState("");
  useEffect(()=>{
    let active = true;
    preparation(token).then(d=>active && set(d)).catch(e=>active && fail(e.message));
    return ()=>{active=false};
  },[token]);

  async function save(path, body, form) {
    wait(true);
    fail("");
    show("");
    try {
      const result = await preparation(token,path,body);
      form?.reset();
      show(result);
      set(await preparation(token));
    } catch(e) {fail(e.message)}
    finally {wait(false)}
  }
  if (!data) return <p role="status">{error || "Loading…"}</p>;
  const {done, missing, career, jobs, careers} = data;
  const admin = user.role === "admin";
  const count = ids => ids.filter(id=>done.includes(id)).length;
  const plan = Object.keys(lessons).filter(skill=>missing.includes(skill));
  const steps = plan.map(s=>career+"/"+s);
  function mark(item,label) {
    return done.includes(item) ? <strong>✓ {item.startsWith("job/")?"Saved":"Completed"}</strong> :
      <button disabled={busy} onClick={()=>save("/complete",{item})}>{label}</button>
  }
  return <section className="prep">
    {page==="resume" && <Resume careers={careers} token={token}/>}
    {page==="summary" && <article>
      <h2>Practice progress</h2>
      Interviews {count(["hr","technical"])}/2 · Coding {count(data.coding.map(q=>q.id))}/{data.coding.length} · Saved openings {jobs.filter(j=>done.includes("job/"+j.id)).length}
      {career && <p>{career} · {count(steps)} of {steps.length} current gaps practiced</p>}
    </article>}
    {page==="roadmap" && <>
      <h1>Learning roadmap</h1>
      <p>{career ? career+" · Based on your latest assessment." : "Save a skill assessment to generate your plan."}</p>
      {career && !missing.length && <p>All target skills covered. Try a mock interview.</p>}
      {plan.map((skill,i)=><article key={skill}>
        <h2>Week {i+1} · {skill}</h2>
        <p>{lessons[skill][0]}</p>
        <h3>Portfolio exercise</h3>
        <p>{lessons[skill][1]}</p>
        <details><summary>Self-check</summary><p>{lessons[skill][2]}</p></details>
        {mark(steps[i],"Mark practiced")}
      </article>)}
      <Link to="/skill-analyzer">Reassess skills to update this plan →</Link>
    </>}
    {page==="coding" && <Coding questions={data.coding} busy={busy} submit={save} error={error} clear={()=>fail("")}/>}
    {page==="interview" && <>
      <h1>Mock interview</h1>
      <p>Rule-based feedback checks for phrases, not meaning or accuracy. No AI or audio. Answers are not saved.</p>
      {tasks.interview.map(([item,prompt,hint])=><article key={item}>
        <h3>{prompt}</h3>
        <form onSubmit={e=>{
          e.preventDefault();
          save("/complete",{item,answer:e.currentTarget.elements.answer.value})
        }}>
          <textarea onChange={()=>{if(feedback.completed===item) show(""); fail("")}} required name="answer" aria-label={item+" answer"} maxLength={3000} rows={5}
            placeholder="Answer in at least 15 words"/>
          <button disabled={busy}>Finish response</button>
        </form>
        {done.includes(item) && <p>✓ Completed · {hint}</p>}
        {feedback.completed===item && <div role="status">
          {feedback.feedback ? <>
            <h3>Rule-based review · {feedback.feedback.words} words</h3>
            <p>Phrase cues found · {feedback.feedback.detected.join(", ") || "None"}</p>
            <h4>For your next attempt</h4>
            <ul>{feedback.feedback.suggestions.map(tip=><li key={tip}>{tip}</li>)}</ul>
          </> : <strong>Response accepted</strong>}
        </div>}
      </article>)}
    </>}
    {page==="jobs" && <>
      <h1>Placement board</h1>
      <p>Local postings only. External feeds and applications are unavailable.</p>
      {admin && <article><h2>Publish an opening</h2>
        <form onSubmit={e=>{
          e.preventDefault();
          save("/jobs",Object.fromEntries(new FormData(e.currentTarget)),e.currentTarget)
        }}>
          <input name="title" required maxLength={100} placeholder="Job title"/>
          <input name="company" required maxLength={100} placeholder="Company"/>
          <select name="career" aria-label="Career">{Object.keys(careers).map(c=><option key={c}>{c}</option>)}</select>
          <button disabled={busy}>Publish</button>
        </form>
      </article>}
      {!jobs.length && <p>No open positions yet.</p>}
      {jobs.map(j=><article key={j.id}>
        <h2>{j.title} · {j.company}</h2>
        <p>{j.career}{career===j.career && " · Matches your target"}</p>
        {mark("job/"+j.id,"Save opening")}
        {admin && <button disabled={busy} onClick={()=>save("/jobs/"+j.id+"/close",{})}>Close opening</button>}
      </article>)}
    </>}
    {page!=="coding" && error && <p role="alert" className="error-message">{error}</p>}
  </section>
}
