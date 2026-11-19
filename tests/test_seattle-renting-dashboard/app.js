(()=>{
 'use strict';
 const data=window.ZORI_DATA;
 const $=id=>document.getElementById(id);
 if(!data?.dates?.length || !data?.locations?.length){document.body.innerHTML='<p style="padding:40px;font:16px sans-serif">The bundled rental dataset could not be loaded. Keep the data/ folder alongside index.html.</p>';return;}
 const locs=data.locations, dates=data.dates;
 const byZip=new Map(locs.map(r=>[r.zip,r]));
 const colors=['#15916f','#e39c55','#7b76c8','#e17a89'];
 const state={county:'All',city:'All',month:dates.length-1,budget:6000,selected:['98103','98052','98004'].filter(z=>byZip.has(z)),metric:'rent',range:36,ranking:'low',tableSearch:'',sort:'rent',sortDirection:1};
 const fmtUSD=x=>x==null?'N/A':new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(x);
 const fmtPct=x=>x==null?'—':`${x>0?'+':''}${x.toFixed(1)}%`;
 const fmtDate=i=>{const s=dates[i];return new Date(s.slice(0,7)+'-15T12:00:00Z').toLocaleString('en-US',{month:'short',year:'numeric',timeZone:'UTC'});};
 const fmtDateShort=i=>{const s=dates[i];return new Date(s.slice(0,7)+'-15T12:00:00Z').toLocaleString('en-US',{month:'short',year:'2-digit',timeZone:'UTC'});};
 const htmlEsc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const rent=(r,i=state.month)=>{const v=r?.rents?.[i];return typeof v==='number'&&Number.isFinite(v)?v:null;};
 const yoy=(r,i=state.month)=>{const a=rent(r,i),b=rent(r,i-12);return a!=null&&b!=null&&b!==0?(a/b-1)*100:null;};
 const median=a=>{if(!a.length)return null;const b=[...a].sort((x,y)=>x-y);return b.length%2?b[(b.length-1)/2]:(b[b.length/2-1]+b[b.length/2])/2;};
 const filtered=()=>locs.filter(r=>(state.county==='All'||r.county===state.county)&&(state.city==='All'||r.city===state.city)&&(rent(r)!=null&&rent(r)<=state.budget));
 let toastTimer;
 const toast=text=>{const el=$('toast');el.textContent=text;el.classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('visible'),2500);};
 function boot(){
   $('monthSelect').innerHTML=dates.map((_,i)=>`<option value="${i}">${fmtDate(i)}</option>`).reverse().join('');
   $('monthSelect').value=state.month;
   $('heroDate').textContent=fmtDate(state.month).toUpperCase();
   $('zipOptions').innerHTML=locs.map(r=>`<option value="${htmlEsc(r.zip)}">${htmlEsc(r.city)} · ${htmlEsc(r.county)} County</option>`).join('');
   rebuildCities();bind();render();
 }
 function rebuildCities(){
   const set=locs.filter(r=>state.county==='All'||r.county===state.county);
   const cities=[...new Set(set.map(r=>r.city))].sort((a,b)=>a.localeCompare(b));
   if(state.city!=='All'&&!cities.includes(state.city))state.city='All';
   $('citySelect').innerHTML='<option value="All">All cities</option>'+cities.map(x=>`<option value="${htmlEsc(x)}">${htmlEsc(x)}</option>`).join('');
   $('citySelect').value=state.city;
 }
 function bind(){
   $('mobileFilterToggle').addEventListener('click',()=>{const side=$('sidebar');side.classList.toggle('mobile-open');$('mobileFilterToggle').textContent=side.classList.contains('mobile-open')?'✕ Close filters':'⚙ Filters';});
   $('countySelect').addEventListener('change',e=>{state.county=e.target.value;rebuildCities();render();});
   $('citySelect').addEventListener('change',e=>{state.city=e.target.value;render();});
   $('monthSelect').addEventListener('change',e=>{state.month=+e.target.value;render();});
   $('budgetRange').addEventListener('input',e=>{state.budget=+e.target.value;render();});
   $('resetFilters').addEventListener('click',()=>{state.county='All';state.city='All';state.month=dates.length-1;state.budget=6000;state.tableSearch='';$('countySelect').value='All';$('monthSelect').value=state.month;$('budgetRange').value=6000;$('tableSearch').value='';rebuildCities();render();toast('Filters reset');});
   $('addZipBtn').addEventListener('click',addFromSearch);
   $('zipInput').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();addFromSearch();}});
   $('selectedChips').addEventListener('click',e=>{const b=e.target.closest('button[data-remove]');if(!b)return;state.selected=state.selected.filter(z=>z!==b.dataset.remove);render();});
   $('chartMetric').addEventListener('click',e=>{const b=e.target.closest('button[data-metric]');if(!b)return;state.metric=b.dataset.metric;renderChart();document.querySelectorAll('#chartMetric button').forEach(x=>x.classList.toggle('is-on',x===b));});
   $('chartRange').addEventListener('click',e=>{const b=e.target.closest('button[data-range]');if(!b)return;state.range=b.dataset.range==='all'?'all':+b.dataset.range;renderChart();document.querySelectorAll('#chartRange button').forEach(x=>x.classList.toggle('is-on',x===b));});
   $('heatmap').addEventListener('click',e=>{const b=e.target.closest('button[data-zip]');if(!b || b.disabled)return;addZip(b.dataset.zip);});
   $('ranking').addEventListener('click',e=>{const b=e.target.closest('[data-zip]');if(b)addZip(b.dataset.zip);});
   $('rankLow').addEventListener('click',()=>{state.ranking='low';renderRankings();});
   $('rankHigh').addEventListener('click',()=>{state.ranking='high';renderRankings();});
   $('tableSearch').addEventListener('input',e=>{state.tableSearch=e.target.value.toLowerCase().trim();renderTable();});
   $('tableBody').addEventListener('click',e=>{const tr=e.target.closest('tr[data-zip]');if(tr)addZip(tr.dataset.zip);});
   document.querySelectorAll('.directory-table th[data-sort]').forEach(el=>el.addEventListener('click',()=>{if(state.sort===el.dataset.sort)state.sortDirection*=-1;else{state.sort=el.dataset.sort;state.sortDirection=(['zip','city','county'].includes(state.sort)?1:-1);}renderTable();}));
   $('downloadCsv').addEventListener('click',exportCsv);
   const navs=[...document.querySelectorAll('.nav-link')];navs.forEach(a=>a.addEventListener('click',()=>{navs.forEach(x=>x.classList.remove('active'));a.classList.add('active');}));
 }
 function addFromSearch(){
   const raw=$('zipInput').value.trim();if(!raw)return;
   const cleaned=raw.match(/\b\d{5}\b/)?.[0];
   const r=byZip.get(cleaned);
   if(r){addZip(r.zip);$('zipInput').value='';return;}
   const city=locs.find(x=>x.city.toLowerCase()===raw.toLowerCase())?.city||locs.find(x=>x.city.toLowerCase().includes(raw.toLowerCase()))?.city;
   if(city){state.county='All';state.city=city;$('countySelect').value='All';rebuildCities();$('zipInput').value='';render();toast('Filtered to '+city+' ZIP codes');return;}
   toast('No matching Seattle-area ZIP or city in the data');
 }
 function addZip(zip){
   if(state.selected.includes(zip)){toast(`${zip} is already in the comparison`);return;}
   if(state.selected.length>=4){toast('You can compare up to four ZIP codes. Remove one first.');return;}
   state.selected.push(zip);render();toast(`Added ${zip} to comparison`);
 }
 function render(){
   $('heroDate').textContent=fmtDate(state.month).toUpperCase();$('tileMonth').textContent=fmtDate(state.month).toUpperCase();
   $('budgetText').textContent=state.budget===6000?'Any price':fmtUSD(state.budget);
   renderStats();renderChips();renderChart();renderComparison();renderTiles();renderRankings();renderTable();
 }
 function renderStats(){
   const set=filtered();const values=set.map(r=>rent(r)).filter(x=>x!=null);const changes=set.map(r=>yoy(r)).filter(x=>x!=null);
   const cheap=set.reduce((min,r)=>min==null||rent(r)<rent(min)?r:min,null);
   $('statMedian').textContent=fmtUSD(median(values));
   $('statMedianSub').textContent=`Across ${values.length} available ZIPs · ${fmtDate(state.month)}`;
   const mc=median(changes);$('statGrowth').textContent=fmtPct(mc);$('statGrowth').className='stat-value '+(mc==null?'':mc<0?'growth-negative':'growth-positive');
   $('statGrowthSub').textContent=changes.length?`Median of ${changes.length} ZIP-level annual changes`:'Not enough 12-month data';
   $('statLowest').textContent=cheap?fmtUSD(rent(cheap)):'—';$('statLowestSub').textContent=cheap?`${cheap.zip} · ${cheap.city}`:'No matching ZIP codes';
   $('statZips').textContent=set.length.toString();$('statZipsSub').textContent=state.county==='All'?'Across 3 counties':`${state.county} County`;
 }
 function renderChips(){
   $('selectedChips').innerHTML=state.selected.length?state.selected.map((z,i)=>{const r=byZip.get(z);return `<div class="selection-chip"><span class="chip-color" style="background:${colors[i]}"></span>${htmlEsc(z)} · ${htmlEsc(r.city)}<button title="Remove ${htmlEsc(z)}" aria-label="Remove ${htmlEsc(z)}" data-remove="${z}">×</button></div>`;}).join(''):'<span style="font-size:11px;color:#8ca599;padding:7px 0">No ZIP codes selected. Search above or choose a ZIP tile.</span>';
 }
 const svgEscape=htmlEsc;
 function renderChart(){
   const svg=$('trendChart'),w=820,h=330,L=59,T=16,R=21,B=37,innerW=w-L-R,innerH=h-T-B;
   const last=state.month;
   const first=state.range==='all'?0:Math.max(0,last-state.range+1);
   const x=i=>L+(i-first)*innerW/Math.max(1,last-first);
   const selected=state.selected.map(z=>byZip.get(z)).filter(Boolean);
   const values=[];
   const series=selected.map((r,s)=>{
     const baseIndex=(()=>{for(let i=first;i<=last;i++)if(rent(r,i)!=null)return i;return null;})();
     const base=baseIndex==null?null:rent(r,baseIndex);
     const vals=[];
     for(let i=first;i<=last;i++){
       const v=state.metric==='rent'?rent(r,i):state.metric==='change'?yoy(r,i):(base&&rent(r,i)!=null?rent(r,i)/base*100:null);
       vals.push([i,v]);if(v!=null&&Number.isFinite(v))values.push(v);
     }
     return {r,vals,color:colors[s]};
   });
   let min=values.length?Math.min(...values):0, max=values.length?Math.max(...values):100;
   if(min===max){min-=20;max+=20;}
   const pad=(max-min)*.1;min-=pad;max+=pad;
   if(state.metric==='rent'){const step=(max-min)>2500?500:250;min=Math.floor(Math.max(0,min)/step)*step;max=Math.ceil(max/step)*step;}
   else{const step=(max-min)>50?20:5;min=Math.floor(min/step)*step;max=Math.ceil(max/step)*step;}
   const y=v=>T+(max-v)/(max-min)*innerH;
   let output='';
   for(let n=0;n<=4;n++){
     const v=max-(max-min)*n/4;const yy=T+(innerH)*n/4;
     output+=`<line x1="${L}" y1="${yy}" x2="${w-R}" y2="${yy}" stroke="#e8efe9" stroke-width="1"/><text x="${L-10}" y="${yy+4}" text-anchor="end" fill="#8da298" font-size="11" font-family="inherit">${state.metric==='rent'?'$'+Math.round(v).toLocaleString('en-US'):state.metric==='indexed'?Math.round(v).toString():Math.round(v)+'%'}</text>`;
   }
   const numTicks=Math.min(6,last-first+1);
   for(let k=0;k<numTicks;k++){
     const idx=Math.round(first+(last-first)*(numTicks===1?0:k/(numTicks-1)));
     output+=`<text x="${x(idx)}" y="${h-7}" text-anchor="middle" font-size="10" fill="#91a59b">${svgEscape(fmtDateShort(idx))}</text>`;
   }
   for(const s of series){
     let path='',active=false;
     for(const [i,v] of s.vals){if(v==null){active=false;continue;}path+=(active?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1)+' ';active=true;}
     output+=`<path d="${path}" fill="none" stroke="${s.color}" stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`;
     const ends=s.vals.filter(a=>a[1]!=null);if(ends.length){const [i,v]=ends[ends.length-1];output+=`<circle cx="${x(i)}" cy="${y(v)}" r="4.3" fill="white" stroke="${s.color}" stroke-width="2.7" vector-effect="non-scaling-stroke"/>`;}
   }
   if(!series.length)output+=`<text x="410" y="165" fill="#9eb0a4" font-size="14" text-anchor="middle">Select a ZIP code to see rental history</text>`;
   output+=`<line id="hoverLine" x1="0" y1="${T}" x2="0" y2="${h-B}" stroke="#8daf9f" stroke-width="1" stroke-dasharray="4 4" style="display:none;pointer-events:none"/>`;
   output+=`<rect x="${L}" y="${T}" width="${innerW}" height="${innerH}" fill="transparent" id="chartOverlay" style="cursor:crosshair"/>`;
   svg.innerHTML=output;
   $('chartPeriod').textContent=`${fmtDate(first)} – ${fmtDate(last)} · ${dates.length} months in full dataset`;
   const overlay=$('chartOverlay');const hover=$('chartHover'),line=$('hoverLine');
   overlay.addEventListener('pointermove',e=>{
     if(!selected.length)return;
     const rect=svg.getBoundingClientRect(),mouse=(e.clientX-rect.left)/rect.width*w;
     const idx=Math.max(first,Math.min(last,Math.round(first+(mouse-L)/innerW*(last-first))));
     const points=series.map(s=>({r:s.r,color:s.color,v:s.vals[idx-first][1]}));
     const format=v=>v==null?'N/A':state.metric==='rent'?fmtUSD(v):state.metric==='indexed'?v.toFixed(1):fmtPct(v);
     hover.innerHTML=`<strong>${fmtDate(idx)}</strong>`+points.map(p=>`<div class="tooltip-row"><span><i class="tooltip-dot" style="background:${p.color}"></i>${htmlEsc(p.r.zip)}</span><b>${format(p.v)}</b></div>`).join('');
     const leftPx=Math.min(rect.width-173,Math.max(3,(x(idx)/w)*rect.width+8));
     hover.style.left=leftPx+'px';hover.style.top=Math.max(8,((e.clientY-rect.top)/rect.height)*$('trendChart').clientHeight-40)+'px';hover.hidden=false;
     const xx=x(idx);line.setAttribute('x1',xx);line.setAttribute('x2',xx);line.style.display='block';
   });
   overlay.addEventListener('pointerleave',()=>{hover.hidden=true;line.style.display='none';});
 }
 function renderComparison(){
   const set=state.selected.map(z=>byZip.get(z)).filter(Boolean).filter(r=>rent(r)!=null);
   const dest=$('comparisonCard');if(!set.length){dest.innerHTML='<div class="compare-hero"><div class="compare-kicker">GET STARTED</div><div class="compare-large">Add a ZIP</div><div class="compare-muted">Choose one or more ZIP codes in the search box, tiles, rankings, or directory.</div></div>';return;}
   const sorted=[...set].sort((a,b)=>rent(a)-rent(b));const low=sorted[0],high=sorted[sorted.length-1],spread=rent(high)-rent(low);
   dest.innerHTML=`<div class="compare-hero"><div class="compare-kicker">${set.length===1?'SELECTED TYPICAL RENT':'MONTHLY PRICE SPREAD'}</div><div class="compare-large">${fmtUSD(set.length===1?rent(low):spread)}</div><div class="compare-muted">${set.length===1?'Add another location to compare rental costs.':`Between ${htmlEsc(low.zip)} and ${htmlEsc(high.zip)} · ${fmtUSD(spread*12)} annualized difference`}</div></div><div class="compare-items">${state.selected.map((zip,i)=>{const r=byZip.get(zip);const v=rent(r);return `<div class="compare-item"><span class="dot" style="background:${colors[i]}"></span><div class="compare-item-label"><strong>${htmlEsc(r.zip)} · ${htmlEsc(r.city)}</strong><small>${htmlEsc(r.county)} County · ${fmtPct(yoy(r))} year over year</small></div><div class="compare-item-price">${fmtUSD(v)}</div></div>`;}).join('')}</div>`;
 }
 function renderTiles(){
   const set=locs.filter(r=>state.county==='All'||r.county===state.county).filter(r=>state.city==='All'||r.city===state.city);
   const prices=locs.map(r=>rent(r)).filter(v=>v!=null).sort((a,b)=>a-b);const lo=prices[Math.floor(prices.length*.08)]??0,hi=prices[Math.floor(prices.length*.92)]??1;
   const groups=['King','Snohomish','Pierce'].filter(c=>state.county==='All'||state.county===c);
   let output='';
   for(const county of groups){
     const rs=set.filter(r=>r.county===county).sort((a,b)=>a.zip.localeCompare(b.zip));
     if(!rs.length)continue;
     const tiles=rs.map(r=>{const val=rent(r);const t=Math.min(1,Math.max(0,(val-lo)/(hi-lo||1)));const light=87-t*62;const sat=32+t*13;const color=`hsl(${158-t*9} ${sat}% ${light}%)`;const dim=val==null||val>state.budget;const selected=state.selected.includes(r.zip);return `<button class="zip-tile ${dim?'dimmed':''} ${selected?'selected':''}" data-zip="${r.zip}" style="background:${color}" ${dim?'disabled':''} title="${htmlEsc(r.zip)} · ${htmlEsc(r.city)} · ${fmtUSD(val)} / mo" aria-label="Compare ${htmlEsc(r.zip)} ${htmlEsc(r.city)} typical rent ${fmtUSD(val)}"></button>`;}).join('');
     output+=`<div class="county-row"><div class="county-title">${county}<span style="display:block;color:#b4c3b9;font-size:9px;margin-top:3px">${rs.length} ZIPs</span></div><div class="county-grid">${tiles}</div></div>`;
   }
   $('heatmap').innerHTML=output||'<div style="padding:25px;text-align:center;color:#96ac9b">No ZIP codes match these filters.</div>';
 }
 function renderRankings(){
   const el=$('ranking');$('rankLow').classList.toggle('on',state.ranking==='low');$('rankHigh').classList.toggle('on',state.ranking==='high');
   const set=filtered().sort((a,b)=>state.ranking==='low'?rent(a)-rent(b):rent(b)-rent(a));
   const max=Math.max(1,...set.map(r=>rent(r)));
   el.innerHTML=set.map((r,i)=>`<div class="rank-row" data-zip="${r.zip}" title="Add ${htmlEsc(r.zip)} to comparison"><span class="rank-no">${String(i+1).padStart(2,'0')}</span><div class="rank-info"><strong>${htmlEsc(r.zip)}</strong><small>${htmlEsc(r.city)}</small></div><div class="rank-bar"><i style="width:${Math.min(100,Math.round(rent(r)/max*100))}%"></i></div><div class="rank-price">${fmtUSD(rent(r))}</div></div>`).join('')||'<div style="padding:20px;color:#9bac9e">No ZIP codes found.</div>';
 }
 function sparkline(r){
   const range=Array.from({length:Math.min(24,state.month+1)},(_,i)=>rent(r,state.month-Math.min(23,state.month)+i));
   const nums=range.filter(x=>x!=null);if(nums.length<2)return '—';
   const min=Math.min(...nums),max=Math.max(...nums);const span=Math.max(1,max-min);
   const points=range.map((v,i)=>v==null?null:`${(i/(range.length-1)*85).toFixed(1)},${(20-(v-min)/span*17-1).toFixed(1)}`).filter(Boolean).join(' ');
   return `<svg class="sparkline" viewBox="0 0 85 20"><polyline points="${points}" fill="none" stroke="${nums.at(-1)>=nums[0]?'#5eac89':'#55a3a0'}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" /></svg>`;
 }
 function tableSet(){
   const q=state.tableSearch;
   return filtered().filter(r=>!q||r.zip.includes(q)||r.city.toLowerCase().includes(q)||r.county.toLowerCase().includes(q)).sort((a,b)=>{
     let av=state.sort==='rent'?rent(a):state.sort==='growth'?yoy(a):a[state.sort],bv=state.sort==='rent'?rent(b):state.sort==='growth'?yoy(b):b[state.sort];
     if(av==null)return 1;if(bv==null)return -1;
     const cmp=typeof av==='number'?av-bv:String(av).localeCompare(String(bv));return cmp*state.sortDirection;
   });
 }
 function renderTable(){
   const rows=tableSet();
   $('tableCount').textContent=`Showing ${rows.length} of ${locs.length} ZIP codes`;
   $('tableBody').innerHTML=rows.map(r=>{const g=yoy(r);return `<tr data-zip="${r.zip}" class="${state.selected.includes(r.zip)?'is-selected':''}"><td><strong class="zip-code">${htmlEsc(r.zip)}</strong></td><td>${htmlEsc(r.city)}</td><td>${htmlEsc(r.county)}</td><td class="rent-cell">${fmtUSD(rent(r))}</td><td><span class="pill-change ${g==null?'none':g>0?'up':'down'}">${fmtPct(g)}</span></td><td>${sparkline(r)}</td><td><button class="table-add" aria-label="Add ${r.zip} to comparison">+</button></td></tr>`;}).join('')||'<tr><td colspan="7" style="text-align:center;padding:29px;color:#9bac9d">No matching ZIP codes.</td></tr>';
 }
 function exportCsv(){
   const csv=[['ZIP','City','County','Month','ZORI (USD)','Annual change (%)'],...tableSet().map(r=>[r.zip,r.city,r.county,dates[state.month],rent(r)?.toFixed(2)??'',yoy(r)?.toFixed(2)??''])].map(row=>row.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\r\n');
   const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8;'}));
   const a=document.createElement('a');a.href=url;a.download=`seattle_zori_zip_summary_${dates[state.month]}.csv`;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
   toast('Filtered summary CSV downloaded');
 }
 boot();
})();
