"use strict";

const $ = id => document.getElementById(id);
const money = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2, minimumFractionDigits: 0 });
const integer = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const currency = n => n === null || n === undefined || n === "" || !Number.isFinite(Number(n)) ? "—" : money.format(Number(n));
const percent = n => n === null || n === undefined ? "—" : (n * 100).toFixed(2) + "%";
const methodNames = { hand_coded: "Hand-coded rules", compiled: "LLM-compiled rules", llm_query: "Direct Gemini", rules: "Hand-coded rules", llm: "Direct Gemini" };
const example = { gross:1200000, age:35, resident:true, hra_received:0, hra_salary:0, rent:0, metro:false, c80:0, nps:0, medical_self:0, medical_parents:0, senior_self:false, senior_parents:false, preventive_self:0, preventive_parents:0, home_interest:0, home_large_cap:false, scope_confirmed:true };
const completeDescription = "Annual gross salary 12 lakh, age 35, resident, salary only, no deductions";
const numFields = ["gross","age","hra_received","hra_salary","rent","c80","nps","medical_self","medical_parents","preventive_self","preventive_parents","home_interest"];
const boolFields = ["resident","metro","senior_self","senior_parents","home_large_cap"];
let inputMode = "structured";
let result = null;
let partial = null;
let benchmark = null;
let options = { gemini_configured:false };
let revision = 0;
let calculating = false;
let benchRunning = false;
let initializedBenchmark = false;

function setHidden(id, hidden) { $(id).hidden = hidden; }
function make(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined && text !== null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

async function api(path, payload) {
  const response = await fetch(path, payload === undefined ? {cache:"no-store"} : {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)
  });
  let value;
  try { value = await response.json(); } catch { throw Error("Unexpected server response."); }
  if (!response.ok) throw Error(value.error || "Request failed (" + response.status + ")");
  return value;
}

