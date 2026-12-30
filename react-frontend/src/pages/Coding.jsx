import {useState} from "react";

export default function Coding({questions, busy, submit, error, clear}) {
  const [level, filter] = useState("All");
  const [selected, select] = useState(null);
  const visible = questions.filter(q=>level==="All" || q.level===level);
  const solved = visible.filter(q=>q.explanation).length;
  const current = visible.find(q=>q.id===selected) || visible.find(q=>!q.explanation) || visible[0];
  const next = visible.find(q=>!q.explanation && q.id!==current.id);
  function choose(id) {
    clear();
    select(id);
  }
  return <>
    <h1>Python practice</h1>
    <p>Predict the printed output without quotation marks. A fixed answer key checks your text. No code runs.</p>
    <label>Difficulty
      <select value={level} disabled={busy} onChange={e=>{filter(e.target.value); choose(null)}}>
        {["All","Easy","Medium","Hard"].map(name=><option key={name}>{name}</option>)}
      </select>
    </label>
    <label>Exercise · {solved} of {visible.length} solved
      <select value={current.id} disabled={busy} onChange={e=>choose(e.target.value)}>
        {visible.map(q=><option key={q.id} value={q.id}>{q.explanation?"✓ ":""}{q.title}</option>)}
      </select>
    </label>
    <article key={current.id}>
      <strong>{current.level}</strong>
      <h2>{current.title}</h2>
      <pre>{current.code}</pre>
      <details><summary>Show hint</summary><p>{current.hint}</p></details>
      {current.explanation ? <div role="status">
        <h3>✓ Solved</h3>
        <p>{current.explanation}</p>
        {next ? <button onClick={()=>choose(next.id)}>Next unsolved exercise</button> :
          <p>All exercises in this selection are complete.</p>}
      </div> : <form onSubmit={e=>{
        e.preventDefault();
        select(current.id);
        submit("/complete",{item:current.id,answer:e.currentTarget.elements.answer.value});
      }}>
        <label>Printed output
          <textarea name="answer" rows={1} maxLength={120} required onChange={clear}/>
        </label>
        <button disabled={busy}>Check answer</button>
        {error && <p role="alert" className="error-message">{error}</p>}
      </form>}
    </article>
  </>;
}
