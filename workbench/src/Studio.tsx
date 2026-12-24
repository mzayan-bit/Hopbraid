import { ManagedEvidence } from "./ManagedEvidence";
import { useLayoutEffect, useRef, useState } from "react";
import firstError from "../../research/day05/first-error.json";
import "./studio.css";

type Row = {
  event: {step:string; recorded_at:string; sequence:number; run_id:string; kind:string; evidence:string[]};
  data: {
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

export function Studio(){
  const graph=useRef<HTMLElement>(null);
  const [paths,draw]=useState<string[]>([]);
  const [strategy,plan]=useState("hybrid");
  const [policy,resolve]=useState("targeted");
  const [goal,setGoal]=useState(prompt);
  const [mode,setMode]=useState("pause");
  const [answer,setAnswer]=useState("");
  const [saved,setSaved]=useState(()=>localStorage.getItem("hopbraid.waiting"));
  const [variant,setVariant]=useState("C");
  const [rows,setRows]=useState<Row[]>(original);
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
    setAnswer("");
    setRows(items); setReplayed(replay); setError("");
    focus(items===original?items[2]:items.find(x=>title(x)==="read")??items[0]);
  }
  async function execute(replay=false,respond=false,run=rows[0].event.run_id,pause=false,branch=false){
    setBusy(true); setError("");
    try{
      const response=await fetch("/api/studio",{method:"POST",
        headers:{"Content-Type":"application/json","X-Hopbraid":"studio"},
        body:JSON.stringify(respond?{run,answer:Number(answer)}:replay?{run}:{goal,variant,mode,strategy,policy,pause,parent:branch?run:undefined})});
      if(response.status===400){ setError(respond?"Check the project number or reload the latest journal.":"No matching investigation. Try deployment, rollback or incident."); return; }
      if(!response.ok) throw Error();
      const items=await response.json();
      if(!Array.isArray(items)||!items.length) throw Error();
      display(items,replay);
    }catch{setError("Studio service unavailable. Start make studio and open the local workbench.");}
    finally{ setBusy(false); }
  }
  const last=rows[rows.length-1];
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
    <h1>Workflow Studio</h1>
    <ManagedEvidence/>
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
      <button disabled={busy} onClick={()=>display(original,true)}>Inspect first error</button>
      {rows!==original && <button disabled={busy} onClick={()=>execute(true)}>Replay journal</button>}
    </div>
    {rows===original?<p className="warning">The global reference 46 was used as a project number. Call #3 returned archive-0 instead of demo-r7. Select a timeline entry to inspect its evidence.</p>:
    <h2>{rows[0].data.goal}</h2>}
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
    <div className="board">
      <div>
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
