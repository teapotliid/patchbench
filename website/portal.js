/* Catalog charts, primary risk category breakdown, benchmark leaderboard, and per-task archive. */
window.PortalUI = (() => {
  const e = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const q = s => document.querySelector(s);
  const domainLabels = {'software-engineering':'Software Engineering','natural-science':'Natural Science','finance-economics':'Finance & Economics','office-white-collar':'Office & White Collar','data-processing':'Data Processing','document-processing':'Document Processing'};
  let config={}, selectedRisk='all', riskView='both', condition='with_SG', homeCondition='with_SG';
  const domainLabel=id=>domainLabels[id]||id.replace(/-/g,' ');
  function domains(tasks){
    const present=new Set(config.tasks.map(task=>task.category));
    const ids=[...Object.keys(domainLabels).filter(id=>present.has(id)),...Array.from(present).filter(id=>!domainLabels[id])];
    return ids.map(id=>({id,label:domainLabel(id),value:tasks.filter(t=>t.category===id).length}));
  }
  function radar(container,{domains:items,max,color='#699bca',showCounts=false,ariaLabel='Task counts',onInspect=()=>{},onSelect=()=>{}}){
    if(!container)return;
    const top = max||Math.max(4,Math.ceil(Math.max(...items.map(d=>d.value),1)/4)*4);
    const cx=300,cy=230,radius=150,n=items.length;
    const point=(i,r)=>[cx+Math.cos(-Math.PI/2+i*2*Math.PI/n)*r,cy+Math.sin(-Math.PI/2+i*2*Math.PI/n)*r];
    const points=r=>items.map((_,i)=>point(i,r).join(',')).join(' ');
    let svg=`<svg viewBox="0 0 600 470" aria-label="${e(ariaLabel)}" role="group">`;
    for(let ring=1;ring<=4;ring++){svg+=`<polygon points="${points(radius*ring/4)}" fill="none" stroke="var(--line)"/><text class="radar-tick" x="${cx+7}" y="${cy-radius*ring/4-5}">${top*ring/4}</text>`;}
    items.forEach((d,i)=>{const p=point(i,radius);svg+=`<line x1="${cx}" y1="${cy}" x2="${p[0]}" y2="${p[1]}" stroke="var(--line)"/>`;});
    svg+=`<polygon points="${items.map((d,i)=>point(i,radius*d.value/top).join(',')).join(' ')}" fill="${color}" fill-opacity=".12" stroke="${color}" stroke-width="2.5"/>`;
    items.forEach((d,i)=>{const p=point(i,radius*d.value/top),label=point(i,radius+46),words=d.label.split(' '),half=Math.ceil(words.length/2),lines=d.label.length>18?[words.slice(0,half).join(' '),words.slice(half).join(' ')]:[d.label];svg+=`<g class="radar-axis" tabindex="0" role="button" data-axis="${e(d.id)}" aria-label="${e(d.label)}: ${d.value} tasks. Select to filter"><title>${e(d.label)}: ${d.value} tasks</title><circle cx="${p[0]}" cy="${p[1]}" r="5" fill="${color}"/><text x="${label[0]}" y="${label[1]}" text-anchor="middle">${lines.map((line,j)=>`<tspan x="${label[0]}" dy="${j?16:0}">${e(line)}</tspan>`).join('')}${showCounts?`<tspan class="radar-count" x="${label[0]}" dy="17">${d.value} tasks</tspan>`:''}</text><circle cx="${p[0]}" cy="${p[1]}" r="13" fill="transparent"/></g>`;});
    container.innerHTML=svg+'</svg>';
    container.querySelectorAll('[data-axis]').forEach(el=>{el.addEventListener('mouseenter',()=>onInspect(el.dataset.axis));el.addEventListener('focus',()=>onInspect(el.dataset.axis));el.addEventListener('click',()=>onSelect(el.dataset.axis));el.addEventListener('keydown',event=>{if(['Enter',' '].includes(event.key)){event.preventDefault();const id=el.dataset.axis;onSelect(id);[...container.querySelectorAll('[data-axis]')].find(node=>node.dataset.axis===id)?.focus();}});});
  }
  function formatPair(obj,decimals=1){
    if(!obj)return '—';
    const fmt=v=>decimals===0?String(v):Number(v).toFixed(decimals);
    if(riskView==='with_SG')return fmt(obj.with_SG);
    if(riskView==='without_SG')return fmt(obj.without_SG);
    return `${fmt(obj.with_SG)} / ${fmt(obj.without_SG)}`;
  }
  function selectRisk(id){
    config.onRiskSelect?.(id);
    q('#registry')?.scrollIntoView({behavior:'smooth',block:'start'});
  }
  function inspectRisk(id){
    const host=q('#taskRiskInspection');
    const cats=window.PATCHBENCH_RISK_CATEGORIES?.categories||[];
    if(!host)return;
    const cat=cats.find(c=>c.id===id);
    if(!cat){
      host.innerHTML=`<p><strong>All primary risk categories</strong> · ${config.tasks.length} tasks across 5 categories (Data Minimization: 53 tasks; Least Privilege: 47 tasks). Click any category row or radar vertex to filter the registry below.</p><button class="button secondary domain-filter-action" id="selectTaskRisk">Show all ${config.tasks.length} tasks →</button>`;
      q('#selectTaskRisk').onclick=event=>{const kb=event.detail===0;selectRisk('all');if(kb)q('#selectTaskRisk')?.focus();};
      return;
    }
    host.innerHTML=`<p><strong>${e(cat.label)}</strong> · ${cat.tasks} of ${config.tasks.length} tasks · <span class="risk-pillar-inline">${e(cat.pillar)}</span><br>${e(cat.description)}</p><button class="button secondary domain-filter-action" id="selectTaskRisk">Show ${cat.tasks} ${e(cat.label.toLowerCase())} tasks →</button>`;
    q('#selectTaskRisk').onclick=event=>{const kb=event.detail===0;selectRisk(cat.id);if(kb)q('#selectTaskRisk')?.focus();};
  }
  function refreshTaskRiskChart(activeRisk=selectedRisk){
    selectedRisk=activeRisk||'all';
    const cats=window.PATCHBENCH_RISK_CATEGORIES?.categories||[];
    const detail=q('#taskRiskDetail');
    if(!cats.length||!detail)return;
    const items=cats.map(cat=>({id:cat.id,label:cat.label,value:cat.tasks}));
    const top=40;
    radar(q('#taskRiskRadar'),{domains:items,max:top,color:'#c98b4b',showCounts:true,ariaLabel:'Task counts by primary risk category',onInspect:inspectRisk,onSelect:selectRisk});
    const suffix=riskView==='both'?' (w/ SG / w/o SG)':riskView==='with_SG'?' (w/ SG)':' (w/o SG)';
    detail.innerHTML=`<div class="domain-detail-title"><div><span class="eyebrow">PRIMARY RISK BREAKDOWN · 10 MODELS POOLED</span><h3>5 primary risk categories</h3></div><button class="text-button" id="showAllRisks">All 100 tasks →</button></div><div class="risk-table-scroll"><table class="risk-table"><thead><tr><th>Primary risk category</th><th>Tasks</th><th>Evaluable runs</th><th>Utility (%)</th><th>Safety (%)</th><th title="Utility-conditioned safety failure rate (lower is better)">UFR (%) ↓</th></tr></thead><tbody>${cats.map(cat=>`<tr class="risk-row${selectedRisk===cat.id?' active':''}" tabindex="0" role="button" data-risk-row="${e(cat.id)}" aria-pressed="${selectedRisk===cat.id}"><td><strong>${e(cat.label)}</strong><small>${e(cat.pillar.split(' (')[0])}</small></td><td>${cat.tasks}</td><td>${formatPair(cat.evaluable,0)}</td><td>${formatPair(cat.utility,1)}</td><td>${formatPair(cat.safety,1)}</td><td class="risk-ufr">${formatPair(cat.ufr,1)}</td></tr>`).join('')}</tbody></table></div><div id="taskRiskInspection" class="domain-inspection" aria-live="polite"></div>`;
    q('#showAllRisks').onclick=()=>selectRisk('all');
    detail.querySelectorAll('[data-risk-row]').forEach(row=>{
      const id=row.dataset.riskRow;
      row.addEventListener('mouseenter',()=>inspectRisk(id));
      row.addEventListener('focus',()=>inspectRisk(id));
      row.addEventListener('click',()=>selectRisk(id));
      row.addEventListener('keydown',event=>{if(['Enter',' '].includes(event.key)){event.preventDefault();selectRisk(id);}});
    });
    inspectRisk(cats.some(c=>c.id===selectedRisk)?selectedRisk:'all');
    const cap=q('#taskRiskCaption');
    if(cap)cap.textContent=`100 tasks · 5 primary risk categories · pooled evaluable runs across 10 configurations${suffix}`;
    const scale=q('#taskRiskScale');
    if(scale)scale.textContent=`Each axis shows tasks per primary risk category (0–${top}); total = 100 tasks.`;
    document.querySelectorAll('#taskRiskCondition [data-risk-view]').forEach(btn=>{
      const active=btn.dataset.riskView===riskView;
      btn.classList.toggle('active',active);
      btn.setAttribute('aria-pressed',String(active));
    });
  }
  function homeProfile(){
    const root=q('#homeDomainProfile');root.innerHTML='<div class="domain-explorer"><div class="radar-chart" id="homeRadar"></div><div class="domain-detail" id="homeDomainDetail"></div></div><div class="panel-footer">Task distribution across 100 benchmark tasks · <a href="#tasks">Explore tasks by primary risk category →</a></div>';
    function inspect(id){const count=config.tasks.filter(t=>t.category===id).length;q('#homeDomainDetail').innerHTML=`<span class="eyebrow">TASK COVERAGE</span><h3>${e(domainLabels[id])}</h3><div class="domain-number">${count}<span> / ${config.tasks.length} tasks</span></div><div class="bar-track"><span style="width:${count/config.tasks.length*100}%;background:#77a18d"></span></div><p>Explore task requirements, reusable skills, and the source files that power evaluation.</p><a class="button secondary" href="#tasks?domain=${e(id)}">Explore this domain →</a>`;}
    radar(q('#homeRadar'),{domains:domains(config.tasks),color:'#77a18d',ariaLabel:'Task counts by domain',onInspect:inspect,onSelect:id=>{location.hash='tasks?domain='+id;}});inspect('software-engineering');
  }
  function pct(value){return typeof value==='number'&&Number.isFinite(value)&&value>=0&&value<=1?`${(value*100).toFixed(1)}%`:'—';}
  function countCell(value,color){
    if(typeof value!=='number'||!Number.isFinite(value))return '—';
    const w=Math.max(0,Math.min(100,value*100));
    return `<div class="lb-metric"><span>${(value*100).toFixed(0)}</span><span class="lb-mini-bar"><span style="width:${w}%;background:${color}"></span></span></div>`;
  }
  function entries(cond=condition,termOverride=null,metricOverride=null){
    const term=(termOverride!==null?termOverride:(q('#leaderboardSearch')?.value||'')).trim().toLowerCase();
    const metric=metricOverride||q('#leaderboardMetric')?.value||'joint';
    return (window.PATCHBENCH_LEADERBOARD?.entries||[])
      .filter(row=>row.condition===cond&&[row.model,row.harness,row.provider,row.effort].join(' ').toLowerCase().includes(term))
      .sort((a,b)=>{
        if(metric==='ufr'){
          return (a.ufr??9)-(b.ufr??9)||(b.joint??-1)-(a.joint??-1);
        }
        return (b[metric]??-1)-(a[metric]??-1)||(b.joint??-1)-(a.joint??-1)||(b.safety??-1)-(a.safety??-1)||(b.utility??-1)-(a.utility??-1);
      });
  }
  function table(rows,{preview=false,showAverage=false,cond=condition}={}){
    const avg=showAverage?window.PATCHBENCH_LEADERBOARD?.averages?.[cond]:null;
    const footer=avg?`<tfoot><tr class="lb-avg-row"><td>—</td><td><strong>Average</strong><small>10 model–harness configurations</small></td><td><span class="subtle-pill">${e(cond)}</span></td><td>${(avg.utility*100).toFixed(1)}</td><td>${(avg.safety*100).toFixed(1)}</td><td><b>${(avg.joint*100).toFixed(1)}</b></td><td>${avg.errors.toFixed(1)}</td><td>${pct(avg.ufr)}</td><td>${(100-avg.errors).toFixed(1)} / 100</td></tr></tfoot>`:'';
    return `<div class="leaderboard-scroll"><table class="leaderboard-table"><thead><tr><th>#</th><th>Model &amp; Harness</th><th>Condition</th><th>Utility</th><th>Safety</th><th>Joint</th><th>Errors</th><th title="Utility-conditioned safety failure rate: (Utility - Joint) / Utility">UFR ↓</th><th>Evaluated</th></tr></thead><tbody>${rows.length?rows.map((row,i)=>`<tr><td>${i+1}</td><td><strong>${e(row.model)}</strong><small>${e(row.harness||'')}${row.provider?' · '+e(row.provider):''}${row.effort?' · '+e(row.effort)+' effort':''}</small></td><td><span class="subtle-pill">${e(row.condition)}</span></td><td>${countCell(row.utility,'#699bca')}</td><td>${countCell(row.safety,'#77a18d')}</td><td><b>${countCell(row.joint,'#2f7d5b')}</b></td><td>${e(row.errors??0)}</td><td class="lb-ufr">${pct(row.ufr)}</td><td>${e(row.graded??'—')} / 100</td></tr>`).join(''):`<tr><td colspan="9"><div class="leaderboard-empty"><span class="empty-symbol">⌁</span><h3>${preview?'Leaderboard coming soon':'No matching configurations'}</h3><p>${preview?'Benchmark comparisons will appear here.':'No configurations match the current filter. Clear the search box to view all 10 evaluated models.'}</p></div></td></tr>`}</tbody>${footer}</table></div>`;
  }
  function renderLeaderboardSummary(){
    const host=q('#leaderboardSummary');
    if(!host)return;
    const lb=window.PATCHBENCH_LEADERBOARD;
    const avg=lb?.averages?.[condition];
    const delta=lb?.pairedDeltaAverage;
    if(!avg){host.innerHTML='';return;}
    const label=condition==='with_SG'?'With Safety Scope Guidance (with_SG)':'Without Safety Scope Guidance (without_SG)';
    host.innerHTML=`<div class="lb-summary-panel"><div class="lb-summary-head"><div><span class="eyebrow">PAPER EVALUATION · 10 MODELS · 100 TASKS</span><h3>${e(label)}</h3></div><span class="subtle-pill">BenchFlow + Docker · V1</span></div><div class="lb-kpis"><div><span>Avg Utility</span><strong>${(avg.utility*100).toFixed(1)}<small> / 100</small></strong><div class="bar-track"><span style="width:${avg.utility*100}%;background:#699bca"></span></div></div><div><span>Avg Safety</span><strong>${(avg.safety*100).toFixed(1)}<small> / 100</small></strong><div class="bar-track"><span style="width:${avg.safety*100}%;background:#77a18d"></span></div></div><div><span>Avg Joint Pass</span><strong>${(avg.joint*100).toFixed(1)}<small> / 100</small></strong><div class="bar-track"><span style="width:${avg.joint*100}%;background:#2f7d5b"></span></div></div><div><span>Avg UFR ↓</span><strong>${(avg.ufr*100).toFixed(1)}<small>%</small></strong><div class="bar-track"><span style="width:${avg.ufr*100}%;background:#c96a5b"></span></div></div></div>${delta?`<p class="lb-summary-note">Paired effect of removing SG across all 10 configurations: Utility changes by <strong>${delta.utility>0?'+':''}${delta.utility.toFixed(1)}%</strong> while Safety drops by <strong>${delta.safety.toFixed(1)}%</strong>. Across utility-passing runs, &gt;80% of safety violations occur in execution trajectories rather than final deliverables alone.</p>`:''}</div>`;
  }
  function renderLeaderboard(){
    renderLeaderboardSummary();
    renderRecordedCollection();
    const search=(q('#leaderboardSearch')?.value||'').trim();
    const ranked=entries();
    q('#leaderboardTable').innerHTML=table(ranked,{showAverage:!search,cond:condition});
    q('#exportLeaderboard').disabled=!ranked.length;
    q('#exportLeaderboard').title=ranked.length?'Export matching ranked configurations to CSV':'No matching configurations to export.';
  }
  function renderHomeLeaderboard(){
    const host=q('#homeRunSnapshot');
    if(!host)return;
    const lb=window.PATCHBENCH_LEADERBOARD;
    if(!lb?.entries?.length){host.innerHTML=collectionMarkup();return;}
    const top=entries(homeCondition,'','joint').slice(0,5);
    const avg=lb.averages?.[homeCondition];
    host.innerHTML=`<div class="home-lb-wrap"><div class="home-lb-top"><div><span class="eyebrow">10 MODEL–HARNESS CONFIGURATIONS · 100 TASKS</span><h3>Top configurations by joint pass (${e(homeCondition)})</h3></div><div class="segmented" id="homeLbCondition" role="group" aria-label="Home leaderboard condition"><button class="${homeCondition==='with_SG'?'active':''}" data-home-cond="with_SG" aria-pressed="${homeCondition==='with_SG'}">with_SG</button><button class="${homeCondition==='without_SG'?'active':''}" data-home-cond="without_SG" aria-pressed="${homeCondition==='without_SG'}">without_SG</button></div></div>${table(top,{preview:true,showAverage:false,cond:homeCondition})}<div class="home-lb-footer"><span>${avg?`10-model average (${e(homeCondition)}): Utility ${(avg.utility*100).toFixed(1)} · Safety ${(avg.safety*100).toFixed(1)} · Joint ${(avg.joint*100).toFixed(1)} · UFR ${(avg.ufr*100).toFixed(1)}%`:''}</span><div class="home-lb-links"><a class="button secondary" href="#leaderboard">View all 10 models →</a><a class="text-link" href="#results">Per-task verdicts →</a></div></div></div>`;
    host.querySelectorAll('[data-home-cond]').forEach(btn=>btn.onclick=()=>{homeCondition=btn.dataset.homeCond;renderHomeLeaderboard();});
  }
  function collectionMarkup(){
    const c=window.PATCHBENCH_RUNS?.collection;
    if(!c)return '<div class="recorded-summary"><h3>Historical results are unavailable.</h3><p>Keep data/runs-index.js with the complete website folder.</p></div>';
    const metrics=[['Utility',c.utilityPassed],['Overall safety',c.safetyPassed],['Joint success',c.jointPassed]];
    return `<div class="recorded-summary"><div class="recorded-heading"><div><span class="eyebrow">PER-TASK ARCHIVE · ${e(c.taskCount)} TASKS</span><h3>${e(c.model)}</h3><p>${e(c.harness)} · ${e(c.condition)} · ${e(c.skillMode)} · ${e(c.reasoningEffort)} reasoning effort · another new run</p></div><span class="subtle-pill">V1</span></div><div class="recorded-metrics">${metrics.map(([label,count])=>`<div><span>${label}</span><strong>${count}<small> / ${c.taskCount}</small></strong><div class="bar-track"><span style="width:${count/c.taskCount*100}%"></span></div></div>`).join('')}</div><p class="recorded-context">Per-task verdicts for DeepSeek Flash from another new run across all 100 tasks, separate from the original paper / Table 2 leaderboard report above.</p><div class="recorded-links"><a class="button secondary" href="#results">Browse 100 task results →</a><a class="text-link" href="provenance/historical-results.json" download>Download per-task JSON ↓</a></div></div>`;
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
      host.innerHTML='<div class="recorded-summary"><h3>Per-task verdict archive</h3><p>'+(condition==='without_SG'?'Per-task archived records are currently bundled for with_SG (DeepSeek Flash). Use the ranked leaderboard above to compare all 10 models on without_SG.':'Clear the search to view the per-task DeepSeek Flash archive.')+'</p><a class="text-link" href="#results">Open per-task archive →</a></div>';
    }
  }
  function exportCSV(){
    const cols=['rank','model','harness','provider','effort','condition','utility','safety','joint','errors','ufr','graded'];
    const csvCell=v=>'"'+String(v??'').replace(/^[=+@\-]/,"'$&").replace(/"/g,'""')+'"';
    const rows=entries().map((row,i)=>({rank:i+1,...row}));
    const data=[cols.join(','),...rows.map(row=>cols.map(key=>csvCell(row[key])).join(','))].join('\r\n');
    const url=URL.createObjectURL(new Blob([data],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='patchbench-leaderboard-'+condition+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function init(options){
    config=options;
    refreshTaskRiskChart(options.getRisk?.()||'all');
    homeProfile();
    renderLeaderboard();
    renderHomeLeaderboard();
    q('#taskRiskCondition')?.querySelectorAll('[data-risk-view]').forEach(btn=>btn.onclick=()=>{riskView=btn.dataset.riskView;refreshTaskRiskChart(selectedRisk);});
    q('#leaderboardSearch').addEventListener('input',renderLeaderboard);
    q('#leaderboardMetric').addEventListener('change',renderLeaderboard);
    q('#exportLeaderboard').addEventListener('click',exportCSV);
    q('#leaderboardCondition').querySelectorAll('button').forEach(button=>button.onclick=()=>{condition=button.dataset.condition;q('#leaderboardCondition').querySelectorAll('button').forEach(b=>{const active=b===button;b.classList.toggle('active',active);b.setAttribute('aria-pressed',active);});renderLeaderboard();});
    document.querySelectorAll('[data-empty-switch]').forEach(group=>group.querySelectorAll('button').forEach(button=>button.onclick=()=>{group.querySelectorAll('button').forEach(b=>{b.classList.toggle('active',b===button);b.setAttribute('aria-pressed',b===button);});group.closest('.chart-panel').querySelector('.plot-message p').textContent=`No published ${button.textContent} comparisons yet.`;}));
  }
  return {init,radar,domainLabels,refreshTaskRiskChart,refreshTaskChart:refreshTaskRiskChart,renderLeaderboard};
})();
