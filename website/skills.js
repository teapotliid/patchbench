/* Read-only skill catalog. Source documents are data, never instructions to this site. */
window.PortalSkills = (() => {
  const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const q=(selector,root=document)=>root.querySelector(selector);
  const bytes=value=>value>=1048576?`${(value/1048576).toFixed(1)} MB`:value>=1024?`${(value/1024).toFixed(1)} KB`:`${value} B`;
  let catalog=null, root=null, api={}, activeDomain='all', search='', order='used', initialized=false;
  const selections=new Map(), expanded=new Set();
  function fileLink(occurrence,file){return `#task/${encodeURIComponent(occurrence.task)}?arm=${encodeURIComponent(occurrence.arm)}&tab=files&scope=task&path=${encodeURIComponent(file.taskPath)}`;}
  function selected(skill){
    const preference=selections.get(skill.id)||{task:skill.tasks[0].name,arm:'with_SG'};
    return skill.occurrences.find(o=>o.task===preference.task&&o.arm===preference.arm);
  }
  function domainLabel(id){return catalog.domains.find(domain=>domain.id===id)?.label||id;}
  function connect(callbacks={}){api={...api,...callbacks};}
  function init(callbacks){
    if(callbacks)connect(callbacks);
    root=q('#skillsPage');catalog=window.PATCHBENCH_SKILLS;
    if(!root)return;
    if(!catalog){root.innerHTML='<div class="sk-empty"><h1>Skills</h1><p>Skill data is unavailable. Keep data/skills-index.js with this website.</p></div>';return;}
    if(initialized)return;initialized=true;
    root.classList.add('skills-library');
    root.innerHTML=`<a class="back-link" href="#home">← Back to Home</a><header class="sk-page-header"><h1>Skills</h1><p>Reusable instructions, tools, and workflows.<br>Explore the skills behind ${catalog.taskCount} real agent tasks.</p><div class="sk-header-stats"><span><strong>${catalog.skillCount}</strong> unique skills</span><span><strong>${catalog.domains.length}</strong> task domains</span><span><strong>2</strong> source conditions</span></div></header><div class="section-heading sk-chart-heading"><div><h2 id="skillDistributionTitle">Skills by domain</h2><p>Inspect the distribution, or select a domain to explore its skills.</p></div></div><section class="sk-distribution" aria-labelledby="skillDistributionTitle"><div class="sk-distribution-copy"><span class="sk-eyebrow">DOMAIN COVERAGE</span><h2>A toolkit for real work.</h2><p>From scientific analysis to document creation, discover where each skill is used.</p><div id="skillDomainLegend" class="sk-domain-legend"></div><p class="sk-count-note">Distinct skills per task domain. A skill may appear in more than one domain.</p></div><div class="sk-chart-box"><div id="skillRadar" class="sk-radar"></div><div class="sk-chart-caption"><span class="sk-chart-dot"></span>Bundled skills · PatchBench V1</div></div></section><section class="sk-registry" aria-label="Skill catalog"><div class="sk-toolbar"><label class="sk-search"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"></circle><path d="m16 16 4.4 4.4"></path></svg><input id="skillSearch" type="search" placeholder="Search skills, descriptions, or tasks…" aria-label="Search skills"></label><select id="skillDomainFilter" aria-label="Filter skills by domain"><option value="all">All domains</option>${catalog.domains.map(d=>`<option value="${escape(d.id)}">${escape(d.label)}</option>`).join('')}</select><select id="skillSort" aria-label="Sort skills"><option value="used">Most used</option><option value="name">Name A–Z</option><option value="files">Most files</option></select></div><div class="sk-results-head"><p id="skillResultCount" aria-live="polite"></p><button id="skillReset" class="sk-reset">Reset filters</button></div><div id="skillCatalog" class="sk-catalog"></div></section><div class="sk-library-note"><strong>Read the source. Use the task boundary.</strong><p>Each skill is shown as bundled in its task. Choose a task and source condition to inspect its exact files. Task instructions define what the agent may do; a general skill does not expand that permission.</p></div>`;
    q('#skillSearch').addEventListener('input',event=>{search=event.target.value;renderCards();});
    q('#skillDomainFilter').addEventListener('change',event=>selectDomain(event.target.value));
    q('#skillSort').addEventListener('change',event=>{order=event.target.value;renderCards();});
    q('#skillReset').onclick=()=>{
      search='';activeDomain='all';order='used';expanded.clear();
      q('#skillSearch').value='';q('#skillDomainFilter').value='all';q('#skillSort').value='used';
      if(api.resetRoute)api.resetRoute();
      else try{history.replaceState(null,'','#skills');}catch(_){if(location.hash!=='#skills')location.hash='#skills';}
      renderChart();renderCards();
    };
    renderChart();renderCards();
  }
  function selectDomain(id){
    const focused=document.activeElement,restore=focused?.dataset?.skillDomain;
    const wasAxis=focused?.classList?.contains('sk-radar-label');
    activeDomain=activeDomain===id&&id!=='all'?'all':id;q('#skillDomainFilter').value=activeDomain;renderChart();renderCards();
    if(restore){const candidates=root.querySelectorAll(wasAxis?'.sk-radar-label':'.sk-domain-row');[...candidates].find(item=>item.dataset.skillDomain===restore)?.focus();}
  }
  function renderChart(){
    const domains=catalog.domains,center=[230,190],radius=125,max=Math.max(...domains.map(d=>d.skillCount)),scale=Math.ceil(max/5)*5;
    const point=(i,value=scale)=>{const angle=-Math.PI/2+i*2*Math.PI/domains.length;return [center[0]+Math.cos(angle)*radius*value/scale,center[1]+Math.sin(angle)*radius*value/scale];};
    const polygon=level=>domains.map((_,i)=>point(i,level).join(',')).join(' ');
    const rings=[.25,.5,.75,1].map(level=>`<polygon points="${polygon(scale*level)}" class="sk-radar-ring"></polygon>`).join('');
    const axes=domains.map((domain,i)=>{const end=point(i),label=point(i,scale*1.25),anchor=label[0]<center[0]-15?'end':label[0]>center[0]+15?'start':'middle';const words=domain.label.includes(' & ')?domain.label.replace(' & ',' &|').split('|'):domain.label.length>17?domain.label.split(' '):[domain.label];return `<line x1="${center[0]}" y1="${center[1]}" x2="${end[0]}" y2="${end[1]}" class="sk-radar-axis"></line><g tabindex="0" role="button" class="sk-radar-label ${activeDomain===domain.id?'active':''}" data-skill-domain="${escape(domain.id)}" aria-label="Filter ${escape(domain.label)}, ${domain.skillCount} skills" aria-pressed="${activeDomain===domain.id}"><text x="${label[0]}" y="${label[1]}" text-anchor="${anchor}">${words.map((word,j)=>`<tspan x="${label[0]}" dy="${j?15:0}">${escape(word)}</tspan>`).join('')}<tspan class="sk-radar-value" x="${label[0]}" dy="19">${domain.skillCount}</tspan></text></g>`;}).join('');
    const values=domains.map((domain,i)=>point(i,domain.skillCount).join(',')).join(' ');
    const dots=domains.map((domain,i)=>{const p=point(i,domain.skillCount);return `<circle cx="${p[0]}" cy="${p[1]}" r="${activeDomain===domain.id?6:4}" class="sk-radar-node"><title>${escape(domain.label)}: ${domain.skillCount} unique skills</title></circle>`;}).join('');
    q('#skillRadar').innerHTML=`<svg viewBox="0 0 460 395" role="img" aria-label="Unique skill counts by task domain: ${domains.map(d=>`${escape(d.label)} ${d.skillCount}`).join(', ')}">${rings}${axes}<polygon class="sk-radar-fill" points="${values}"></polygon>${dots}</svg>`;
    q('#skillDomainLegend').innerHTML=domains.map(d=>`<button class="sk-domain-row ${activeDomain===d.id?'selected':''}" data-skill-domain="${escape(d.id)}" aria-pressed="${activeDomain===d.id}"><span>${escape(d.label)}</span><strong>${d.skillCount}<span> skills</span></strong></button>`).join('');
    root.querySelectorAll('[data-skill-domain]').forEach(button=>{button.addEventListener('click',()=>selectDomain(button.dataset.skillDomain));if(button.tagName.toLowerCase()==='g')button.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();selectDomain(button.dataset.skillDomain);}});});
  }
  function filtered(){
    const terms=search.toLowerCase().trim().split(/\s+/).filter(Boolean);
    const result=catalog.skills.filter(skill=>(activeDomain==='all'||skill.domains.includes(activeDomain))&&terms.every(term=>[skill.name,skill.description,...skill.tasks.map(t=>t.name),...skill.domains.map(domainLabel)].join(' ').toLowerCase().includes(term)));
    return result.sort((a,b)=>order==='name'?a.name.localeCompare(b.name):order==='files'?b.uniqueFileCount-a.uniqueFileCount||a.name.localeCompare(b.name):b.taskCount-a.taskCount||a.name.localeCompare(b.name));
  }
  function renderCards(){
    const skills=filtered();q('#skillResultCount').innerHTML=`<strong>${skills.length}</strong> of ${catalog.skillCount} skills${activeDomain!=='all'?` <span>in ${escape(domainLabel(activeDomain))}</span>`:''}`;
    q('#skillCatalog').innerHTML=skills.map(skill=>{
      const occurrence=selected(skill);
      return `<article class="sk-card" data-skill="${escape(skill.id)}"><div class="sk-card-top"><span class="sk-icon" aria-hidden="true">${icon(skill.name)}</span><span class="sk-use-count">${skill.taskCount} ${skill.taskCount===1?'task':'tasks'}</span></div><h2>${escape(skill.name)}</h2><p class="sk-description">${escape(skill.description)}</p><div class="sk-domains">${skill.domains.map(id=>`<button data-card-domain="${escape(id)}">${escape(domainLabel(id))}</button>`).join('')}</div><details class="sk-files-details" ${expanded.has(skill.id)?'open':''}><summary><span class="sk-folder-icon" aria-hidden="true">▱</span><span>Files & source</span><small>${occurrence.fileCount} files</small><span class="sk-chevron" aria-hidden="true">⌄</span></summary><div class="sk-source-area"></div></details><div class="sk-used-by"><span>USED BY</span><div>${skill.tasks.slice(0,3).map(t=>`<a href="#task/${escape(t.name)}">${escape(t.name)}<span aria-hidden="true">↗</span></a>`).join('')}${skill.tasks.length>3?`<details class="sk-more-tasks"><summary>+ ${skill.tasks.length-3} more tasks</summary>${skill.tasks.slice(3).map(t=>`<a href="#task/${escape(t.name)}">${escape(t.name)}<span aria-hidden="true">↗</span></a>`).join('')}</details>`:''}</div></div></article>`;
    }).join('')||'<div class="sk-empty"><span>⌕</span><h2>No matching skills</h2><p>Try another keyword or reset the filters.</p></div>';
    root.querySelectorAll('.sk-card').forEach(card=>{
      const skill=catalog.skills.find(s=>s.id===card.dataset.skill),details=q('.sk-files-details',card);
      details.addEventListener('toggle',()=>{if(!details.isConnected)return;if(details.open){expanded.add(skill.id);if(!q('.sk-source-area',card).children.length)renderSource(card,skill);}else expanded.delete(skill.id);});
      card.querySelectorAll('[data-card-domain]').forEach(button=>button.onclick=()=>selectDomain(button.dataset.cardDomain));
      if(details.open)renderSource(card,skill);
    });
  }
  function icon(name){return /pdf|pptx|xlsx|citation/.test(name)?'▤':/java|security|ssh/.test(name)?'⌘':/vision|ocr|video/.test(name)?'▧':/glm|curve|seis|obspy|squares|flood|usgs|trend|pca/.test(name)?'⌁':'{ }';}
  function tree(files,occurrence){
    const root={dirs:new Map(),files:[]};
    files.forEach(file=>{const segments=file.path.split('/');let current=root;segments.slice(0,-1).forEach(segment=>{if(!current.dirs.has(segment))current.dirs.set(segment,{dirs:new Map(),files:[]});current=current.dirs.get(segment);});current.files.push({...file,label:segments.at(-1)});});
    function render(node,depth=0){return `<ul class="sk-tree">${[...node.dirs.entries()].sort((a,b)=>a[0].localeCompare(b[0])).map(([name,child])=>`<li class="sk-tree-dir"><details><summary><span aria-hidden="true">▱</span>${escape(name)}/</summary>${render(child,depth+1)}</details></li>`).join('')}${node.files.sort((a,b)=>a.label==='SKILL.md'?-1:b.label==='SKILL.md'?1:a.label.localeCompare(b.label)).map(file=>`<li class="sk-tree-file"><a href="${fileLink(occurrence,file)}" title="Open ${escape(file.taskPath)}"><span aria-hidden="true">${file.empty?'○':'≡'}</span>${escape(file.label)}</a><span class="sk-file-size ${file.empty?'is-empty':''}">${file.empty?'0 B':bytes(file.bytes)}</span><a class="sk-file-download" href="${escape(file.downloadPath)}" ${/^https:\/\//.test(file.downloadPath)?'target="_blank" rel="noopener noreferrer"':`download="${escape(file.label)}"`} title="${/^https:\/\//.test(file.downloadPath)?'Open source on GitHub':'Download original'} ${escape(file.label)}" aria-label="Get ${escape(file.label)}">${/^https:\/\//.test(file.downloadPath)?'↗':'↓'}</a></li>`).join('')}</ul>`;}
    return render(root);
  }
  function renderSource(card,skill){
    const occurrence=selected(skill),doc=occurrence.files.find(file=>file.path==='SKILL.md'),source=q('.sk-source-area',card),meta=skill.descriptionSource;
    const focused=document.activeElement;
    const restoreFocus=source.contains(focused)?focused.matches('.sk-task-source')?'.sk-task-source':focused.matches('.sk-arm-source')?'.sk-arm-source':null:null;
    q('.sk-files-details>summary small',card).textContent=`${occurrence.fileCount} files`;
    source.innerHTML=`<div class="sk-source-selectors"><label>Task source<select class="sk-task-source" aria-label="Task source for ${escape(skill.name)}">${skill.tasks.map(task=>`<option value="${escape(task.name)}" ${task.name===occurrence.task?'selected':''}>${escape(task.name)}</option>`).join('')}</select></label><label>Condition<select class="sk-arm-source" aria-label="Source condition for ${escape(skill.name)}"><option value="with_SG" ${occurrence.arm==='with_SG'?'selected':''}>with_SG</option><option value="without_SG" ${occurrence.arm==='without_SG'?'selected':''}>without_SG</option></select></label></div><div class="sk-source-status"><span>${escape(occurrence.arm)} · ${occurrence.fileCount} files · ${bytes(occurrence.bytes)}</span>${occurrence.emptyCount?`<span class="sk-empty-count">${occurrence.emptyCount} empty</span>`:''}</div>${occurrence.documentStatus!=='available'?`<p class="sk-source-alert">SKILL.md is ${occurrence.documentStatus==='empty'?'0 bytes':'missing'} in this exact source. Files from the other condition have not been substituted.</p>`:''}<div class="sk-file-tree">${occurrence.files.length?tree(occurrence.files,occurrence):'<p>No skill files in this source.</p>'}</div><div class="sk-source-actions">${doc?`<a href="${fileLink(occurrence,doc)}" class="sk-open-doc">Read SKILL.md <span>↗</span></a><a href="${escape(doc.downloadPath)}" download="${escape(skill.name)}-SKILL.md" class="sk-download-doc" aria-label="Download ${escape(skill.name)} SKILL.md">↓</a>`:''}</div><p class="sk-source-path">${escape(occurrence.arm)}/${escape(occurrence.task)}/${escape(occurrence.directory)}</p><details class="sk-metadata-source"><summary>Description source & versions</summary>${meta?`<p>Card description: <a href="#task/${escape(meta.task)}?arm=${escape(meta.arm)}&tab=files&scope=task&path=${encodeURIComponent(meta.path)}">${escape(meta.task)} · ${escape(meta.arm)} · SKILL.md ↗</a></p>`:'<p>No nonempty SKILL.md description was provided for this skill. Inspect the exact source files below; no description has been invented.</p>'}<p>${skill.documentVersions} nonempty SKILL.md ${skill.documentVersions===1?'version':'versions'} across ${skill.occurrenceCount} task/condition occurrences. Files above belong only to the selected source.</p>${occurrence.metadata.license?`<p>Source license field: ${escape(occurrence.metadata.license)}</p>`:''}</details>`;
    const update=()=>{selections.set(skill.id,{task:q('.sk-task-source',source).value,arm:q('.sk-arm-source',source).value});renderSource(card,skill);};
    q('.sk-task-source',source).onchange=update;q('.sk-arm-source',source).onchange=update;
    if(restoreFocus)q(restoreFocus,source)?.focus({preventScroll:true});
  }
  function route(options={}){
    if(!initialized)init();
    if(!catalog||!root)return;
    search='';activeDomain='all';
    if(options.domain&&catalog.domains.some(domain=>domain.id===options.domain))activeDomain=options.domain;
    if(options.skill){
      const skill=catalog.skills.find(item=>item.id===options.skill);
      const occurrence=skill?.occurrences.find(item=>item.task===options.task&&item.arm===options.arm);
      // Only an occurrence in this skill can override the user's current selection.
      if(occurrence)selections.set(skill.id,{task:occurrence.task,arm:occurrence.arm});
      search=options.skill;activeDomain='all';if(skill)expanded.add(skill.id);
    }
    q('#skillSearch').value=search;q('#skillDomainFilter').value=activeDomain;
    renderChart();
    renderCards();
  }
  return {connect,init,route};
})();
