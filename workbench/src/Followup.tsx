import {useState} from "react";

type Review={
  request:string;operation:string;target:string;arguments:Record<string,string|number>;
  effect:string;reason:string;expires:string;remaining:number;state:string;
  decision:[string,string,string]|null;history:unknown[];
};

export function Followup({run}:{run:string}){
  const [item,set]=useState<Review>();
  const [busy,lock]=useState(false);
  const [error,warn]=useState("");
  async function act(action:string){
    lock(true);warn("");
    try{
      const response=await fetch("/api/followup",{
        method:"POST",headers:{"Content-Type":"application/json","X-Hopbraid":"studio"},
        body:JSON.stringify({run,action,key:item?.request??null})
      });
      if(!response.ok){
        warn(response.status===409?response.statusText:"Action unavailable. Refresh the request before continuing.");
        return;
      }
      set(await response.json());
    }catch{warn("Outcome unknown. Refresh the request and check for a receipt.");}
    finally{lock(false);}
  }
  const state=item?.state;
  const control=(label:string,action:string)=><button disabled={busy} onClick={()=>act(action)}>{label}</button>;
  return <section className="followup" aria-label="Local follow-up">
    {control(item?"Refresh request":"Prepare or inspect local follow-up","prepare")}
    {error && <p role="alert">{error}</p>}
    {item && <>
      <h2 aria-live="polite">Local follow-up · {state}</h2>
      <p>{item.effect} {item.reason}</p>
      <strong>{item.operation} · {item.target}</strong>
      <pre>{JSON.stringify(item.arguments,null,2)}</pre>
      <p>Expires {new Date(item.expires).toLocaleString()} · {item.remaining} calls remaining</p>
      <div className="studioBar">
        {state==="waiting" && <>{control("Approve","approved")}{control("Reject","rejected")}</>}
        {state==="approved" && control("Execute local follow-up","dispatch")}
        {(state==="approved"||state==="waiting") && control("Cancel request","cancel")}
        {["dispatching","review","cancel_requested","reconciling"].includes(item.state) && control("Check receipt","reconcile")}
      </div>
      <details><summary>Decision and receipt history</summary>
        <pre>{JSON.stringify({request:item.request,decision:item.decision,events:item.history},null,2)}</pre>
      </details>
    </>}
  </section>;
}
