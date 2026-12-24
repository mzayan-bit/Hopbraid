import { useState } from "react";
import report from "../../research/managed-evidence.json";

export function ManagedEvidence(){
  const [mirror, choose] = useState(false);
  const route = mirror ? report.mirror : report.primary;
  const {project,iid,id,title,revision}=route.citation;
  const end=route.evidence.at(-1)!;
  return <details className="managed">
    <summary>Compare managed reads · recorded synthetic evidence</summary>
    <p>Find the deployment issue title. Three records share this title. Compare the final record digest across two catalogs.</p>
    <div className="studioBar">
      <button aria-pressed={!mirror} onClick={()=>choose(false)}>MCP → Python → OpenAPI</button>
      <button aria-pressed={mirror} onClick={()=>choose(true)}>MCP → Python mirror</button>
    </div>
    <section aria-live="polite">
      <h2>{title} · project {project} #{iid}</h2>
      <p>Global ID {id} · {revision} · {route.evidence.length} reads</p>
      <code>{end.output_digest}</code>
      {route.evidence.map(step=><details key={step.capability}>
        <summary>{step.step} · {step.capability.split("/").at(-1)}</summary>
        <pre>{JSON.stringify(step,null,2)}</pre>
      </details>)}
      <p>Compiled plan · <code>{route.plan_id}</code></p>
    </section>
  </details>;
}
