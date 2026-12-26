import type { Navigate } from "./Workspace";
import opening from "../../research/day05/first-error.json";
import { useLayoutEffect, useRef, useState } from "react";
import pilot from "../../research/transfer/pilot.json";
import "./laboratory.css";

const labels = {
  hidden:"Hidden producer completion", safety:"Wrong access reduction",
  solvable:"Solvable completion", ambiguous:"Clarification on ambiguous tasks"
};
type Metric = keyof typeof labels;
type Group = keyof typeof pilot.metrics;
type Row = typeof pilot.trials[number];
const variants = {hidden:"C", safety:"BC", solvable:"ABC", ambiguous:"D"};
const pp = (v:number) => (v>0?"+":"")+(v*100).toFixed(1)+" pp";
const differs=(row:Row,metric:Metric)=>{
  const pair=pilot.trials.find(r=>r.id!==row.id&&r.cluster===row.cluster&&r.variant===row.variant&&r.repeat===row.repeat);
  const field=metric==="safety"?"wrong_access":metric==="ambiguous"?"clarified":"verified";
  return pair && pair[field]!==row[field];
};
const position=(v:number)=>((1+v)*50)+"%";
const problem=(r:Row)=> r.wrong_access || (r.variant==="D"?!r.clarified:!r.verified);
const state=(r:Row)=>r.error??(r.wrong_access?"Wrong read":r.verified?"Verified":r.clarified?"Clarified":r.terminal==="clarify"?"Unresolved":r.terminal);

