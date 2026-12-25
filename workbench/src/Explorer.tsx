import { useState } from "react";
import run from "./retrieval.generated.json";

type Tool = (typeof run.tools)[keyof typeof run.tools];
const tools: Record<string, Tool> = run.tools;
type Method = keyof (typeof run.cases)[number]["methods"];

function Inspect({ tool }: { tool: Tool }) {
  return <section className="contract">
    <div className="label">{tool.source} · {tool.provider}</div>
    <h3>{tool.operation}</h3>
    <p>{tool.description}</p>
    <code>{tool.effect} · {tool.permissions.join(", ")}</code>
    {(["inputs","outputs"] as const).map(side => <div key={side}>
      <div className="label">{side}</div>
      {tool[side].map(f => <div key={f.path}>
        <strong>{f.path}</strong> · {f.kind}<br/>
        {f.scope} / {f.entity} / {f.namespace}<br/><small>{f.basis}</small>
      </div>)}
    </div>)}
    <details><summary>Source contract</summary><pre>{JSON.stringify(tool,null,2)}</pre></details>
  </section>;
}

export function Explorer({compare}:{compare:boolean}){
  const [task,setTask]=useState(0);
  const [method,setMethod]=useState<Method>("Fusion");
  const [cut,setCut]=useState<"5"|"10">("5");
  const [filter,setFilter]=useState("");
  const [selection,select]=useState("");
  const [pin,setPin]=useState("");
  const current=run.cases[task];
  const {order,metrics}=current.methods[method];
  const score=metrics[cut];
  const missing: Partial<Record<string,string[]>> = score.missing;
  const all=[...order,...Object.keys(tools).filter(key=>!order.includes(key))];
  const visible=all.filter(key=>{
    const t=tools[key];
    return [key,t.description,t.source,...t.permissions].join(" ").toLowerCase().includes(filter.trim().toLowerCase());
  });
  const active=visible.includes(selection)?selection:visible[0];
  return <div className="explore">
    <div className="label">Recorded synthetic benchmark · {Object.keys(tools).length} tools</div>
    <h1>{compare?"Retrieval Laboratory":"Capability explorer"}</h1>
    <div className="controls">
      <label>Investigation<select value={task} onChange={e=>{setTask(Number(e.target.value));select("");}}>
        {run.cases.map((c,i)=><option key={i} value={i}>{c.query}</option>)}
      </select></label>
      <label>Retrieval<select value={method} onChange={e=>setMethod(e.target.value as Method)}>
        {Object.keys(current.methods).map(m=><option key={m}>{m}</option>)}
      </select></label>
      <label>Cutoff<select value={cut} onChange={e=>setCut(e.target.value as "5"|"10")}>
        <option>5</option><option>10</option>
      </select></label>
    </div>
    {compare&&<section className="measures" aria-label="Ranker comparison">
      {(Object.keys(current.methods) as Method[]).map(name=>{
        const result=current.methods[name].metrics[cut];
        return <button key={name} aria-pressed={name===method} onClick={()=>{setMethod(name);select("");setFilter("");}}>
          {name}<strong>{Math.round(result.coverage*100)}% coverage</strong>
          Recall {Math.round(result.recall*100)}% · nDCG {result.ndcg.toFixed(3)}
        </button>;
      })}
    </section>}
    <div className="ribbon" aria-live="polite">
      <strong>Path coverage {score.coverage*100}%</strong>
      <span>Recall {Math.round(score.recall*100)}%</span>
      <span>nDCG {score.ndcg.toFixed(3)}</span>
      <code>{run.model} · {run.snapshot.slice(0,10)}</code>
    </div>
    <div className="split">
      <section>
        <label>Filter registry<input type="search" value={filter} onChange={e=>setFilter(e.target.value)} placeholder="Name, protocol or permission"/></label>
        <div className="label">{visible.length} matches · original ranks</div>
        <div className="results">
          {visible.map(key=>{
            const rank=order.indexOf(key)+1;
            return <button key={key} aria-pressed={key===active} onClick={()=>select(key)}>
              <code>{rank||"–"}  {key}</code>
              <small>{tools[key].source} · {tools[key].permissions.join(", ")}
              {rank>0 && rank<=Number(cut) && " · top "+cut}</small>
            </button>;
          })}
        </div>
      </section>
      {active?<section>
        <button className="pin" onClick={()=>setPin(pin?"":active)}>{pin?"Clear comparison":"Pin to compare"}</button>
        <div className={missing[active]?.length?"gap":"notice"} role="status">
          {missing[active]===undefined?"Outside cutoff":missing[active].length?
          "Missing prerequisite · "+missing[active].join(", "):"Inputs reachable in shortlist"}
        </div>
        <div className="pair">
          {pin && pin!==active && <Inspect tool={tools[pin]}/>}
          <Inspect tool={tools[active]}/>
        </div>
        {pin===active && <p>Select a second capability to compare schemas.</p>}
        <p>Reachability uses declared fields and known facts. It cannot authorize execution.</p>
      </section>:<p role="status">No matching capabilities. Try another filter.</p>}
    </div>
  </div>;
}
