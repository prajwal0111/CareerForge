import {useEffect, useState} from "react";
import {preparation} from "../services/api";

export default function Analytics({token}) {
  const [data, set] = useState(null);
  const [error, fail] = useState("");
  useEffect(()=>{
    let active = true;
    preparation(token,"/analytics").then(d=>active && set(d)).catch(e=>active && fail(e.message));
    return ()=>{active=false};
  },[token]);
  if (!data) return <p role="status">{error || "Loading…"}</p>;
  return <section className="prep">
    <h1>Student analytics</h1>
    <p>Local student accounts only. Each student’s latest assessment contributes once.</p>
    <div className="stats-grid">
      <div className="stat-card"><h3>Students</h3><p>{data.students}</p></div>
      <div className="stat-card"><h3>Assessed</h3><p>{data.assessed}</p></div>
      <div className="stat-card"><h3>Average skill match</h3><p>{data.average===null?"—":data.average+"%"}</p></div>
    </div>
    <article><h2>Practice participation</h2>
      <p>Students with a coding solve · {data.solvers}</p>
      <p>Exercises solved across students · {data.solved}</p>
      <p>Students with an interview response · {data.interviewed}</p>
    </article>
    <article><h2>Skills to prioritize</h2>
      <p>Number of assessed students missing each target skill</p>
      {data.gaps.length ? <ol>{data.gaps.map(([skill,n])=><li key={skill}>{skill} · {n}</li>)}</ol> :
        <p>No gaps reported.</p>}
    </article>
    <article><h2>Open jobs by student interest</h2>
      {!data.jobs.length && <p>No open jobs.</p>}
      {[...data.jobs].sort((a,b)=>b.saves-a.saves).map(j=>
        <p key={j.id}>{j.title} · {j.company} · Saves {j.saves}</p>)}
    </article>
  </section>;
}
