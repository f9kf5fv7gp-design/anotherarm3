/* Separate phone shell. Views and all actions use the existing app.js and API.
   No browser storage, offline copies, or device identification is introduced. */
(() => {
 'use strict';
 const mode=window.matchMedia('(max-width: 767px), (max-width: 1024px) and (pointer: coarse) and (hover: none)');
 const root=document.documentElement, main=document.getElementById('main');
 const icons={
  help:'<path d="M12 21s-8-4.7-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 6.3-8 11-8 11Z"/><path d="M9 12h6m-3-3v6"/>',
  map:'<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3Z"/><path d="M9 3v15m6-12v15"/>',
  action:'<path d="M4 4h16v13H9l-5 4V4Z"/><path d="M8 8h8m-8 4h5"/>',
  learn:'<path d="M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1Zm0 0v14"/>',
  back:'<path d="m15 18-6-6 6-6"/>'
 };
 const icon=name=>'<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+icons[name]+'</svg>';
 const groups={
  help:[['help','Overview'],['compass','Compass'],['medical','Care'],['rights','Rights'],['resources','Resources']],
  map:[['map','Map'],['dossiers','Circles'],['explore','Overview'],['analysis','Filters'],['transparency','Monthly reports'],['method','Methodology']],
  action:[['action','Overview'],['report','Report'],['track','Track receipt'],['reports','Reports'],['petitions','Petitions'],['accountability','Accountability'],['admin','Admin']],
  learn:[['learn','Overview'],['academy','Academy'],['simulator','Scenarios'],['about','About']]
 };
 const names={help:'Help',compass:'Crisis Compass',medical:'Medical care',rights:'Legal information',resources:'Resources',map:'Circle map',explore:'Data observatory',analysis:'Statistics',dossiers:'Circle directory',dossier:'Circle dossier',transparency:'Transparency',method:'Methodology',action:'Civic action',report:'Report demo',reports:'Report overview',track:'Track receipt',petitions:'Petitions',accountability:'Accountability',learn:'Learn',academy:'Consent academy',simulator:'Scenarios',about:'About',admin:'Administration'};
 const parents={compass:'help',medical:'help',rights:'help',resources:'help',dossier:'dossiers',dossiers:'map',explore:'map',analysis:'map',transparency:'map',method:'map',report:'action',reports:'action',track:'action',petitions:'action',accountability:'action',academy:'learn',simulator:'learn',about:'learn',admin:'action'};
 let current=null, directoryQuery='', zoom=1, mapPan=[0,0], lastMapTouch=0;
 const shell=document.createElement('div');shell.className='phone-only phone-header';
 shell.innerHTML='<div class="phone-top"><a class="phone-back" href="#help" aria-label="Back to section">'+icon('back')+'</a><a class="phone-brand" href="#help" aria-label="Another ARM home">Another ARM<span>.</span></a><span class="phone-screen-name"></span></div><div class="phone-staging"><span class="phone-dot" aria-hidden="true"></span> PRIVATE PILOT <span>Fictional data only</span></div>';
 document.body.insertBefore(shell,main);
 const tabs=document.createElement('nav');tabs.className='phone-only phone-tabs';tabs.setAttribute('aria-label','Phone primary navigation');
 tabs.innerHTML=[['help','Help'],['map','Map'],['action','Action'],['learn','Learn']].map(([id,label])=>'<a href="#'+id+'" data-phone-tab="'+id+'"><span class="phone-tab-icon">'+icon(id)+'</span><span>'+label+'</span></a>').join('');
 document.body.append(tabs);
 function updateMode(){
  root.classList.toggle('arm-phone',mode.matches);
  if(!mode.matches){root.classList.remove('phone-keyboard');}
  else{const nav=main.querySelector('.phone-context'),active=nav?.querySelector('.selected');if(active)nav.scrollLeft=Math.max(0,active.offsetLeft-nav.offsetLeft-12);}
 }
 mode.addEventListener('change',updateMode);updateMode();
 function keyboard(){
  if(!mode.matches)return;
  const editing=document.activeElement?.matches('input:not([type=checkbox]),textarea,select');
  const shrunk=window.visualViewport && window.innerHeight-window.visualViewport.height>140;
  root.classList.toggle('phone-keyboard',Boolean(editing&&shrunk));
 }
 window.visualViewport?.addEventListener('resize',keyboard);
 document.addEventListener('focusin',keyboard);document.addEventListener('focusout',()=>setTimeout(keyboard,0));
 function updateChrome(page,route,group){
  const detail=page==='map'&&route.startsWith('circle/');
  const parent=detail?'map':parents[page];
  const back=shell.querySelector('.phone-back');back.hidden=!parent;back.href='#'+(parent||'help');
  shell.querySelector('.phone-screen-name').textContent=names[page]||'Another ARM';
  const tab=page==='admin'?'action':group;
  tabs.querySelectorAll('[data-phone-tab]').forEach(el=>{
   const active=el.dataset.phoneTab===tab;el.classList.toggle('selected',active);
   if(active)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');
  });
 }
 function contextNav(page,route,group){
  group=page==='admin'?'action':group;
  const items=groups[group];if(!items)return;
  if(page===group){sectionLanding(group);return;}
  const nav=document.createElement('nav');nav.className='phone-only phone-context';nav.setAttribute('aria-label',names[group]+' section navigation');
  for(const [id,label] of items){
   const a=document.createElement('a');a.href=id==='admin'?'/admin':'#'+id;a.textContent=label;
   if(id===page||(page==='dossier'&&id==='dossiers')){a.className='selected';a.setAttribute('aria-current','page');}
   nav.append(a);
  }
  main.prepend(nav);
  if(mode.matches){const active=nav.querySelector('.selected');if(active)nav.scrollLeft=Math.max(0,active.offsetLeft-nav.offsetLeft-12);}
 }
 const shortcuts={
  map:[['dossiers','01','Circle dossiers','30 local records'],['explore','02','Data overview','Historical & local totals'],['analysis','03','Advanced statistics','Compare and filter'],['transparency','04','Transparency','Monthly downloads'],['method','05','Methodology','Understand the data']],
  action:[['report','01','Create a report','Fictional test only'],['track','02','Track a receipt','Check review status'],['reports','03','Report overview','Aggregate counts'],['petitions','04','Petitions','Propose and vote'],['accountability','05','Accountability','Institutional notices']]
 };
 function sectionLanding(group){
  if(group==='map'||group==='action'){
   const box=document.createElement('section');box.className='phone-only phone-section-hub';box.setAttribute('aria-label',names[group]+' tools');
   box.innerHTML='<div class="phone-hub-heading"><span>'+ (group==='map'?'02 / OBSERVATORY':'03 / CIVIC ACTION') +'</span><span>SELECT A SERVICE</span></div><div class="phone-service-grid">'+shortcuts[group].map(([id,n,title,desc],i)=>'<a class="phone-service '+(i===0?'phone-service-lead':'')+'" href="#'+id+'"><span class="phone-service-index">'+n+' <span aria-hidden="true">↗</span></span><strong>'+title+'</strong><small>'+desc+'</small></a>').join('')+'</div>'+(group==='action'?'<a class="phone-admin-link" href="/admin"><span>Restricted / Administration</span><span aria-hidden="true">↗</span></a>':'');
   const hero=main.querySelector('.page-head');if(hero)hero.after(box);else main.prepend(box);
  }
 }
 function directory(){
  const list=main.querySelector('.index-grid');if(!list)return;
  const box=document.createElement('div');box.className='phone-only phone-search';
  box.innerHTML='<label for="phone-circle-search">Find a circle</label><input id="phone-circle-search" type="search" placeholder="Name or circle ID" autocomplete="off"><small role="status" aria-live="polite"></small>';
  list.before(box);
  const field=box.querySelector('input'),status=box.querySelector('small');
  function apply(){directoryQuery=field.value;const q=directoryQuery.trim().toLowerCase();let n=0;list.querySelectorAll('.index-link').forEach(a=>{const show=a.textContent.toLowerCase().includes(q);a.classList.toggle('phone-search-hidden',!show);if(show)n++});status.textContent=n+(n===1?' circle':' circles');}
  field.value=directoryQuery;field.addEventListener('input',apply);apply();
 }
 function labelTables(){
  for(const table of main.querySelectorAll('.table-wrap table')){
   const columns=[...table.querySelectorAll('thead th')].map(t=>t.textContent);
   for(const row of table.querySelectorAll('tbody tr'))[...row.cells].forEach((td,i)=>td.dataset.phoneLabel=columns[i]||'');
  }
 }
 function mapTools(){
  const panel=main.querySelector('.map-panel');if(!panel)return;
  const bar=document.createElement('div');bar.className='phone-only phone-map-tools';
  bar.innerHTML='<span>Map scale</span><button type="button" aria-label="Zoom out">−</button><output aria-live="polite"></output><button type="button" aria-label="Zoom in">+</button><button type="button" aria-label="Reset map scale">Reset</button>';
  panel.before(bar);const [minus,plus,reset]=bar.querySelectorAll('button'),readout=bar.querySelector('output');
  function apply(){panel.classList.remove('phone-zoom-2','phone-zoom-3');if(zoom>1)panel.classList.add('phone-zoom-'+zoom);readout.textContent=zoom+'×';minus.disabled=zoom===1;plus.disabled=zoom===3;}
  minus.onclick=()=>{zoom=Math.max(1,zoom-1);apply()};plus.onclick=()=>{zoom=Math.min(3,zoom+1);apply()};reset.onclick=()=>{zoom=1;mapPan=[0,0];apply();panel.scrollTo(0,0);};
  panel.addEventListener('scroll',()=>{if(mode.matches){mapPan=[panel.scrollLeft,panel.scrollTop];lastMapTouch=Date.now();}},{passive:true});
  panel.addEventListener('pointerdown',()=>{lastMapTouch=Date.now();},{passive:true});
  apply();if(mode.matches)panel.scrollTo(...mapPan);
 }
 window.ARMPhone={
  afterRender(page,route,group){
   const changed=current!==route;
   if(changed){directoryQuery='';zoom=1;mapPan=[0,0];}
   // Augment shared DOM only; desktop CSS never responds to the phone classes.
   main.dataset.phonePage=page;updateChrome(page,route,group);
   contextNav(page,route,group);labelTables();
   if(page==='dossiers')directory();
   if(page==='map')mapTools();
   if(changed&&current!==null&&mode.matches){const h=main.querySelector('h1');if(h){h.tabIndex=-1;h.focus({preventScroll:true});}}
   current=route;
  },
  isInteracting(){return mode.matches&&(Date.now()-lastMapTouch<20000||Boolean(document.activeElement?.closest('.phone-map-tools,.phone-search')));}
 };
})();
