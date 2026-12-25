import { Configuration, Journal, Palette, screens, loadSettings, type Navigate, type Screen, type Selection } from "./Workspace";
import { useState } from "react";
import { createRoot } from "react-dom/client";
import catalog from "./catalog.generated.json";
import "./style.css";
import { Laboratory } from "./Laboratory";
import { Studio } from "./Studio";
import { Explorer } from "./Explorer";

type Name = keyof typeof catalog;
type Field = {
  type?: string;
  const?: string;
  enum?: string[];
  anyOf?: Field[];
  items?: Field;
  $ref?: string;
};

function describe(field: Field): string {
  if (field.anyOf) return field.anyOf.map(describe).join(" or ");
  if (field.enum) return field.enum.join(" · ");
  if (field.const) return JSON.stringify(field.const);
  if (field.items) return describe(field.items) + "[]";
  return field.$ref?.split("/").at(-1) ?? field.type ?? "unknown";
}

function Catalog() {
  const [view,toggle]=useState<Screen>("Studio");
  const [target,point]=useState<Selection>();
  const [settings,configure]=useState(loadSettings);
  const go:Navigate=(next,selection)=>{
    point(selection);toggle(next);
    window.scrollTo(0,0);
  };
  const [active, select] = useState<Name>("Capability");
  const schema = catalog[active];
  const fields = Object.entries<Field>(schema.properties);
  return (
    <>
      <header>
        <svg width="42" height="32" aria-hidden="true" viewBox="0 0 42 32" fill="none" strokeWidth="3">
          <path d="M1 6H8C20 6 22 26 34 26H41" stroke="currentColor" />
          <path d="M1 26H8C20 26 22 6 34 6H41" stroke="var(--pending)" />
          <circle cx="21" cy="16" r="4" fill="var(--paper)" stroke="var(--active)" />
        </svg>
        <strong>Hopbraid</strong><span> / </span>
        <Palette go={go}/>
        {screens.map(x=><button key={x} aria-pressed={view===x} onClick={()=>go(x)}>{x}</button>)}
      </header>
      {view==="Research"?<Laboratory go={go}/>:
       view==="Studio"?<Studio settings={settings} target={target} go={go}/>:
       view==="Capabilities"||view==="Retrieval"?<Explorer compare={view==="Retrieval"}/>:
       view==="Overview"||view==="Inspector"?<Journal key={view} inspect={view==="Inspector"} go={go} target={target}/>:
       view==="Configuration"?<Configuration settings={settings} save={s=>{configure(s);go("Studio");}}/>:<main>
        <nav aria-label="Record types">
          <div className="label">Python contracts</div>
          {(Object.keys(catalog) as Name[]).map(name =>
            <button key={name} aria-pressed={name === active} onClick={() => select(name)}>
              {name}
            </button>
          )}
        </nav>
        <article key={active}>
          <div className="label">Schema v{schema.properties.schema_version.const}</div>
          <h1>{schema.title}</h1>
          <p>Generated from the Python library at build time. Select a record to inspect its wire format.</p>
          <table>
            <thead><tr><th>Field</th><th>Values</th><th>Presence</th></tr></thead>
            <tbody>{fields.map(([key, field]) =>
              <tr key={key}>
                <th scope="row"><code>{key}</code></th>
                <td>{describe(field)}</td>
                <td>{schema.required.includes(key) ? "Required" : "Optional"}</td>
              </tr>
            )}</tbody>
          </table>
          <details><summary>Full JSON Schema</summary>
            <pre>{JSON.stringify(schema, null, 2)}</pre>
          </details>
        </article>
      </main>}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<Catalog />);