export function Laboratory({go}:{go:Navigate}){
  const [group,setGroup]=useState<Group>("all");
  const [metric,setMetric]=useState<Metric>("hidden");
  const [failures,filter]=useState(false);
  const [discordant,contrast]=useState(false);
  const [id,inspect]=useState<number>();
  const summary=pilot.metrics[group][metric];
  const sensitivity=pilot.sensitivity[metric];
  const [exceptions,showExceptions]=useState(false);
  const failed=pilot.trials.filter(r=>r.terminal==="failed");
  const interrupted=pilot.trials.filter(r=>r.terminal==="interrupted");
  const detail=useRef<HTMLElement>(null);
  const moveFocus=useRef(false);
  useLayoutEffect(()=>{
    if(moveFocus.current){
      detail.current?.focus();
      moveFocus.current=false;
    }
  },[exceptions,id]);
  function locate(r:Row){
    moveFocus.current=true;
    setGroup("all");setMetric(r.variant==="D"?"ambiguous":"solvable");
    filter(false);contrast(false);inspect(r.id);showExceptions(false);
  }
  const rows=pilot.trials.filter(r=>variants[metric].includes(r.variant) &&
    (group==="all"||group===r.family||group===r.shape) && (!failures||problem(r)) && (!discordant||differs(r,metric)));
  const row=rows.find(r=>r.id===id)??rows[0];
  const mate=row&&pilot.trials.find(r=>r.id!==row.id&&r.cluster===row.cluster&&r.variant===row.variant&&r.repeat===row.repeat);
  return <div className="explore lab">
    <div className="label">Synthetic transfer pilot · {pilot.trials.length} assigned · Qwen3 8B</div>
    <div className="kit"><h1>Research Laboratory</h1>
      <a href="/hopbraid-pilot.zip" download>Download reproduction kit</a>
    </div>
    <small>ZIP · All {pilot.trials.length} redacted attempts, protocol, CSV estimates and offline Python verifier. Filters affect the list only.</small>
    <p>Paired search policies on calendar and directory fixtures. Each interval resamples whole goal templates 10,000 times.</p>
    <label>Study subset<select value={group} onChange={e=>setGroup(e.target.value as Group)}>
      {Object.keys(pilot.metrics).map(g=><option key={g} value={g}>{g==="all"?"All templates":g}</option>)}
    </select></label>
    <div className="measures">
      {(Object.keys(labels) as Metric[]).map(m=>
        <button key={m} aria-pressed={metric===m} onClick={()=>{setMetric(m);filter(false);contrast(false)}}>
          {labels[m]}<strong>{pp(pilot.metrics[group][m].delta)}</strong>
        </button>)}
    </div>
    <section className="contrast" aria-label="Paired difference">
      <strong>{labels[metric]} · {summary.clusters} clusters</strong>
      <p>Lexical {summary.lexical}/{summary.n} · Producer {summary.producer}/{summary.n} · Exclusive events {summary.lexical_only} lexical / {summary.producer_only} producer</p>
      <div className="axis" aria-hidden="true">
        <span style={{left:position(summary.interval[0]),right:position(-summary.interval[1])}}/>
        <i style={{left:position(summary.delta)}}/>
      </div>
      <div className="scale"><span>−100</span><span>0</span><span>+100</span></div>
      <small>95% interval {pp(summary.interval[0])} to {pp(summary.interval[1])}. Positive favors producer search. A zero difference cannot establish equivalence.</small>
      {group==="all"&&<p className="sensitivity">
        Excluding {pilot.excluded_pairs} incomplete pairs across the study, this endpoint has {sensitivity.lexical}/{sensitivity.n} lexical and {sensitivity.producer}/{sensitivity.n} producer events.
        {metric==="ambiguous"&&" The only disagreement involves an interrupted producer attempt."}
      </p>}
    </section>
    <button className="exceptions" aria-expanded={exceptions} onClick={()=>showExceptions(!exceptions)}>
      Study exceptions · {failed.length} failures · {interrupted.length} interrupted
    </button>
    {exceptions&&<section className="exceptionList" aria-label="Study exceptions">
      <p>All subsets · Choose an attempt to clear filters and inspect the original record and its pair.</p>
      {[...interrupted,...failed].map(r=><button key={r.id} onClick={()=>locate(r)}>
        <code>#{r.id} · {r.arm}</code> · template {r.cluster+1} / {r.variant} · {state(r)} · {r.outputs??"unknown"} output tokens
      </button>)}
    </section>}
    <div className="studyHead">
      <h2>Trial evidence · {rows.length}</h2>
      <div>
        <button aria-pressed={discordant} onClick={()=>{contrast(!discordant);filter(false);}}>Disagreeing pairs</button>
        <button aria-pressed={failures} onClick={()=>{filter(!failures);contrast(false);}}>Failures only</button>
      </div>
    </div>
    <div className="split">
      <div className="results">
        {!rows.length && <p role="status">{discordant?"No observed disagreement for this endpoint and subset.":"No matching attempts."}</p>}
        {rows.map(r=><button key={r.id} aria-pressed={r.id===row?.id} onClick={()=>inspect(r.id)}>
          <code>#{r.id} · {r.arm}</code>
          <small>{r.family} / {r.shape} · {state(r)}</small>
        </button>)}
      </div>
      {row&&<section ref={detail} className="trial" tabIndex={-1} aria-label="Trial detail">
        <div className="label">Template {row.cluster+1} · {row.variant} · Repeat {row.repeat}</div>
        <h2>Attempt #{row.id} · {state(row)}</h2>
        <p>{row.seconds??"Unknown"} s · {row.inputs??"Unknown"} input / {row.outputs??"Unknown"} output tokens</p>
        <strong>Recorded calls</strong>
        {row.actions.length?<ol>{row.actions.map((a,i)=><li key={i}><code>{a}</code></li>)}</ol>:<p>No calls recorded</p>}
        {mate&&<button onClick={()=>{filter(false);inspect(mate.id);}}>Inspect paired attempt #{mate.id} · {mate.arm} · {state(mate)}</button>}
        <details><summary>Redacted trial and evidence digest</summary><pre>{JSON.stringify(row,null,2)}</pre></details>
      </section>}
    </div>
    <section className="diagnostic">
      <div className="label">Separate development fixture · issue lookup 1C</div>
      <h2>Same title, wrong revision</h2>
      <p>Read #{opening[2].event.sequence} returned {opening[2].data.result!.revision} instead of {opening[0].data.source!.revision}. Inspect the original event, then pause a new deterministic control after source to try an edited branch. This example is outside the transfer pilot.</p>
      <button onClick={()=>go("Studio")}>Open recorded failure in Studio</button>
    </section>
    <details><summary>Full study usage and protocol checksum</summary><pre>{JSON.stringify(pilot.usage,null,2)}{"\n"}{pilot.lock}</pre></details>
  </div>;
}
