import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Row } from "./Studio";
import catalog from "./retrieval.generated.json";
import pilot from "../../research/transfer/pilot.json";
import "./workspace.css";

export const screens = ["Overview","Studio","Capabilities","Retrieval","Research","Inspector","Configuration","Contracts"] as const;
export type Screen = typeof screens[number];
export type Selection = {run:string; sequence?:number};
export type Navigate = (view:Screen, target?:Selection)=>void;
export const defaults={strategy:"hybrid",policy:"targeted",mode:"pause",limit:12};
export type Settings=typeof defaults;

export function loadSettings():Settings{
  try{
    const p=JSON.parse(localStorage.getItem("hopbraid.defaults")??"null");
    if(p && ["complete","incremental","hybrid"].includes(p.strategy) &&
       ["targeted","immediate"].includes(p.policy) && ["pause","proposal"].includes(p.mode) &&
       Number.isInteger(p.limit) && p.limit>0 && p.limit<=12)return p;
  }catch{/* Browser persistence is optional. */}
  return defaults;
}

export function Palette({go}:{go:Navigate}){
  const dialog=useRef<HTMLDialogElement>(null);
  const [query,change]=useState("");
  function open(){change("");dialog.current?.showModal();}
  useLayoutEffect(()=>{
    const shortcut=(e:KeyboardEvent)=>{
      if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();open();}
    };
    window.addEventListener("keydown",shortcut);
    return ()=>window.removeEventListener("keydown",shortcut);
  },[]);
  const choices=screens.filter(x=>x.toLowerCase().includes(query.trim().toLowerCase()));
  function choose(view:Screen){dialog.current?.close();go(view);}
  return <>
    <button className="keys" aria-label="Command palette" aria-keyshortcuts="Control+k Meta+k" onClick={open}>⌘ / Ctrl K</button>
    <dialog ref={dialog} aria-label="Workspace commands">
      <label>Go to workspace<input autoFocus type="search" value={query} onChange={e=>change(e.target.value)}
        onKeyDown={e=>{if(e.key==="Enter"&&choices.length){e.preventDefault();choose(choices[0]);}}}/></label>
      {choices.map(x=><button key={x} onClick={()=>choose(x)}>{x}</button>)}
      {!choices.length&&<p>No matching workspace</p>}
      <button onClick={()=>dialog.current?.close()}>Close</button>
    </dialog>
  </>;
}

type Run={run:string; case:string; started:string; state:string; outcome:string|null; strategy:string; events:number; parent:string|null};
async function read<T>(data:object,signal:AbortSignal):Promise<T>{
  const response=await fetch("/api/studio",{method:"POST",headers:{"Content-Type":"application/json","X-Hopbraid":"studio"},body:JSON.stringify(data),signal});
  if(!response.ok)throw Error();
  return response.json();
}