function numberValue(id, max = Number.MAX_SAFE_INTEGER) {
  const input = $(id);
  const raw = input.value.trim().replaceAll(",", "");
  if (!/^[0-9]+$/.test(raw) || !Number.isSafeInteger(Number(raw)) || Number(raw) > max) {
    if (input.closest("details")) input.closest("details").open = true;
    input.focus();
    throw Error("Enter a valid non-negative whole number for " + (input.labels?.[0]?.textContent || id).replace(/\si$/, "") + ".");
  }
  return Number(raw);
}
function profileFromFields() {
  const profile = {};
  for (const field of numFields) profile[field] = numberValue(field, field === "age" ? 120 : Number.MAX_SAFE_INTEGER);
  for (const field of boolFields) {
    if (!["true","false"].includes($(field).value)) {
      if ($(field).closest("details")) $(field).closest("details").open = true;
      $(field).focus();
      throw Error("Please confirm " + $(field).labels[0].textContent + ".");
    }
    profile[field] = $(field).value === "true";
  }
  profile.scope_confirmed = $("scope").checked;
  if (!profile.scope_confirmed) throw Error("Confirm salary-only income and claim eligibility.");
  return profile;
}
function fillProfile(profile, isPartial = false) {
  for (const field of numFields) {
    const value = profile[field];
    $(field).value = value === undefined || value === null ? (isPartial ? "" : "0") : field === "age" ? String(value) : integer.format(value);
  }
  for (const field of boolFields) $(field).value = profile[field] === undefined ? (isPartial ? "" : "false") : String(profile[field]);
  $("scope").checked = isPartial ? false : profile.scope_confirmed === true;
  $("deductions").open = isPartial || numFields.slice(2).some(f => Number(profile[f]) > 0);
}
function changeMode(mode) {
  inputMode = mode;
  setHidden("structured-form", mode !== "structured");
  setHidden("plain-form", mode !== "text");
  for (const [id, selected] of [["structured-tab",mode==="structured"],["text-tab",mode==="text"]]) {
    $(id).classList.toggle("selected",selected); $(id).setAttribute("aria-pressed",String(selected));
  }
  toggleEngine();
}
function markChanged() {
  revision++;
  if (result) setHidden("result-stale", false);
  setHidden("form-error", true);
}
function formError(error) { $("form-error").textContent = error; setHidden("form-error",false); }
function needsGemini() {
  return ["llm","all"].includes($("method").value) || (inputMode === "text" && $("extractor").value === "llm");
}
function buttonLabel() {
  if ($("method").value === "llm") return "Ask Gemini to calculate";
  if (inputMode === "text" && $("extractor").value === "llm") return "Extract and review";
  return $("method").value === "all" ? "Compare all three engines" : "Calculate tax";
}
function toggleEngine() {
  const method = $("method").value;
  setHidden("extractor-field", method === "llm");
  setHidden("llm-consent-container", !needsGemini());
  $("engine-help").textContent = ({
    rules: "Python applies hand-written tax rules. Gemini is optional for understanding text.",
    compiled: "A restricted JSON rule configuration runs locally. Check the provenance to see whether Gemini compilation and human review are complete.",
    llm: "Gemini reads the official rule digest and computes both taxes itself. Raw text goes directly to the model.",
    all: "Run all three engines on one confirmed profile and compare their answers, audit and latency."
  })[method];
  $("llm-status").textContent = options.gemini_configured
    ? "Gemini configured · " + (options.gemini_model || "configured model")
    : "Gemini API key is not configured. Set GEMINI_API_KEY locally and restart.";
  if (!calculating) $("calculate").textContent = buttonLabel();
  markChanged();
}
function selectResultState(state) {
  for (const [id, show] of [["result-loading",state==="loading"],["result-empty",state==="empty"],["clarification",state==="clarify"],["results",state==="computed"]]) setHidden(id,!show);
}
function createTableRow(values, final=false) {
  const row = make("tr",null,final?"total":"");
  for (const v of values) row.append(make("td",v));
  return row;
}
function displayAudit(data) {
  const {old,new:current} = data.results;
  const list = [
    ["Gross salary", old.gross,current.gross],
    ["Standard deduction · 16(ia)",old.deductions?.["16(ia)"],current.deductions?.["16(ia)"]]
  ];
  const keys = [...new Set([...Object.keys(old.deductions || {}),...Object.keys(current.deductions || {})])];
  for (const k of keys) {
    if(k==="16(ia)")continue;
    const a=old.deductions?.[k]??0,b=current.deductions?.[k]??0;
    if(Number(a)!==0||Number(b)!==0)list.push([k,a,b]);
  }
  list.push(["Taxable income",old.taxable_income,current.taxable_income],["Base tax",old.base_tax,current.base_tax]);
  const extra = [["Rebate / relief · 87A","87A_rebate_or_relief"],["Surcharge","surcharge"],["Surcharge marginal relief","surcharge_marginal_relief"]];
  for(const [name,key] of extra) if(Number(old[key]) || Number(current[key])) list.push([name,old[key],current[key]]);
  list.push(["Cess", old.cess_4pct,current.cess_4pct], ["Final tax",old.tax,current.tax]);
  $("audit-rows").replaceChildren(...list.map(([name,a,b],i)=>createTableRow([name,currency(a),currency(b)],i===list.length-1)));

  const trace = $("trace-content");
  trace.replaceChildren();
  for (const [name,regime] of [["Old regime",old],["New regime",current]]) {
    trace.append(make("h3",name,"trace-title"));
    trace.append(make("p",(regime.slab_clause||"Slab calculation") + " · Rounding: " + (regime.rounding_clauses||[]).join(", "),"trace-clause"));
    const tableWrap = make("div",null,"table-wrap trace-table");
    const table=make("table"),head=make("thead"),hr=make("tr");
    for(const h of ["Income band","Rate","Tax"]) hr.append(make("th",h));
    head.append(hr);table.append(head);
    const body=make("tbody");
    for(const row of regime.slabs||[]) body.append(createTableRow([
      currency(row.from)+" – "+(row.to===null?"Above":currency(row.to)),row.rate_pct+"%",currency(row.tax)
    ]));
    if(!regime.slabs?.length) body.append(createTableRow(["Slab trace unavailable","—","—"]));
    table.append(body);tableWrap.append(table);trace.append(tableWrap);
    trace.append(make("p","Tax before final rounding: "+currency(regime.tax_before_288B),"trace-clause"));
  }
}
function renderAnswer(data) {
  const a = data.results.old.tax, b = data.results.new.tax;
  const p = data.profile || {gross:data.results.old.gross};
  const best = a < b ? "old" : b < a ? "new" : "tie", low = Math.min(a,b);
  const verified = data.audit_consistent?.old && data.audit_consistent?.new;
  $("answer-title").textContent = best === "tie" ? "Both regimes have the same income tax" :
    (best === "new" ? "New" : "Old") + " regime shows " + currency(low) + " annual income tax";
  $("answer-summary").textContent = "Based on the annual gross salary of " + currency(p.gross) +
    " for FY " + data.fy + ", the old regime shows " + currency(a) + " and the new regime shows " + currency(b) +
    ". " + (a === b ? "There is no tax difference." : "The lower-tax regime shows " + currency(Math.abs(a-b)) + " less income tax.");
  const lines = ["Estimated annual salary after income tax: " + currency(p.gross-low),
    "Estimated monthly salary after income tax: " + currency((p.gross-low)/12),
    "Taxable income: old " + currency(data.results.old.taxable_income) + "; new " + currency(data.results.new.taxable_income)];
  $("answer-details").replaceChildren(...lines.map(x=>make("li", x)));
  $("answer-note").textContent = "After-income-tax figures exclude PF, professional tax and other payroll deductions. " +
    (data.experimental ? (verified ? "Gemini generated the tax; arithmetic passed, but legal accuracy is not independently established." :
      "Gemini generated the tax; its arithmetic audit failed. Do not rely on these figures.") :
      "Calculated by the selected deterministic engine.") +
    (data.compiled_provenance ? " Rule provenance: " + data.compiled_provenance : "");
}
function renderEngineComparison(data, snapshotRevision) {
  setHidden("engine-comparison", !data.comparison);
  if (!data.comparison) return;
  const tbody=$("engine-rows"); tbody.replaceChildren();
  for (const name of ["rules","compiled","llm"]) {
    const item=data.comparison[name];
    if (item.status !== "computed") {
      const row=make("tr"); row.append(make("td",methodNames[name]));
      const msg=make("td","Unavailable: " + item.error); msg.colSpan=5; row.append(msg); tbody.append(row); continue;
    }
    const auditOK=item.audit_consistent?.old && item.audit_consistent?.new;
    const base=data.comparison.rules.results;
    const matches=base.old.tax===item.results.old.tax && base.new.tax===item.results.new.tax;
    const row=createTableRow([methodNames[name],currency(item.results.old.tax),currency(item.results.new.tax),
      item.elapsed_ms+" ms", (auditOK ? "Trace OK" : "Trace failed") + (name==="rules"?"":matches?" · Matches rules":" · Disagrees")]);
    const cell=make("td"),button=make("button",name===data.method?"Selected":"View","text-btn");
    button.type="button"; button.disabled=name===data.method;
    button.addEventListener("click",()=>renderResult({...item,comparison:data.comparison,comparison_mode:true},snapshotRevision));
    cell.append(button);row.append(cell);tbody.append(row);
  }
}
function renderResult(data, snapshotRevision) {
  result = data;
  selectResultState("computed");
  setHidden("result-stale",snapshotRevision === revision);
  const a = data.results.old.tax, b = data.results.new.tax;
  $("old-tax").textContent = currency(a);
  $("new-tax").textContent = currency(b);
  const max = Math.max(a,b,1);
  $("old-bar").style.width = (a/max*100)+"%";
  $("new-bar").style.width = (b/max*100)+"%";
  $("old-card").classList.toggle("best",a<b);
  $("new-card").classList.toggle("best",b<a);
  $("difference-amount").textContent = currency(data.saving);
  $("difference-label").textContent = a===b ? "No difference" : (a<b ? "Difference · Old regime lower" : "Difference · New regime lower");
  const traceOK = data.audit_consistent?.old && data.audit_consistent?.new;
  $("result-meta").textContent = data.fy+" · "+(methodNames[data.method]||data.method)+" · "+(data.elapsed_ms??"—")+" ms";
  const warn = $("result-warning");
  warn.hidden = !data.experimental && traceOK;
  if (data.experimental) {
    const usage = data.model_usage;
    warn.textContent = "Experimental Gemini output. " + (traceOK ? "Arithmetic trace consistent; legal correctness not independently established." : "Arithmetic trace did not pass the consistency check.") + (usage ? " Tokens: "+(usage.input_tokens+usage.output_tokens)+". Estimated cost: "+(usage.estimated_usd===null?"pricing not configured":"$"+usage.estimated_usd.toFixed(6))+"." : "");
  } else if (!traceOK) warn.textContent = "Calculation trace could not be verified.";
  renderAnswer(data);
  renderEngineComparison(data, snapshotRevision);
  displayAudit(data);
}
async function calculate() {
  if(calculating) return;
  setHidden("form-error",true);
  let payload, endpoint="/tax";
  try {
    if(!$("scope").checked) throw Error("Confirm salary-only income and claim eligibility.");
    payload={fy:$("fy").value,method:$("method").value,scope_confirmed:true};
    if(inputMode==="structured") payload.profile=profileFromFields();
    else {
      const text=$("description").value.trim();
      if(!text)throw Error("Enter a financial description.");
      payload.text=text;
      if(payload.method!=="llm" && $("extractor").value==="llm") endpoint="/api/extract";
    }
    if(needsGemini()){
      if(!options.gemini_configured)throw Error("Gemini needs a server-side API key. See the setup instructions.");
      if(!$("llm-consent").checked)throw Error("Confirm consent before sending information to Gemini.");
      payload.allow_llm=true;
    }
  } catch(error) {formError(error.message);return;}
  const snapshot=revision;
  calculating=true; $("calculate").disabled=true; $("calculate").textContent="Working…";
  result=null; setHidden("result-stale",true); selectResultState("loading");
  $("result-loading").querySelector("p").textContent = endpoint==="/api/extract" ? "Gemini is understanding your description…" :
    payload.method==="llm" ? "Gemini is reading the rules and calculating both taxes…" :
    payload.method==="all" ? "Running the three engines independently…" : "Calculating tax…";
  try {
    const data=await api(endpoint,payload);
    if(["clarify","confirm"].includes(data.status)){
      if(snapshot!==revision){selectResultState("empty");return;}
      partial=data.profile||data.partial||{};
      $("review-intro").textContent=data.instruction||"I need a few details before calculating your tax.";
      const items=[...(data.questions||[]),...(data.assumptions||[])];
      for(const [key, item] of Object.entries(data.proposed||{})){
        const isMoney=numFields.includes(key)&&key!=="age";
        items.push(key.replaceAll("_"," ")+": "+(isMoney?currency(item.value):String(item.value))+" (you wrote: “"+item.evidence+"”)");
      }
      if(!items.length)items.push("Review the proposed profile and confirm eligibility.");
      $("questions").replaceChildren(...items.map(q=>make("li",q)));
      selectResultState("clarify");
    } else if(data.status==="computed") renderResult(data,snapshot);
    else throw Error("Unexpected response from tax engine.");
  }catch(error){formError(error.message);selectResultState("empty");}
  finally{calculating=false;$("calculate").disabled=false;$("calculate").textContent=buttonLabel();}
}
function downloadJSON(data,filename){
  if(!data)return;
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  const a=make("a");a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),500);
}
function renderBenchmark(data, label) {
  benchmark=data;
  const results=data.results;
  $("suite-count").textContent=integer.format(results.hand_coded["2024-25"].cases);
  $("parser-count").textContent=data.parser.status_correct+"/"+data.parser.cases;
  $("official-count").textContent=data.official_calculator.checked+"/"+data.official_calculator.planned;
  $("official-note").textContent=data.official_calculator.checked ? data.official_calculator.matched+" matched official calculator" : "Pending manual cross-checks";
  const body=$("bench-rows");body.replaceChildren();
  for(const [method,years] of Object.entries(results)){
    if(!years){const row=createTableRow([methodNames[method]||method,"—","Not run","—","—","—","—"]); row.className="pending";body.append(row);continue;}
    for(const [fy,r] of Object.entries(years)){
      const cost=r.api_usd_per_1000_calls===null?"Not priced":"$"+Number(r.api_usd_per_1000_calls).toFixed(6);
      body.append(createTableRow([methodNames[method]||method,fy,r.exact+"/"+r.attempted+(r.planned!==r.attempted?" (partial)":""),percent(r.accuracy),r.p95_ms===null?"—":r.p95_ms.toFixed(3)+" ms",r.deterministic_10?"10/10":"Not consistent",cost]));
    }
  }
  const stale=$("stale-rows");stale.replaceChildren();
  for(const [method,x] of Object.entries(data.stale_law_control)){
    const row=make("div",null,"stale-item"),track=make("div",null,"bar-track"),bar=make("div",null,"bar");
    track.append(bar);bar.style.width=100*x.silent_wrong_if_stale_new_regime/x.cases+"%";
    row.append(make("span",methodNames[method]||method),track,make("span",x.silent_wrong_if_stale_new_regime+"/"+x.cases+" wrong"));
    stale.append(row);
  }
  setHidden("benchmark-content",false);
  $("benchmark-status").textContent=label;
}
async function loadBenchmark(fresh=false){
  if(benchRunning)return;
  benchRunning=true;
  $("run-benchmark").disabled=true;
  $("run-benchmark").textContent=fresh?"Running benchmark…":"Run offline benchmark";
  $("benchmark-status").textContent=fresh?"Running both deterministic engines and parser fixtures…":"Loading saved benchmark…";
  try{renderBenchmark(await api(fresh?"/api/benchmark/run":"/api/benchmark",fresh?{}:undefined),fresh?"Fresh offline benchmark completed. Live LLM measurements are not run in offline mode.":"Saved benchmark results from the repository.");}
  catch(error){$("benchmark-status").textContent=error.message;}
  finally{benchRunning=false;$("run-benchmark").disabled=false;$("run-benchmark").textContent="Run offline benchmark";}
}
function showPage(page) {
  const name=page==="benchmark"?"benchmark":"calculator";
  setHidden("calculator-page",name!=="calculator");setHidden("benchmark-page",name!=="benchmark");
  document.querySelectorAll("[data-page]").forEach(b=>{const active=b.dataset.page===name;b.classList.toggle("active",active);if(active)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");});
  if(name==="benchmark"&&!initializedBenchmark){initializedBenchmark=true;void loadBenchmark();}
}
async function runScenario(){
  const button=$("run-scenario"),target=$("scenario-result");
  target.replaceChildren();
  try{
    if(inputMode!=="structured")throw Error("Switch to the Calculator structured form and confirm the profile before running a scenario.");
    const profile=profileFromFields();
    const payload={fy:$("scenario-fy").value,standard:numberValue("scenario-standard",10000000),profile};
    button.disabled=true;button.textContent="Comparing…";
    const r=await api("/api/scenario",payload);
    const grid=make("div",null,"scenario-output");
    for(const [label,amount] of [["Original new-regime tax",r.baseline.tax],["Hypothetical new-regime tax",r.scenario.tax],["Tax reduction / increase (−)",r.difference]]){
      const item=make("div");item.append(make("span",label,"muted small"),make("strong",currency(amount)));grid.append(item);
    }
    target.append(grid,make("p","Standard deduction: "+currency(r.standard_before)+" → "+currency(r.standard_after)+". This is an interview simulation only; no policy file was modified.","notice"));
  }catch(error){target.append(make("p",error.message,"error-message"));}
  finally{button.disabled=false;button.textContent="Compare change";}
}

$("tax-form").addEventListener("submit",e=>{e.preventDefault();void calculate();});
$("structured-tab").addEventListener("click",()=>changeMode("structured"));
$("text-tab").addEventListener("click",()=>changeMode("text"));
$("load-example").addEventListener("click",()=>{fillProfile(example);$("description").value=completeDescription;markChanged();});
$("complete-example").addEventListener("click",()=>{$("description").value=completeDescription;markChanged();});
$("incomplete-example").addEventListener("click",()=>{$("description").value="My salary is 12 lakh";markChanged();});
$("review-partial").addEventListener("click",()=>{fillProfile(partial||{},true);changeMode("structured");setHidden("result-stale",false);});
$("method").addEventListener("change",toggleEngine);
$("extractor").addEventListener("change",toggleEngine);
$("fy").addEventListener("change",markChanged);
$("tax-form").addEventListener("input",markChanged);
document.querySelectorAll("[data-number]").forEach(input=>input.addEventListener("blur",()=>{const s=input.value.replaceAll(",","").trim();if(/^\d+$/.test(s)&&Number.isSafeInteger(Number(s)))input.value=integer.format(Number(s));}));
$("download-result").addEventListener("click",()=>downloadJSON(result,"tax-calculation.json"));
$("download-benchmark").addEventListener("click",()=>downloadJSON(benchmark,"a-benchmark.json"));
$("run-benchmark").addEventListener("click",()=>void loadBenchmark(true));
$("run-scenario").addEventListener("click",()=>void runScenario());
document.querySelectorAll("[data-page]").forEach(button=>button.addEventListener("click",()=>{location.hash=button.dataset.page;showPage(button.dataset.page);}));
window.addEventListener("hashchange",()=>showPage(location.hash.slice(1)));
async function initialize(){
  fillProfile(example);
  $("description").value=completeDescription;
  showPage(location.hash.slice(1));
  try{
    options=await api("/api/options");
    $("connection").querySelector("span:last-child").textContent=options.gemini_configured?"Gemini ready":"Local mode";
    for(const id of ["fy","scenario-fy"]){
      const el=$(id),chosen=el.value;
      el.replaceChildren(...options.years.map(y=>{const o=make("option","FY "+y.replace("-","–"));o.value=y;return o;}));el.value=chosen;
    }
    toggleEngine();
    await calculate();
  }catch(error){
    $("connection").classList.add("offline");
    $("connection").querySelector("span:last-child").textContent="Server offline";
    formError(error.message);selectResultState("empty");
  }
}
void initialize();
