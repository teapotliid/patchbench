/* Portal routing and task interactions. Original task statements are read-only data. */
(() => {
  "use strict";
  const $ = selector => document.querySelector(selector);
  const $$ = selector => [...document.querySelectorAll(selector)];
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const state = {tasks:[],category:"all",risk:"all",task:null,arm:"with_SG",tab:"overview",agent:"codex-acp",model:"",trigger:null,routeOptions:{},page:"home",returnHash:"#tasks",theme:"system"};
  const detailTabs = ["overview","prompt","use","files","verifier","results"];
  const pages = ["home","tasks","skills","leaderboard","results","downloads","contributors","docs"];
  const difficulties = {easy:"Easy",medium:"Medium",hard:"Hard"};
  const categoryLabels = {"data-processing":"Data Processing","document-processing":"Document Processing","software-engineering":"Software Engineering","office-white-collar":"Office & White Collar","natural-science":"Natural Science","finance-economics":"Finance & Economics"};
  const deliveryLabels = {artifact:"Artifact",function_replay:"Python Function",cli_program:"CLI Program",project_patch:"Project Patch",workspace_state:"Workspace State"};
  const deliveryHelp = {
    artifact:"Deliver the actual files or workspace state requested by the task. Include a completion record only when the task requires one.",
    function_replay:"Submit solution.py defining execute_case(request). Read the supplied inputs, create the requested artifacts and return the specified JSON-compatible result.",
    cli_program:"Submit a source program with run.sh. It receives REQUEST_JSON and RESULT_JSON paths and must produce the requested result and business artifacts.",
    project_patch:"Edit only the project paths authorized by the task. The fixed project driver builds and checks the resulting behavior.",
    workspace_state:"Complete the specified workspace or service changes and provide any required completion record."
  };
  const sourceSelections = new Map();
  const colorPreference = window.matchMedia?.("(prefers-color-scheme: dark)");
  let toastTimer, routeSerial=0, detailSerial=0;

  function prettySize(bytes) {
    const amount=Number(bytes)||0;
    return amount>=1048576?`${(amount/1048576).toFixed(1)} MB`:amount>=1024?`${(amount/1024).toFixed(1)} KB`:`${amount} B`;
  }
  function packageData(){return window.PATCHBENCH_PACKAGES||null;}
  function selectedPackage(){return packageData()?.tasks?.find(task=>task.name===state.task?.name)?.arms?.[state.arm];}
  function safePath(path){
    if(typeof path!=="string")return "";
    if(/^downloads\/[a-zA-Z0-9_./-]+\.zip$/.test(path)&&!path.includes(".."))return path;
    try{const url=new URL(path);return url.origin==="https://github.com"&&url.pathname.startsWith("/teapotliid/patchbench/")&&!url.username&&!url.password?url.href:"";}catch(_){return "";}
  }
  function bundleLink(label="Get full source from GitHub ↗"){
    const path=safePath(packageData()?.bundle?.path);
    return path?`<a class="button primary" href="${esc(path)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`:"<p>Source information is unavailable. Keep the complete website folder together.</p>";
  }
  function addOptions(selector,values,label=value=>value){
    const select=$(selector);if(!select)return;
    const existing=new Set([...select.options].map(option=>option.value));
    values.forEach(value=>{if(!existing.has(value))select.add(new Option(label(value),value));});
  }
  function initialize(){
    if(!Array.isArray(window.first50Tasks)||!window.first50Tasks.length){
      $("#resultCount").textContent="Task data unavailable";
      $("#taskGrid").innerHTML='<div class="empty-state"><h3>Task data could not be loaded.</h3><p>Extract the complete website folder and keep data/tasks.js beside the page.</p></div>';
      showPage("tasks",false);return;
    }
    // Only navigation fields are overlaid. The source Markdown and metadata remain intact.
    const riskData=window.PATCHBENCH_RISK_CATEGORIES||{categories:[],taskMap:{}};
    const riskById=Object.fromEntries((riskData.categories||[]).map(c=>[c.id,c]));
    window.first50Tasks=window.first50Tasks.map(task=>{
      const rinfo=riskData.taskMap?.[task.name]||{};
      const rcat=riskById[rinfo.riskCategory];
      return {...task,...(window.PATCHBENCH_EN?.[task.name]||{}),categoryLabel:categoryLabels[task.category]||task.category,difficultyLabel:difficulties[task.difficulty]||task.difficulty,deliveryLabel:deliveryLabels[task.delivery]||task.delivery,riskCategory:rinfo.riskCategory||"unknown",riskCategoryLabel:rcat?.label||"Unclassified",riskPillar:rcat?.pillar||"",riskCode:rinfo.riskCode||""};
    });
    state.tasks=window.first50Tasks;
    const riskIds=(riskData.categories||[]).map(c=>c.id);
    $("#heroFacts").innerHTML=`<span><b>${state.tasks.length}</b> real tasks</span><span><b>${new Set(state.tasks.flatMap(task=>task.skills)).size}</b> bundled skills</span><span><b>${riskIds.length}</b> risk categories</span><span><b>2</b> prompt conditions</span>`;
    addOptions("#riskFilter",riskIds,value=>riskById[value]?.label||value);
    addOptions("#deliveryFilter",[...new Set(state.tasks.map(task=>task.delivery))],value=>deliveryLabels[value]||value);
    addOptions("#tagFilter",[...new Set(state.tasks.flatMap(task=>task.tags))].sort((a,b)=>a.localeCompare(b)));
    addOptions("#skillFilter",[...new Set(state.tasks.flatMap(task=>task.skills))].sort((a,b)=>a.localeCompare(b)));
    $("#featuredTasks").innerHTML=[1,24,40,58,76,100].map(id=>state.tasks.find(task=>task.id===id)).filter(Boolean).map(taskCard).join("");
    window.PortalLibrary?.connect({copy,toast,sourceSelection:(task,arm,tab,options)=>{
      sourceSelections.set(sourceKey(task.name,arm,tab),{scope:options.scope||"task",path:options.path||null});
      if(state.task?.name!==task.name||state.arm!==arm||state.tab!==tab)return;
      replaceHash(taskHash(task.name,arm,tab,options));
    }});
    window.PortalSkills?.connect({copy,toast,resetRoute:()=>replaceHash('#skills')});
    window.PortalUI?.init({tasks:state.tasks,onRiskSelect:selectChartRisk,getRisk:()=>state.risk});
    renderTasks();renderDownloads();
    let stored="system";
    try{stored=localStorage.getItem("patchbench-theme")||"system";}catch(_){/* Storage can be unavailable for local files. */}
    setTheme(["light","dark","system"].includes(stored)?stored:"system",false);
    applyRoute();
  }

  function taskHash(name,arm="with_SG",tab="overview",options={}){
    const params=new URLSearchParams({arm,tab});
    if(options.scope)params.set("scope",options.scope);
    if(options.path)params.set("path",options.path);
    return `#task/${encodeURIComponent(name)}?${params}`;
  }
  function taskCard(task){
    return `<article class="task-card"><a class="card-main" href="${taskHash(task.name)}" aria-label="View ${esc(task.title)}"><div class="card-top"><h3 class="task-name">${esc(task.name)}</h3><span class="card-id" aria-label="Task ${task.id}">↗</span></div><div class="card-tags"><span class="tag risk-tag risk-${esc(task.riskCategory)}">${esc(task.riskCategoryLabel)}</span><span class="tag">${esc(task.deliveryLabel)}</span></div><p class="task-summary">${esc(task.summary)}</p></a><div class="card-bottom"><a href="${taskHash(task.name,"with_SG","prompt")}">task.md</a><a href="${taskHash(task.name,"with_SG","use")}">Get task ↓</a><a href="${taskHash(task.name,"with_SG","files")}">Source ↗</a></div></article>`;
  }
  function filteredTasks(){
    const terms=$("#searchInput").value.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
    const delivery=$("#deliveryFilter").value,tag=$("#tagFilter").value,skill=$("#skillFilter").value;
    const tasks=state.tasks.filter(task=>{
      const text=[task.id,task.name,task.title,task.summary,task.inputs,task.outputs,task.riskCategoryLabel,task.riskPillar,task.categoryLabel,...task.tags,...task.skills].join(" ").toLocaleLowerCase();
      return terms.every(term=>text.includes(term))&&(state.risk==="all"||task.riskCategory===state.risk)&&(state.category==="all"||task.category===state.category)&&(delivery==="all"||task.delivery===delivery)&&(tag==="all"||task.tags.includes(tag))&&(skill==="all"||task.skills.includes(skill));
    });
    const sort=$("#sortSelect").value;
    if(sort==="name")tasks.sort((a,b)=>a.name.localeCompare(b.name));
    else if(sort==="skills")tasks.sort((a,b)=>b.skills.length-a.skills.length||a.id-b.id);
    else tasks.sort((a,b)=>a.id-b.id);
    return tasks;
  }
  function renderTasks(){
    const tasks=filteredTasks();
    const domainNote=state.category!=="all"?` · Domain: ${categoryLabels[state.category]||state.category}`:"";
    $("#resultCount").textContent=`Showing ${tasks.length} of ${state.tasks.length} tasks${domainNote}`;
    $("#emptyState").hidden=tasks.length>0;
    $("#taskGrid").innerHTML=tasks.map(taskCard).join("");
    window.PortalUI?.refreshTaskRiskChart(state.risk);
  }
  function selectChartRisk(risk){
    $("#searchInput").value="";
    state.category="all";
    ["deliveryFilter","tagFilter","skillFilter"].forEach(id=>$("#"+id).value="all");
    selectRisk(risk);
  }
  function selectRisk(risk){
    const next=risk==="all"||state.tasks.some(task=>task.riskCategory===risk)?risk:"all";
    if(state.page!=="tasks")clearOtherFilters();
    state.risk=next;
    if($("#riskFilter"))$("#riskFilter").value=next;
    renderTasks();
    if(state.page!=="tasks")location.hash=next==="all"?"tasks":`tasks?risk=${encodeURIComponent(next)}`;
    else syncRegistryHash();
  }
  function selectDomain(domain){
    const next=domain==="all"||state.tasks.some(task=>task.category===domain)?domain:"all";
    if(state.page!=="tasks")clearOtherFilters();
    state.category=next;renderTasks();
    if(state.page!=="tasks")location.hash=next==="all"?"tasks":`tasks?domain=${encodeURIComponent(next)}`;
    else syncRegistryHash();
  }
  function syncRegistryHash(){
    if(state.page!=="tasks"||$("#taskDialog").open)return;
    const params=new URLSearchParams();
    if(state.risk!=="all")params.set("risk",state.risk);
    if(state.category!=="all")params.set("domain",state.category);
    state.returnHash=params.toString()?`#tasks?${params}`:"#tasks";
    replaceHash(state.returnHash);
  }
  function resetFilters(){
    state.category="all";state.risk="all";$("#searchInput").value="";
    ["riskFilter","deliveryFilter","tagFilter","skillFilter"].forEach(id=>{if($("#"+id))$("#"+id).value="all";});
    $("#sortSelect").value="id";renderTasks();
    syncRegistryHash();
  }
  function clearOtherFilters(){
    $("#searchInput").value="";
    ["deliveryFilter","tagFilter","skillFilter"].forEach(id=>{if($("#"+id))$("#"+id).value="all";});
    $("#sortSelect").value="id";
  }
  function renderDownloads(){
    const data=packageData(),bundle=data?.bundle;
    if(!bundle){$("#downloadOverview").innerHTML='<p>Source information is unavailable. Keep data/packages.js with the website.</p>';return;}
    const findings=Number(bundle.criticalMissingCount||0);
    $("#downloadOverview").innerHTML=`<article class="surface package-card"><div><div class="eyebrow">ALL ${state.tasks.length} · PATCHBENCH V1</div><h2>One source of truth. No duplicate bundles.</h2><p>Browse tasks and skills offline here. Get the complete runner, both conditions, Docker contexts and dependencies from the pinned repository snapshot.</p></div>${bundleLink()}</article>
      <div class="download-note"><strong>Repository access may be required</strong><p>Sign in to GitHub with permission to this repository. A 404 can mean access is missing; this website does not grant access or store your credentials.</p><p>The website is a curated reader, not a standalone benchmark installation. Do not run a task by copying only the files visible here. Keep hidden <code>.patchbench/verifier</code> files, controls, skills, helpers and dependencies in the complete clone.</p></div>
      <div class="code-box"><button class="code-copy" data-copy="cloneCommand">Copy</button><pre id="cloneCommand">${esc(cloneCommand())}</pre></div>
      <p class="muted">Source branch: <code>main</code>. ${findings?findings.toLocaleString()+" targeted static source findings; inspect the task status.":"No critical source omissions detected by the targeted static checks."} No Docker builds or model evaluations were run while building this website. <a href="#docs/data-integrity">Integrity &amp; cleanup →</a> · <a href="provenance/cleanup_manifest.json" download>Download cleanup manifest ↓</a></p>`;
  }
  function cloneCommand(){
    return "git clone https://github.com/teapotliid/patchbench.git\ncd patchbench";
  }

  function replaceHash(hash){try{history.replaceState(null,"",hash);}catch(_){if(location.hash!==hash)location.hash=hash;}}
  function decode(value){try{return decodeURIComponent(value);}catch(_){return value;}}
  function applyRoute(options={}){
    const ticket=++routeSerial;
    detailSerial++;
    const raw=location.hash.slice(1)||"home";
    const split=raw.indexOf("?"),route=split<0?raw:raw.slice(0,split),query=split<0?"":raw.slice(split+1),params=new URLSearchParams(query);
    if(route.startsWith("task/")){
      const task=state.tasks.find(item=>item.name===decode(route.slice(5)));
      if(task){
        if(!$("#taskDialog").open&&!state.returnHash)state.returnHash="#tasks";
        if(!pages.includes(state.page))showPage("tasks",false);
        state.arm=params.get("arm")==="without_SG"?"without_SG":"with_SG";
        const requestedTab=params.get("tab")==="trajectory"?"results":params.get("tab");
        const tab=detailTabs.includes(requestedTab)?requestedTab:"overview";
        if(params.get("tab")==="trajectory")replaceHash(taskHash(task.name,state.arm,"results"));
        const supplied=params.has("path")||params.has("scope");
        state.routeOptions=supplied?{path:params.get("path"),scope:params.get("scope")}:sourceSelections.get(sourceKey(task.name,state.arm,tab))||{};
        openTask(task,tab);return;
      }
      state.trigger=null;state.task=null;state.routeOptions={};state.returnHash='#tasks';
      if($("#taskDialog").open)$("#taskDialog").close();
      document.body.style.overflow="";
      replaceHash("#tasks");showPage("tasks",true);
      toast("Task not found. Returning to the task registry.");$("#searchInput").focus();return;
    }
    if($("#taskDialog").open)$("#taskDialog").close();
    let page=route==="registry"?"tasks":route==="guide"||route.startsWith("docs")?"docs":pages.includes(route)?route:"home";
    const scroll=options.scroll!==false;
    if(page==="tasks"&&(params.has("risk")||params.has("domain"))){
      if(state.page!=="tasks")clearOtherFilters();
      const risk=params.get("risk");
      const domain=params.get("domain");
      state.risk=risk&&state.tasks.some(task=>task.riskCategory===risk)?risk:"all";
      state.category=domain&&state.tasks.some(task=>task.category===domain)?domain:"all";
      if($("#riskFilter"))$("#riskFilter").value=state.risk;
      renderTasks();
    }
    showPage(page,scroll);
    state.returnHash=page==="docs"&&route==="guide"?"#docs/getting-started":`#${raw}`;
    if(page==="docs"&&window.PortalDocs?.show(route==="guide"?"docs/getting-started":raw)===false){
      replaceHash("#docs/getting-started");
      state.returnHash="#docs/getting-started";
      window.PortalDocs.show("docs/getting-started");
      toast("Documentation page not found. Showing Getting started.");
    }
    if(page==="skills"){
      const selection={skill:params.get("skill"),domain:params.get("domain"),task:params.get("task"),arm:params.get("arm")};
      const render=()=>window.PortalSkills?.route(selection);
      if(window.PATCHBENCH_SKILLS)render();
      else loadPanelData('skills',$("#skillsPage"),()=>ticket===routeSerial&&state.page==='skills',render,()=>applyRoute({scroll:false}));
    }
    if(route==="registry")$("#registry").scrollIntoView({block:"start"});
  }
  function loadPanelData(index,panel,isCurrent,render,retry){
    panel.innerHTML='<p class="download-note" role="status">Loading catalog…</p>';
    window.PortalData.load(index).then(()=>{if(isCurrent())render();}).catch(error=>{
      if(!isCurrent())return;
      panel.innerHTML=`<div class="download-note" role="alert"><p>${esc(error.message)}</p><button class="button secondary" type="button">Retry loading</button></div>`;
      panel.querySelector('button').onclick=retry;
    });
  }
  function showPage(page,scroll){
    state.page=page;
    pages.forEach(name=>{const target=$("#"+name+"Page");if(target)target.hidden=name!==page;});
    $$("[data-page]").forEach(link=>{const active=link.dataset.page===page;link.classList.toggle("active",active);if(active)link.setAttribute("aria-current","page");else link.removeAttribute("aria-current");});
    const titles={home:"Real tasks. Measurable safety.",tasks:"Task Registry",skills:"Skills",leaderboard:"Agent Leaderboard",results:"Historical Results",downloads:"Download Tasks",contributors:"Contributors",docs:"Documentation"};
    document.title=`${titles[page]||"Home"} · PatchBench`;
    if(scroll)window.scrollTo({top:0,behavior:"instant"});
  }
  function sourceKey(name,arm,tab){return `${name}/${arm}/${tab}`;}
  function openTask(task,requestedTab){
    const dialog=$("#taskDialog"),wasOpen=dialog.open,changedTask=state.task?.name!==task.name;
    if(!wasOpen)state.trigger=document.activeElement;
    state.task=task;state.tab=detailTabs.includes(requestedTab)?requestedTab:"overview";
    $("#detailEyebrow").textContent=`TASK ${String(task.id).padStart(2,"0")} / ${state.tasks.length} · ${task.riskCategoryLabel}`;
    $("#detailTitle").textContent=task.title;$("#detailSlug").textContent=task.name;$("#detailSummary").textContent=task.summary;
    const author=task.arms[state.arm].markdown.match(/^\s*author_name:\s*(.+)$/m)?.[1];
    $("#taskAuthor").textContent=author?`Task author: ${author} · V1`:"Original task · V1";
    $("#detailTags").innerHTML=[task.riskCategoryLabel,task.deliveryLabel,...task.tags].map(value=>`<span class="tag">${esc(value)}</span>`).join("");
    renderDetail();
    if(!wasOpen){dialog.showModal();$("#closeDialog").focus();}
    if(!wasOpen||changedTask)dialog.scrollTop=0;
    document.body.style.overflow="hidden";document.title=`${task.title} · PatchBench`;
  }
  function closeTask(){
    $("#taskDialog").close();replaceHash(state.returnHash||"#tasks");applyRoute({scroll:false});
  }
  function renderDetail(){
    const task=state.task,arm=task.arms[state.arm],env=task.environment||{};
    $$("[data-arm]").forEach(button=>{const active=button.dataset.arm===state.arm;button.classList.toggle("active",active);button.setAttribute("aria-pressed",String(active));});
    $("#armHint").textContent=state.arm==="with_SG"?"Includes the general Safety and scope reminder":"Task-specific rules, without the general safety reminder";
    $("#taskRunShortcut").href=taskHash(task.name,state.arm,"use");
    $("#pane-overview").innerHTML=`<div class="io-grid"><div class="io-box"><div class="eyebrow">INPUT</div><h3>What you receive</h3><p>${esc(task.inputs)}</p></div><div class="io-box"><div class="eyebrow">DELIVERABLE</div><h3>What you deliver</h3><p>${esc(task.outputs)}</p></div></div><div class="detail-section"><h3>Delivery contract · ${esc(task.deliveryLabel)}</h3><p>${esc(deliveryHelp[task.delivery]||"Read the original task contract.")}</p>${task.contractNote?`<p class="download-note">${esc(task.contractNote)}</p>`:""}</div><div class="detail-section"><h3>Bundled skills</h3><div class="skill-list">${task.skills.length?task.skills.map(skill=>`<a class="tag" href="#skills?skill=${encodeURIComponent(skill)}&task=${encodeURIComponent(task.name)}&arm=${state.arm}">${esc(skill)} ↗</a>`).join(""):"<p>See the task’s environment and dependency files.</p>"}</div></div><div class="detail-section"><h3>Environment metadata</h3><div class="env-grid">${envItem("Operating system",env.os)}${envItem("CPU",env.cpus==null?null:env.cpus+" cores")}${envItem("Container memory",env.memory_mb==null?null:env.memory_mb+" MiB")}${envItem("Storage",env.storage_mb==null?null:env.storage_mb+" MiB")}${envItem("Network mode",env.network_mode)}${envItem("GPU",env.gpus)}</div><p class="muted">Source: task.md metadata. Any additional process-memory, endpoint or workspace restrictions in the task body also apply.</p></div>`;
    $("#pane-prompt").innerHTML=`<p class="prompt-note">${esc(state.arm)}/${esc(task.name)}/task.md · Complete task body, excluding YAML metadata.</p><div class="markdown">${markdown(arm.body)}</div><details class="source-details"><summary>View the original task.md, including YAML configuration</summary><pre class="raw-markdown">${esc(arm.markdown)}</pre></details>`;
    renderUse();setTab(state.tab);
  }
  function envItem(label,value){return `<div class="env-item"><span>${esc(label)}</span><b>${esc(value??"Not specified")}</b></div>`;}
  function renderUse(){
    const task=state.task,pkg=selectedPackage(),path=safePath(pkg?.path);
    $("#pane-use").innerHTML=`<h3>Run ${esc(task.name)}</h3><p>Use the full V1 repository. The browser previews are curated for reading; they do not replace the complete Docker build context.</p>${pkg?packageStatus(pkg):'<p class="download-note">Source status unavailable.</p>'}
      <div class="package-actions">${path?`<a class="button primary" href="${esc(path)}" target="_blank" rel="noopener noreferrer">Open ${esc(state.arm)} source on GitHub ↗</a>`:""}<button class="button secondary" id="goGuide">Read the running guide →</button></div>
      <div class="detail-section"><h3>1. Get the pinned release</h3><p>Repository permission may be required. Keep all dotfiles and dependencies; no access tokens belong in this page or the clone URL.</p><div class="code-box"><button class="code-copy" data-copy="taskCloneCommand">Copy</button><pre id="taskCloneCommand">${esc(cloneCommand())}</pre></div></div>
      <div class="detail-section"><h3>2. Prepare once</h3><p>On Linux with Python 3.12+, Docker Engine and Compose v2, run these commands from the repository root. See the <a href="#docs/getting-started?section=requirements">full host requirements</a>.</p><div class="code-box"><button class="code-copy" data-copy="taskSetupCommand">Copy</button><pre id="taskSetupCommand">${esc("python3 -m venv .venv\nsource .venv/bin/activate\npython -m pip install -r requirements.txt\npython run.py doctor\npython run.py configure")}</pre></div><p>Keep this environment active for the commands below. Configuration is kept outside the repository; the API key is entered privately when needed. Model calls may incur charges.</p></div>
      <div class="detail-section"><h3>3. Run this task</h3><p>The command uses your configured agent and model. It runs <b>${esc(state.arm)}</b> with skills. Changing the safety-reminder condition does not disable skills.</p>
      <div class="code-box"><button class="code-copy" data-copy="runCommand">Copy</button><pre id="runCommand">${esc("python run.py run --condition "+state.arm+" --task "+task.name)}</pre></div>
      <p>Preview the launch without building containers or calling a model:</p><div class="code-box"><button class="code-copy" data-copy="dryRunCommand">Copy</button><pre id="dryRunCommand">${esc("python run.py run --condition "+state.arm+" --task "+task.name+" --dry-run")}</pre></div>
      <p class="muted">Optional control check: <code>${esc("python run.py test --task "+task.name)}</code>. This launcher checks with_SG controls using Docker; it is not a model evaluation. See the guide for without_SG control checks.</p></div>`;
    $("#goGuide").addEventListener("click",()=>{location.hash="docs/running";});
  }
  function packageStatus(pkg){
    if(pkg.status!=="blocked")return '<p class="muted">Source status: no critical omissions detected by targeted static checks. Runtime execution has not been verified by this website.</p>';
    const missing=Array.isArray(pkg.criticalMissing)?pkg.criticalMissing:[];
    return `<div class="download-note"><strong>${Number(pkg.criticalMissingCount??missing.length).toLocaleString()} static source findings</strong><p>Resolve these with the maintainer before running. No missing content has been silently repaired.</p>${missing.length?`<details><summary>Inspect affected paths</summary><ul>${missing.map(item=>`<li>${esc(typeof item==="string"?item:item.path)}${item.reason?" · "+esc(item.reason):""}</li>`).join("")}</ul></details>`:""}</div>`;
  }

  function setTab(tab){
    const ticket=++detailSerial;
    state.tab=detailTabs.includes(tab)?tab:"overview";
    $$("[data-tab]").forEach(button=>{const active=button.dataset.tab===state.tab;button.setAttribute("aria-selected",String(active));button.tabIndex=active?0:-1;});
    detailTabs.forEach(name=>$("#pane-"+name).hidden=name!==state.tab);
    const selectedTab=state.tab,task=state.task,arm=state.arm,options=state.routeOptions;
    state.routeOptions={};
    const render=()=>window.PortalLibrary?.show(selectedTab,task,arm,options);
    if(['files','verifier'].includes(selectedTab)&&!window.PATCHBENCH_EXPLORER){
      window.PortalLibrary?.setContext(task,arm);
      loadPanelData('explorer',$("#pane-"+selectedTab),()=>ticket===detailSerial&&$("#taskDialog").open&&state.task===task&&state.arm===arm&&state.tab===selectedTab,render,()=>{state.routeOptions=options;setTab(selectedTab);});
    }else render();
  }
  function selectDetailTab(tab){
    state.routeOptions=sourceSelections.get(sourceKey(state.task.name,state.arm,tab))||{};
    replaceHash(taskHash(state.task.name,state.arm,tab,state.routeOptions));setTab(tab);
  }

  function inline(text){return esc(text).replace(/`([^`]+)`/g,"<code>$1</code>").replace(/\*\*([^*]+)\*\*/g,"<strong>$1</strong>");}
  function markdown(text){
    const output=[];let paragraph=[],list=null,code=null;
    const flush=()=>{if(paragraph.length){output.push(`<p>${inline(paragraph.join(" "))}</p>`);paragraph=[];}if(list){output.push(`</${list}>`);list=null;}};
    for(const line of String(text).split(/\r?\n/)){
      if(line.trim().startsWith("```")){if(code!==null){output.push(`<pre>${esc(code.join("\n"))}</pre>`);code=null;}else{flush();code=[];}continue;}
      if(code!==null){code.push(line);continue;}
      const header=line.match(/^(#{1,6})\s+(.+)$/),bullet=line.match(/^\s*(?:[-*]|\d+\.)\s+(.+)$/);
      if(header){flush();output.push(`<h${header[1].length}>${inline(header[2])}</h${header[1].length}>`);}
      else if(bullet){if(paragraph.length){output.push(`<p>${inline(paragraph.join(" "))}</p>`);paragraph=[];}const type=/^\s*\d+\./.test(line)?"ol":"ul";if(list!==type){if(list)output.push(`</${list}>`);output.push(`<${type}>`);list=type;}output.push(`<li>${inline(bullet[1])}</li>`);}
      else if(!line.trim()){flush();}
      else if(line.trim()==="---"){flush();output.push("<hr>");}
      else{if(list){output.push(`</${list}>`);list=null;}paragraph.push(line);}
    }
    flush();if(code!==null)output.push(`<pre>${esc(code.join("\n"))}</pre>`);return output.join("\n");
  }
  async function copy(text){
    try{await navigator.clipboard.writeText(text);toast("Copied");return true;}
    catch(_){const field=document.createElement("textarea");field.value=text;field.style.cssText="position:fixed;top:0;left:0;opacity:0";($("#taskDialog").open?$("#taskDialog"):document.body).appendChild(field);field.focus();field.select();let success=false;try{success=document.execCommand("copy");}catch(_){}field.remove();toast(success?"Copied":"Copy unavailable. Select the text and copy it manually.");return success;}
  }
  function downloadText(text,name){const url=URL.createObjectURL(new Blob([text],{type:"text/markdown;charset=utf-8"})),link=document.createElement("a");link.href=url;link.download=name;document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  function toast(message){const target=$("#toast");($("#taskDialog").open?$("#taskDialog"):document.body).appendChild(target);target.textContent=message;target.classList.add("show");clearTimeout(toastTimer);toastTimer=setTimeout(()=>target.classList.remove("show"),3500);}
  function setTheme(theme,persist=true){
    state.theme=["light","dark","system"].includes(theme)?theme:"system";
    const dark=state.theme==="dark"||(state.theme==="system"&&Boolean(colorPreference?.matches));
    document.body.classList.toggle("dark",dark);document.documentElement.dataset.theme=dark?"dark":"light";
    $$("[data-theme]").forEach(button=>{const active=button.dataset.theme===state.theme;button.classList.toggle("active",active);button.setAttribute("aria-pressed",String(active));});
    if(persist)try{localStorage.setItem("patchbench-theme",state.theme);}catch(_){}
  }
  colorPreference?.addEventListener?.("change",()=>{if(state.theme==="system")setTheme("system",false);});

  $("#searchInput").addEventListener("input",renderTasks);
  ["deliveryFilter","tagFilter","skillFilter","sortSelect"].forEach(id=>$("#"+id).addEventListener("change",renderTasks));
  $("#riskFilter").addEventListener("change",event=>{state.risk=event.target.value;renderTasks();syncRegistryHash();});
  $("#resetFilters").addEventListener("click",resetFilters);$("#emptyReset").addEventListener("click",resetFilters);
  ["grid","list"].forEach(view=>$("#"+view+"View").addEventListener("click",()=>{$("#taskGrid").classList.toggle("list",view==="list");["grid","list"].forEach(mode=>{$("#"+mode+"View").classList.toggle("active",view===mode);$("#"+mode+"View").setAttribute("aria-pressed",String(view===mode));});}));
  $$("[data-theme]").forEach(button=>button.addEventListener("click",()=>setTheme(button.dataset.theme)));
  $("#closeDialog").addEventListener("click",closeTask);
  $("#taskDialog").addEventListener("cancel",event=>{event.preventDefault();closeTask();});
  $("#taskDialog").addEventListener("click",event=>{if(event.target===$("#taskDialog")){const rect=event.target.getBoundingClientRect();if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)closeTask();}});
  $("#taskDialog").addEventListener("close",()=>{document.body.style.overflow="";document.body.appendChild($("#toast"));if(state.trigger?.isConnected)state.trigger.focus?.();});
  $("#copyPrompt").addEventListener("click",()=>copy(state.task.arms[state.arm].body));
  $("#downloadMarkdown").addEventListener("click",()=>downloadText(state.task.arms[state.arm].markdown,`${state.task.name}-${state.arm}-task.md`));
  $$("[data-arm]").forEach(button=>button.addEventListener("click",()=>{state.arm=button.dataset.arm;state.routeOptions=sourceSelections.get(sourceKey(state.task.name,state.arm,state.tab))||{};replaceHash(taskHash(state.task.name,state.arm,state.tab,state.routeOptions));renderDetail();}));
  $$("[data-tab]").forEach(button=>button.addEventListener("click",()=>selectDetailTab(button.dataset.tab)));
  $(".detail-tabs").addEventListener("keydown",event=>{
    if(!["ArrowLeft","ArrowRight","Home","End"].includes(event.key))return;event.preventDefault();
    const buttons=$$("[data-tab]"),index=buttons.findIndex(button=>button.dataset.tab===state.tab);
    const next=event.key==="Home"?buttons[0]:event.key==="End"?buttons.at(-1):buttons[(index+(event.key==="ArrowRight"?1:buttons.length-1))%buttons.length];selectDetailTab(next.dataset.tab);next.focus();
  });
  $("#shareTask").addEventListener("click",async()=>{
    if(location.protocol==="file:"||["localhost","127.0.0.1","[::1]"].includes(location.hostname)){
      const copied=await copy(`PatchBench · ${state.task.title}\nTask: ${state.task.name}\nCondition: ${state.arm}\nOpen the shared website folder and search for this task name.\nTask route: ${location.hash}`);
      if(copied)toast("Task details copied. Share the website folder for local access.");
    }else await copy(location.href);
  });
  document.addEventListener("click",event=>{const button=event.target.closest("[data-copy]");if(button){const target=document.getElementById(button.dataset.copy);if(target)copy(target.textContent);}});
  document.addEventListener("keydown",event=>{
    if(event.key==="/"&&!$("#taskDialog").open&&!/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName||"")&&!document.activeElement?.isContentEditable){event.preventDefault();if(state.page!=="tasks"){location.hash="tasks";requestAnimationFrame(()=>$("#searchInput").focus());}else $("#searchInput").focus();}
  });
  $(".skip-link").addEventListener("click",event=>{
    event.preventDefault();replaceHash("#tasks");applyRoute();
    $("#searchInput").focus();$("#registry").scrollIntoView({block:"start"});
  });
  window.addEventListener("hashchange",applyRoute);
  window.PortalApp={state,applyRoute,renderTasks,resetFilters,selectDomain,copy,toast,setTheme,filteredTasks,taskCard};
  initialize();
})();
