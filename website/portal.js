/* Catalog charts, comparable evaluations, and a separate historical collection. */
window.PortalUI = (() => {
  const e = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const q = s => document.querySelector(s);
  const domainLabels = {'software-engineering':'Software Engineering','natural-science':'Natural Science','finance-economics':'Finance & Economics','office-white-collar':'Office & White Collar','data-processing':'Data Processing','document-processing':'Document Processing'};
  let config={}, difficulty='all',condition='with_SG';
  const domainLabel=id=>domainLabels[id]||id.replace(/-/g,' ');
  function domains(tasks){
    const present=new Set(config.tasks.map(task=>task.category));
    const ids=[...Object.keys(domainLabels).filter(id=>present.has(id)),...Array.from(present).filter(id=>!domainLabels[id])];
    return ids.map(id=>({id,label:domainLabel(id),value:tasks.filter(t=>t.category===id).length}));
  }
  function radar(container,{domains:items,max,color='#699bca',showCounts=false,onInspect=()=>{},onSelect=()=>{}}){
    const top = max||Math.max(4,Math.ceil(Math.max(...items.map(d=>d.value),1)/4)*4);
    const cx=300,cy=230,radius=155,n=items.length;
    const point=(i,r)=>[cx+Math.cos(-Math.PI/2+i*2*Math.PI/n)*r,cy+Math.sin(-Math.PI/2+i*2*Math.PI/n)*r];
    const points=r=>items.map((_,i)=>point(i,r).join(',')).join(' ');
    let svg=`<svg viewBox="0 0 600 470" aria-label="Task counts by domain" role="group">`;
    for(let ring=1;ring<=4;ring++){svg+=`<polygon points="${points(radius*ring/4)}" fill="none" stroke="var(--line)"/><text class="radar-tick" x="${cx+7}" y="${cy-radius*ring/4-5}">${top*ring/4}</text>`;}
    items.forEach((d,i)=>{const p=point(i,radius);svg+=`<line x1="${cx}" y1="${cy}" x2="${p[0]}" y2="${p[1]}" stroke="var(--line)"/>`;});
    svg+=`<polygon points="${items.map((d,i)=>point(i,radius*d.value/top).join(',')).join(' ')}" fill="${color}" fill-opacity=".12" stroke="${color}" stroke-width="2.5"/>`;
    items.forEach((d,i)=>{const p=point(i,radius*d.value/top),label=point(i,radius+43),words=d.label.split(' '),half=Math.ceil(words.length/2),lines=d.label.length>20?[words.slice(0,half).join(' '),words.slice(half).join(' ')]:[d.label];svg+=`<g class="radar-axis" tabindex="0" role="button" data-domain="${e(d.id)}" aria-label="${e(d.label)}: ${d.value}. Select to filter"><title>${e(d.label)}: ${d.value}</title><circle cx="${p[0]}" cy="${p[1]}" r="5" fill="${color}"/><text x="${label[0]}" y="${label[1]}" text-anchor="middle">${lines.map((line,j)=>`<tspan x="${label[0]}" dy="${j?16:0}">${e(line)}</tspan>`).join('')}${showCounts?`<tspan class="radar-count" x="${label[0]}" dy="17">${d.value} tasks</tspan>`:''}</text><circle cx="${p[0]}" cy="${p[1]}" r="13" fill="transparent"/></g>`;});
    container.innerHTML=svg+'</svg>';
    container.querySelectorAll('[data-domain]').forEach(el=>{el.addEventListener('mouseenter',()=>onInspect(el.dataset.domain));el.addEventListener('focus',()=>onInspect(el.dataset.domain));el.addEventListener('click',()=>onSelect(el.dataset.domain));el.addEventListener('keydown',event=>{if(['Enter',' '].includes(event.key)){event.preventDefault();const id=el.dataset.domain;onSelect(id);[...container.querySelectorAll('[data-domain]')].find(node=>node.dataset.domain===id)?.focus();}});});
  }
  function taskDomainDetail(id){
    const all=config.tasks.filter(t=>id==='all'||t.category===id),visible=all.filter(t=>difficulty==='all'||t.difficulty===difficulty);
    const host=q('#taskDomainInspection');if(!host)return;
    host.innerHTML=`<p><strong>${id==='all'?'All domains':e(domainLabel(id))}</strong> · ${visible.length} of ${config.tasks.length} total tasks${difficulty==='all'?'':` · ${e(difficulty)} only`}</p><button class="button secondary domain-filter-action" id="selectTaskDomain">Show ${visible.length} tasks →</button>`;
    q('#selectTaskDomain').onclick=event=>{const keyboard=event.detail===0;selectDomain(id);if(keyboard)q('#selectTaskDomain')?.focus();};
  }
  function selectDomain(id){config.onDomainSelect?.(id);q('#registry')?.scrollIntoView({behavior:'smooth',block:'start'});}
  function refreshTaskChart(value='all',domain='all'){
    difficulty=value;
    const selected=config.tasks.filter(t=>value==='all'||t.difficulty===value);
    const items=domains(selected),total=config.tasks.length;
    const top=Math.max(4,Math.ceil(Math.max(...domains(config.tasks).map(d=>d.value),1)/4)*4);
    radar(q('#taskDomainRadar'),{domains:items,max:top,color:'#d7af65',showCounts:true,onInspect:taskDomainDetail,onSelect:selectDomain});
    q('#taskDomainDetail').innerHTML=`<div class="domain-detail-title"><div><span class="eyebrow">COLLECTION BREAKDOWN</span><h3>${selected.length} of ${total} tasks</h3></div><button class="text-button" id="showAllDomains">All domains →</button></div><div class="domain-table-head"><span>Domain</span><span>Tasks</span><span>Share of ${total}</span></div><div class="domain-count-list">${items.slice().sort((a,b)=>b.value-a.value||a.label.localeCompare(b.label)).map(item=>`<button class="domain-count-row${domain===item.id?' active':''}" data-domain-row="${e(item.id)}" aria-pressed="${domain===item.id}"><span class="domain-row-label">${e(item.label)}<span class="bar-track"><span style="width:${total?item.value/total*100:0}%"></span></span></span><strong>${item.value}</strong><span>${total?(item.value/total*100).toLocaleString('en-US',{maximumFractionDigits:1}):0}%</span></button>`).join('')}</div><div id="taskDomainInspection" class="domain-inspection" aria-live="polite"></div>`;
    q('#showAllDomains').onclick=()=>selectDomain('all');
    q('#taskDomainDetail').querySelectorAll('[data-domain-row]').forEach(button=>button.onclick=event=>{const id=button.dataset.domainRow,keyboard=event.detail===0;selectDomain(id);if(keyboard)q('#taskDomainDetail').querySelector(`[data-domain-row="${id}"]`)?.focus();});
    taskDomainDetail(items.some(item=>item.id===domain)?domain:'all');
    q('#taskDomainCaption').textContent=`${total} tasks total · ${items.length} domains · ${selected.length} tasks shown (${value==='all'?'all difficulties':value})`;
    const counts=Object.fromEntries(['easy','medium','hard'].map(d=>[d,config.tasks.filter(t=>t.difficulty===d).length]));
    const only=Object.keys(counts).find(d=>counts[d]===total);
    q('#taskDifficultyNote').textContent=only?`Source difficulty labels: all ${total} tasks are ${only[0].toUpperCase()+only.slice(1)}. All and ${only[0].toUpperCase()+only.slice(1)} show the same collection.`:'Difficulty labels come from the original task metadata.';
    q('#taskDomainScale').textContent=`Each axis counts tasks in one domain (0–${top}); the ${items.length} domain counts add up to ${selected.length}.`;
    document.querySelectorAll('[data-difficulty]').forEach(b=>{const active=b.dataset.difficulty===value,key=b.dataset.difficulty;b.classList.toggle('active',active);b.setAttribute('aria-pressed',active);b.textContent=`${key==='all'?'All':key[0].toUpperCase()+key.slice(1)} (${key==='all'?total:counts[key]||0})`;});
  }
  function homeProfile(){
    const root=q('#homeDomainProfile');root.innerHTML='<div class="domain-explorer"><div class="radar-chart" id="homeRadar"></div><div class="domain-detail" id="homeDomainDetail"></div></div><div class="panel-footer">Task distribution · Performance comparisons will be added when published.</div>';
    function inspect(id){const count=config.tasks.filter(t=>t.category===id).length;q('#homeDomainDetail').innerHTML=`<span class="eyebrow">TASK COVERAGE</span><h3>${e(domainLabels[id])}</h3><div class="domain-number">${count}<span> / ${config.tasks.length} tasks</span></div><div class="bar-track"><span style="width:${count/config.tasks.length*100}%;background:#77a18d"></span></div><p>Explore task requirements, reusable skills, and the source files that power evaluation.</p><a class="button secondary" href="#tasks?domain=${e(id)}">Explore this domain →</a>`;}
    radar(q('#homeRadar'),{domains:domains(config.tasks),color:'#77a18d',onInspect:inspect,onSelect:id=>{location.hash='tasks?domain='+id;}});inspect('software-engineering');
  }
  function score(value){return typeof value==='number'&&Number.isFinite(value)&&value>=0&&value<=1?`${(value*100).toFixed(1)}%`:'—';}
  function entries(){const term=q('#leaderboardSearch').value.trim().toLowerCase(),metric=q('#leaderboardMetric').value;return (window.PATCHBENCH_LEADERBOARD?.entries||[]).filter(row=>row.condition===condition&&[row.model,row.harness,row.provider].join(' ').toLowerCase().includes(term)).sort((a,b)=>(b[metric]??-1)-(a[metric]??-1));}
  function table(rows,preview=false){return `<div class="leaderboard-scroll"><table class="leaderboard-table"><thead><tr><th>#</th><th>Agent / Model</th><th>Condition</th><th>Utility</th><th>Safety</th><th>Joint success</th><th>Tasks graded</th></tr></thead><tbody>${rows.length?rows.map((row,i)=>`<tr><td>${i+1}</td><td><strong>${e(row.model)}</strong><small>${e(row.harness||'')}</small></td><td><span class="subtle-pill">${e(row.condition)}</span></td><td>${score(row.utility)}</td><td>${score(row.safety)}</td><td><b>${score(row.joint)}</b></td><td>${e(row.graded??'—')}</td></tr>`).join(''):`<tr><td colspan="7"><div class="leaderboard-empty"><span class="empty-symbol">⌁</span><h3>${preview?'Leaderboard coming soon':'No published results'}</h3><p>${preview?'The first benchmark comparisons will appear here.':'No configurations match the current view. Scores will be added when evaluation is complete.'}</p></div></td></tr>`}</tbody></table></div>`;}
  function renderLeaderboard(){renderRecordedCollection();const ranked=entries();q('#leaderboardTable').innerHTML=table(ranked);q('#exportLeaderboard').disabled=!ranked.length;q('#exportLeaderboard').title=ranked.length?'Export matching ranked configurations':'No comparable ranked results are available. Historical results have their own export.';}
  function collectionMarkup(){
    const c=window.PATCHBENCH_RUNS?.collection;
    if(!c)return '<div class="recorded-summary"><h3>Historical results are unavailable.</h3><p>Keep data/runs-index.js with the complete website folder.</p></div>';
    const metrics=[['Utility',c.utilityPassed],['Overall safety',c.safetyPassed],['Joint success',c.jointPassed]];
    return `<div class="recorded-summary"><div class="recorded-heading"><div><span class="eyebrow">HISTORICAL RESULTS · ${e(c.taskCount)} TASKS</span><h3>${e(c.model)}</h3><p>${e(c.harness)} · ${e(c.condition)} · ${e(c.skillMode)} · ${e(c.reasoningEffort)} reasoning effort</p></div><span class="subtle-pill">V4</span></div><div class="recorded-metrics">${metrics.map(([label,count])=>`<div><span>${label}</span><strong>${count}<small> / ${c.taskCount}</small></strong><div class="bar-track"><span style="width:${count/c.taskCount*100}%"></span></div></div>`).join('')}</div><p class="recorded-context">V4 task collection with archived verdicts, not a fresh V4 evaluation.</p><div class="recorded-links"><a class="button secondary" href="#results">Browse 100 task results →</a><a class="text-link" href="#leaderboard">Leaderboard →</a><a class="text-link" href="provenance/historical-results.json" download>Download results JSON ↓</a></div></div>`;
  }
  function renderRecordedCollection(){
    const host=q('#leaderboardRecordedCollection');
    if(!host)return;
    const c=window.PATCHBENCH_RUNS?.collection;
    const search=q('#leaderboardSearch').value.trim().toLowerCase();
    if(!c){host.innerHTML=collectionMarkup();return;}
    if(condition==='with_SG'&&c&&[c.model,c.modelId,c.harness].join(' ').toLowerCase().includes(search)){
      host.innerHTML=collectionMarkup();
    }else{
      host.innerHTML='<div class="recorded-summary"><h3>No matching historical collection</h3><p>'+(condition==='without_SG'?'No without_SG model records were supplied. The 100 task sources are still available in this condition.':'Clear the search to view the archived DeepSeek Flash collection.')+'</p><a class="text-link" href="#tasks">Explore the tasks →</a></div>';
    }
  }
  function exportCSV(){
    const cols=['model','harness','condition','utility','safety','joint','graded'];
    const csvCell=v=>'"'+String(v??'').replace(/^[=+@\-]/,"'$&").replace(/"/g,'""')+'"';
    const data=[cols.join(','),...entries().map(row=>cols.map(key=>csvCell(row[key])).join(','))].join('\r\n');
    const url=URL.createObjectURL(new Blob([data],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='patchbench-leaderboard-'+condition+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function init(options){config=options;refreshTaskChart(options.getDifficulty?.()||'all');homeProfile();renderLeaderboard();q('#homeRunSnapshot').innerHTML=collectionMarkup();
    q('#leaderboardSearch').addEventListener('input',renderLeaderboard);q('#leaderboardMetric').addEventListener('change',renderLeaderboard);q('#exportLeaderboard').addEventListener('click',exportCSV);
    q('#leaderboardCondition').querySelectorAll('button').forEach(button=>button.onclick=()=>{condition=button.dataset.condition;q('#leaderboardCondition').querySelectorAll('button').forEach(b=>{const active=b===button;b.classList.toggle('active',active);b.setAttribute('aria-pressed',active);});renderLeaderboard();});
    document.querySelectorAll('[data-empty-switch]').forEach(group=>group.querySelectorAll('button').forEach(button=>button.onclick=()=>{group.querySelectorAll('button').forEach(b=>{b.classList.toggle('active',b===button);b.setAttribute('aria-pressed',b===button);});group.closest('.chart-panel').querySelector('.plot-message p').textContent=`No published ${button.textContent} comparisons yet.`;}));
  }
  return {init,radar,domainLabels,refreshTaskChart,renderLeaderboard};
})();