export function Journal({go,inspect,target}:{go:Navigate;inspect:boolean;target?:Selection}){
  const [runs,setRuns]=useState<Run[]>([]);
  const [events,setEvents]=useState<Row[]>([]);
  const [filter,setFilter]=useState("");
  const [selected,select]=useState(target);
  const [state,status]=useState("Connecting");
  const [refresh,update]=useState(0);
  const [watch,follow]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    const signal=controller.signal;
    let timer:number;
    async function sync(){
      try{
        const index=await read<Run[]>({recent:true},signal);
        const run=selected?.run??index[0]?.run;
        const rows=inspect&&run?await read<Row[]>({run},signal):[];
        if(signal.aborted)return;
        setRuns(index);setEvents(rows);status("Connected");
      }catch{if(!signal.aborted)status("Disconnected");}
      finally{if(watch&&!signal.aborted)timer=window.setTimeout(sync,4000);}
    }
    void sync();
    return ()=>{controller.abort();clearTimeout(timer);};
  },[inspect,selected?.run,watch,refresh]);
  const active=events.find(r=>r.event.sequence===selected?.sequence)??events.at(-1);
  const id=events[0]?.event.run_id;
  const visible=runs.filter(r=>!filter||r.state===filter);
  return <div className="explore journal">
    <div className="label">Local journal · synthetic investigations</div>
    <h1>{inspect?"Execution Inspector":"Intelligence Overview"}</h1>
    <div className="studioBar">
      <strong role="status">{state}</strong>
      <button onClick={()=>update(n=>n+1)}>Refresh journal</button>
      <button aria-pressed={watch} onClick={()=>follow(!watch)}>Follow every 4 s</button>
    </div>
    {state==="Disconnected"&&<p role="alert">Journal unavailable. Start the local service and refresh. Any visible results are from the last successful read.</p>}
    {!inspect&&<>
      <div className="measures">
        <button aria-pressed={!filter} onClick={()=>setFilter("")}>Recent runs<strong>{state==="Connecting"||(!runs.length&&state==="Disconnected")?"—":runs.length}</strong></button>
        <button aria-pressed={filter==="waiting"} onClick={()=>setFilter("waiting")}>Waiting in recent runs<strong>{state==="Connecting"||(!runs.length&&state==="Disconnected")?"—":runs.filter(r=>r.state==="waiting").length}</strong></button>
        <button onClick={()=>go("Capabilities")}>Benchmark capabilities<strong>{Object.keys(catalog.tools).length}</strong></button>
        <button onClick={()=>go("Research")}>Pilot attempts<strong>{pilot.trials.length}</strong></button>
      </div>
      <p>Up to 30 recent local runs. Capability and pilot counts come from recorded research fixtures.</p>
    </>}
    {inspect&&runs.length>0&&<label>Inspect run<select value={selected?.run??id} onChange={e=>{setEvents([]);select({run:e.target.value});}}>
      {selected&&!runs.some(r=>r.run===selected.run)&&<option value={selected.run}>{selected.run}</option>}
      {runs.map(r=><option value={r.run} key={r.run}>{r.case} · {r.strategy} · {r.run.slice(0,8)} · {r.state}</option>)}
    </select></label>}
    {!visible.length&&state==="Connected"&&!events.length&&<p>No matching runs. <button onClick={()=>go("Studio")}>Open Workflow Studio</button></p>}
    {!inspect&&<section className="runIndex" aria-label="Journal results">
      {visible.map(r=><button key={r.run} onClick={()=>go("Inspector",{run:r.run})}>
        <code>{r.case} / {r.run.slice(0,8)}</code><span>{r.strategy} · {r.events} events</span>
        <strong>{r.outcome??r.state}</strong><time>{new Date(r.started).toLocaleString()}</time>
      </button>)}
    </section>}
    {inspect&&active&&<div className="split trace">
      <div className="results">{events.map(r=><button key={r.event.sequence} aria-pressed={active===r}
        onClick={()=>select({run:id,sequence:r.event.sequence})}>
        <code>#{r.event.sequence} · {r.event.step}</code><small>{r.data.status??r.event.kind}</small>
      </button>)}</div>
      <section aria-label="Event detail">
        <div className="label">Event #{active.event.sequence} / {events.length}</div>
        <h2>{active.event.step} · {active.event.kind}</h2>
        <time>{active.event.recorded_at}</time>
        <button onClick={()=>go("Studio",{run:id,sequence:active.event.sequence})}>Locate in Studio</button>
        <p>Plan <code>{active.event.plan_id}</code></p>
        <strong>Recorded payload</strong><pre>{JSON.stringify(active.data,null,2)}</pre>
        <details><summary>Evidence and identity</summary><pre>{JSON.stringify(active.event,null,2)}</pre></details>
      </section>
    </div>}
  </div>;
}

export function Configuration({settings,save}:{settings:Settings;save:(s:Settings)=>void}){
  const [draft,set]=useState(settings);
  const [error,warn]=useState(false);
  return <div className="explore config">
    <div className="label">Browser preferences · local controls</div>
    <h1>Configuration</h1>
    <p>Choose defaults for new Studio runs in this browser. Saved runs retain their recorded settings.</p>
    <form onSubmit={e=>{e.preventDefault();try{localStorage.setItem("hopbraid.defaults",JSON.stringify(draft));save(draft);}catch{warn(true);}}}>
      <label>Planning strategy<select value={draft.strategy} onChange={e=>set({...draft,strategy:e.target.value})}>
        <option value="hybrid">Hybrid</option><option value="complete">Complete</option><option value="incremental">Incremental</option></select></label>
      <label>Resolution<select value={draft.policy} onChange={e=>set({...draft,policy:e.target.value})}>
        <option value="targeted">Targeted acquisition</option><option value="immediate">Immediate clarification</option></select></label>
      <label>Handling<select value={draft.mode} onChange={e=>set({...draft,mode:e.target.value})}>
        <option value="pause">Pause for input</option><option value="proposal">Proposal only</option></select></label>
      <label>Calls per run<input type="number" required min="1" max="12" value={draft.limit||""} onChange={e=>set({...draft,limit:Number(e.target.value)})}/></label>
      <button type="submit">Save and open Studio</button><button type="button" onClick={()=>set(defaults)}>Reset form</button>
    </form>
    {error&&<p role="alert">Browser storage unavailable. Preferences were not saved.</p>}
    <h2>Execution boundary</h2>
    <a className="notices" href="/notices.txt" download>Download runtime dependency notices</a>
    <p>Studio uses deterministic local fixtures. Hosted models and external writes are unavailable here. Provider credentials and network permissions stay under host control.</p>
  </div>;
}
