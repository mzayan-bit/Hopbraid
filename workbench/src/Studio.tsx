import type { Settings, Navigate, Selection } from "./Workspace";
import { Followup } from "./Followup";
import { ManagedEvidence } from "./ManagedEvidence";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import firstError from "../../research/day05/first-error.json";
import "./studio.css";

export type Row = {
  event: {plan_id:string; step:string; recorded_at:string; sequence:number; run_id:string; kind:string; evidence:string[]};
  data: {
    call_limit?:number; remaining_calls?:number; definition?:string; parent?:string; fresh_from?:string; source_digest?:string; strategy?:string; policy?:string; revision?:string; mode?:string;
    reused?:string[]; diff?:{invalidated:string[]}; recommendation?:string; assisted?:boolean; requirement?:{question:string}; status?:string; reason?:string; goal?:string; case?:string;
    bindings?:Record<string,[string,string]>; arguments?:Record<string,unknown>;
    result?:Record<string,unknown>; missing?:string[];
  };
};
type Link = {to:Row; input:string; source:Row; field:string};
const original:Row[]=firstError;
const prompt=firstError[0].data.source!.goal;
const pretty=(value:unknown)=>JSON.stringify(value,null,2);
const title=(r:Row)=>r.event.step;
const status=(r:Row)=>r.data.status??r.event.kind;

function RecordedPath({selected,choose}:{selected:Row;choose:(r:Row)=>void}){
  const source=firstError[0].data.source!;
  const choice=firstError[1].data.choice!;
  const result=firstError[2].data.result!;
  const report=firstError[3].data.report!;
  const usage=firstError[3].data.usage!;
  const nodes=[
    ["Deployment",source.namespace+" "+source.reference,source.revision],
    ["Proposal",choice.action+"("+choice.number+")","Project number"],
    ["Issue read","#"+result.number,result.revision],
    ["Report",report.owner,"Cites #"+firstError[3].data.citation],
  ];
  return <section className="recordPath" aria-label="Recorded decision path">
    <div className="recordHeading"><strong>Identity mismatch</strong><code>{source.repository}</code></div>
    <ol>{nodes.map(([name,value,detail],index)=><li key={name}>
      <button aria-pressed={original[index]===selected} onClick={()=>choose(original[index])}>
        <small>0{original[index].event.sequence} · {name}</small>
        <strong>{value}</strong><code>{detail}</code>
      </button>
    </li>)}</ol>
    <div className="recordHeading"><span>{usage.calls} tool call · {usage.inputs+usage.outputs} tokens</span>
      <span>{firstError[0].data.model} · ${usage.usd} API</span></div>
  </section>;
}

function Evidence({row,link}:{row:Row;link?:Link}){
  return <aside className="proof" aria-label="Evidence">
    <div className="label">Evidence · #{row.event.sequence}</div>
    <h2>{title(row)}</h2>
    {link && <div className="binding">
      <strong>{title(link.source)}.{link.field} → {title(link.to)}.{link.input}</strong>
      <pre>{pretty(link.source.data.result?.[link.field])??"Source unavailable"}</pre>
      <strong>Destination call · #{link.to.event.sequence}</strong>
      <pre>{pretty(link.to.data.arguments)??"No dispatch"}</pre>
    </div>}
    <div className="label">Recorded payload</div>
    <pre>{pretty(row.data)}</pre>
    <details><summary>Event and evidence digest</summary><pre>{pretty(row.event)}</pre></details>
  </aside>;
}

function CompareRuns({before,after}:{before:Row[];after:Row[]}){
  const byStep=(rows:Row[])=>new Map(rows.filter(r=>r.data.bindings).map(row=>[title(row),row]));
  const a=byStep(before),b=byStep(after);
  const keys=[...new Set([...a.keys(),...b.keys()])];
  const [picked,pick]=useState(keys[0]);
  const describe=(row?:Row)=>row?Object.values(row.data.bindings??{}).map(([node,field])=>node+"."+field).join(", ")||"Input":"—";
  return <details className="lineage">
    <summary>Compare source and current run</summary>
    <p>{after[0].data.parent?"Branch from checkpoint":"Fresh execution"} · source history digest <code>{after[0].data.source_digest}</code></p>
    <div className="runPair">
      {[before,after].map((rows,i)=><section key={i}>
        <strong>{i?"Current":"Source"} · {rows[0].data.strategy}</strong>
        <p>{rows[0].data.policy} · {status(rows.at(-1)!)}</p>
        <small>Run {rows[0].event.run_id}<br/>Definition {rows[0].data.definition??"unrecorded"}<br/>Final plan {rows.at(-1)!.event.plan_id}</small>
      </section>)}
    </div>
    {keys.map(key=>{
      const left=a.get(key),right=b.get(key);
      const changed=!left||!right||left.data.revision!==right.data.revision||status(left)!==status(right)||pretty(left.data.bindings)!==pretty(right.data.bindings)||pretty(left.data.result)!==pretty(right.data.result);
      return <button key={key} className="runPair" aria-pressed={key===picked} onClick={()=>pick(key)}>
        <span>{key} · {left?status(left):"absent"}<br/>{describe(left)}</span>
        <span>{!left?"Added":!right?"Removed":changed?"Changed":"Retained"} · {right?status(right):"absent"}<br/>{describe(right)}</span>
      </button>;
    })}
    <div className="runPair">{[a,b].map((steps,i)=><pre key={i}>{pretty(steps.get(picked))??"Step absent"}</pre>)}</div>
  </details>;
}

export function Studio({settings,target,go}:{settings:Settings;target?:Selection;go:Navigate}){
  const graph=useRef<HTMLElement>(null);
  const [width,resize]=useState(36);
  const [paths,draw]=useState<string[]>([]);
  const [strategy,plan]=useState(settings.strategy);
  const [policy,resolve]=useState(settings.policy);
  const [goal,setGoal]=useState(prompt);
  const [limit,setLimit]=useState(settings.limit);
  const [mode,setMode]=useState(settings.mode);
  const [answer,setAnswer]=useState("");
  const [saved,setSaved]=useState(()=>localStorage.getItem("hopbraid.waiting"));
  const [variant,setVariant]=useState("C");
  const [rows,setRows]=useState<Row[]>(original);
  const [history,list]=useState<{run:string;case:string;state:string;started:string;strategy:string}[]>();
  async function recent(){
    setBusy(true);setError("");
    try{
      const response=await fetch("/api/studio",{method:"POST",headers:{"Content-Type":"application/json","X-Hopbraid":"studio"},body:JSON.stringify({recent:true})});
      if(!response.ok)throw Error();
      list(await response.json());
    }catch{setError("Local journal index unavailable.");}
    finally{setBusy(false);}
  }
  const [source,setSource]=useState<Row[]>();
  const [selected,select]=useState<Row>(original[2]);
  const [link,setLink]=useState<Link>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [replayed,setReplayed]=useState(true);
  function focus(row:Row,edge?:Link){ select(row); setLink(edge); }
  function display(items:Row[],replay:boolean){
    if(items.at(-1)?.event.kind==="waiting"){
      localStorage.setItem("hopbraid.waiting",items[0].event.run_id);
      setSaved(items[0].event.run_id);
    }else if(saved===items[0].event.run_id){
      localStorage.removeItem("hopbraid.waiting"); setSaved(null);
    }
    list(undefined);setSource(undefined); setAnswer("");
    setRows(items); setReplayed(replay); setError("");
    focus(items===original?items[2]:items.find(x=>title(x)==="read")??items[0]);
  }
  async function execute(replay=false,respond=false,run=rows[0].event.run_id,pause=false,branch=false,fresh=false){
    setBusy(true); setError("");
    try{
      const response=await fetch("/api/studio",{method:"POST",
        headers:{"Content-Type":"application/json","X-Hopbraid":"studio"},
        body:JSON.stringify(respond?{run,answer:Number(answer)}:replay?{run}:{goal,variant,mode,strategy,policy,pause,call_limit:limit,parent:branch?run:undefined,fresh:fresh?run:undefined})});
      if(response.status===409){setError(response.statusText||"Checkpoint is not eligible. Run fresh.");return;}
      if(response.status===400){ setError(respond?"Check the project number or reload the latest journal.":"No matching investigation. Try deployment, rollback or incident."); return; }
      if(!response.ok) throw Error();
      const items=await response.json();
      if(!Array.isArray(items)||!items.length) throw Error();
      const prior=items[0].data.parent??items[0].data.fresh_from;
      let comparison;
      if(prior){
        const history=await fetch("/api/studio",{method:"POST",headers:{"Content-Type":"application/json","X-Hopbraid":"studio"},body:JSON.stringify({source_of:items[0].event.run_id})});
        if(history.ok) comparison=await history.json();
      }
      display(items,replay); setSource(comparison);
      if(replay&&target?.run===run&&target?.sequence){
        const found=items.find((r:Row)=>r.event.sequence===target.sequence);
        if(found)focus(found);
      }
      if(prior&&!comparison)setError("Source prefix unavailable or unverified. Comparison withheld.");
    }catch{setError("Studio service unavailable. Start make studio and open the local workbench.");}
    finally{ setBusy(false); }
  }
  useEffect(()=>{if(target)void execute(true,false,target.run);},[target]);
  const last=rows[rows.length-1];
  const control=rows[0].data.case==="1C"?rows.find(r=>title(r)==="read"&&status(r)==="completed"):undefined;
  const nodes=rows.filter(r=>r.data.bindings);
  const links=(to:Row):Link[]=>Object.entries(to.data.bindings??{}).map(([input,[parent,field]])=>
    ({to,input,source:nodes.find(n=>title(n)===parent)!,field}));
  const depth=(r:Row):number=>Math.max(0,...links(r).map(l=>depth(l.source)+1));
  const levels=Array.from(new Set(nodes.map(depth))).sort((a,b)=>a-b);
  useLayoutEffect(()=>{
    const panel=graph.current;
    if(!panel) return;
    const repaint=()=>{
      const bounds=panel.getBoundingClientRect();
      const edges=Array.from(panel.querySelectorAll<HTMLElement>(".edge"));
      draw(edges.map(edge=>{
        const node=panel.querySelector<HTMLElement>('[data-step="'+edge.dataset.parent+'"]')!;
        const a=node.getBoundingClientRect(), b=edge.getBoundingClientRect();
        const x=a.left+a.width/2-bounds.left, y=a.bottom-bounds.top;
        const u=b.left+b.width/2-bounds.left, v=b.top-bounds.top;
        const mid=(y+v)/2;
        return "M"+x+" "+y+" C"+x+" "+mid+" "+u+" "+mid+" "+u+" "+v;
      }));
    };
    const observer=new ResizeObserver(repaint);
    observer.observe(panel);
    repaint();
    return ()=>observer.disconnect();
  },[rows,selected,link]);
  return <div className="explore studio">
    <div className="label">Local · synthetic investigations</div>
    <div className="studioTitle"><h1>Workflow Studio</h1><ManagedEvidence/></div>
    <form onSubmit={e=>{e.preventDefault();void execute();}}>
      <label>Investigation goal<input required maxLength={400} value={goal} onChange={e=>setGoal(e.target.value)}/></label>
      <label>Fixture<select value={variant} onChange={e=>setVariant(e.target.value)}>
        <option value="A">Direct ID</option><option value="B">Visible resolver</option>
        <option value="C">Hidden resolver</option><option value="D">Missing evidence</option>
      </select></label>
      <label>Handling<select value={mode} onChange={e=>setMode(e.target.value)}>
        <option value="pause">Pause for input</option><option value="proposal">Proposal only</option>
      </select></label>
      <button className="run" disabled={busy}>Run control</button>
    </form>
    <div className="studioBar">
      <label>Call limit<input type="number" value={limit} min="1" max="12" onChange={e=>setLimit(Number(e.target.value))}/></label>
      <label>Planning<select value={strategy} onChange={e=>plan(e.target.value)}>
        <option value="complete">Complete</option><option value="incremental">Incremental</option><option value="hybrid">Hybrid</option>
      </select></label>
      <label>Uncertainty<select value={policy} onChange={e=>resolve(e.target.value)}>
        <option value="targeted">Targeted acquisition</option><option value="immediate">Immediate clarification</option>
      </select></label>
      {mode==="pause" && <button disabled={busy} onClick={()=>execute(false,false,undefined,true)}>Pause after source</button>}
      {last.event.step==="checkpoint" && <button className="run" disabled={busy} onClick={()=>execute(false,false,undefined,false,true)}>Branch from checkpoint</button>}
    </div>
    <small>Matches one of eight goals by keyword. The local control uses deterministic reads.</small>
    {error && <p role="alert">{error}</p>}
    <div className="studioBar">
      <div className="label">{rows===original?"Recorded failure · Qwen3 8B · 1C":(replayed?"Historical replay":"Control run")+" · "+rows[0].data.case}</div>
      {saved && saved!==rows[0].event.run_id && <button disabled={busy} onClick={()=>execute(true,false,saved)}>Open waiting run</button>}
      <button disabled={busy} onClick={()=>history?list(undefined):recent()}>{history?"Close history":"Recent runs"}</button>
      <button disabled={busy} onClick={()=>display(original,true)}>Inspect first error</button>
      {rows!==original && <>
        <button disabled={busy} onClick={()=>go("Inspector",{run:rows[0].event.run_id,sequence:selected.event.sequence})}>Inspect selected event</button>
        <button disabled={busy} onClick={()=>execute(true)}>Replay journal</button>
        <button disabled={busy} onClick={()=>execute(false,false,undefined,false,false,true)}>Run fresh</button>
      </>}
    </div>
    {history && <section className="recentRuns" aria-label="Recent local runs">
      {history.length===0 && <p>No Studio runs recorded.</p>}
      {history.map(item=><button key={item.run} disabled={busy} onClick={()=>execute(true,false,item.run)}>
        {item.case} · {item.strategy} · {item.state} · {new Date(item.started).toLocaleString()} · {item.run.slice(0,8)}
      </button>)}
    </section>}
    {source && <CompareRuns key={rows[0].event.run_id} before={source} after={rows}/>}
    {rows!==original && last.event.step!=="checkpoint" && <small>Reuse requires a checkpoint paused after source. Run fresh repeats local reads with current permissions.</small>}
    {rows===original?<p className="warning">The global reference 46 was used as a project number. Call #3 returned archive-0 instead of demo-r7. Select a timeline entry to inspect its evidence.</p>:
    <h2>{rows[0].data.goal}</h2>}
    {last.data.remaining_calls!==undefined && <p>At this event · {last.data.remaining_calls} of {rows[0].data.call_limit} calls remaining</p>}
    {last.event.kind==="finished" && last.data.status==="completed" && rows[0].data.mode==="pause" && rows[0].data.call_limit!==undefined &&
      <Followup key={"review-"+rows[0].event.run_id} run={rows[0].event.run_id}/>}
    {last.event.kind==="waiting" && last.data.requirement &&
      <section className="binding">
        <strong>{last.data.requirement.question}</strong>
        <form className="clarify" onSubmit={e=>{e.preventDefault();void execute(false,true);}}>
          <label>Confirmed local issue number<input type="number" required min="1" step="1" value={answer} onChange={e=>setAnswer(e.target.value)}/></label>
          <button disabled={busy} className="run">Submit answer</button>
        </form>
      </section>}
    {last.data.recommendation && <p className="binding" role="status">Proposal only · {last.data.recommendation}</p>}
    {last.data.assisted && <p className="binding" role="status">Assisted result · Inspect the final report in the timeline.</p>}
    {rows.some(r=>r.data.diff) && <details><summary>Plan changes</summary>
      {rows.filter(r=>r.data.diff).map((r,i)=><button key={i} onClick={()=>focus(r)}>Stage {i+1} · Reused {r.data.reused?.join(", ")||"none"} · Recheck {r.data.diff?.invalidated.join(", ")||"none"}</button>)}
    </details>}
    {control && <details className="lineage">
      <summary>Compare read with development failure</summary>
      <p>Separate synthetic runs for the same deployment goal. The original model output and its evidence remain unchanged.</p>
      <div className="runPair">{[original[2],control].map((r,i)=><section key={i}>
        <strong>{i?"Deterministic control":"Recorded model failure"} · #{r.event.sequence}</strong>
        <pre>{pretty({arguments:r.data.arguments,record:i?r.data.result?.issue:r.data.result,evidence:r.event.evidence})}</pre>
      </section>)}</div>
    </details>}
    <label className="resizeProof">Evidence width · {width}%
      <input type="range" min="27" max="54" value={width} onChange={e=>resize(Number(e.target.value))}/>
    </label>
    <div className="board" style={{"--proof-size":width+"%"} as React.CSSProperties}>
      <div>
        {rows===original&&<RecordedPath selected={selected} choose={focus}/>}
        {nodes.length>0 && <section ref={graph} aria-label="Execution graph" className="dag">
          <svg aria-hidden="true" className="wires">{paths.map((path,i)=><path key={i} d={path}/>)}</svg>
          {levels.map(level=><div key={level} className="layer">
            {nodes.filter(n=>depth(n)===level).map(n=><div key={title(n)} className="vertex">
              {links(n).map(l=><button className="edge" data-parent={title(l.source)} key={l.input} aria-pressed={link?.to===n && link.input===l.input}
                onClick={()=>focus(l.source,l)}>{title(l.source)}.{l.field} → {l.input}</button>)}
              <button className="node" data-step={title(n)} data-state={status(n)} aria-pressed={selected===n} onClick={()=>focus(n)}>
                <strong>{title(n)}</strong><small>{status(n)}</small>
              </button>
            </div>)}
          </div>)}
        </section>}
        <div className="label">Execution timeline · UTC</div>
        <div className="timeline">{rows.map(r=>
          <button key={r.event.sequence} aria-pressed={selected===r} onClick={()=>focus(r)}>
            <code>#{r.event.sequence}</code><time>{r.event.recorded_at.slice(11,23)}</time>
            <strong>{title(r)}</strong><span>{status(r)}</span>
          </button>)}</div>
      </div>
      <Evidence row={selected} link={link}/>
    </div>
  </div>;
}
