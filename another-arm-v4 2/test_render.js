// Optional Node render smoke test. This checks generated markup, not browser layout.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const base=process.argv[2]||'http://127.0.0.1:8000';
const source=fs.readFileSync('public/app.js','utf8');
(async()=>{
  const pilot=await (await fetch(base+'/api/pilot')).json();
  for(const route of ['help','compass','report','reports','track','map','circle/BLR-012','explore','dossiers','dossier/BLR-042','analysis','transparency','academy','action','petitions','accountability','learn','simulator','medical','rights','resources','method','about','admin']){
    const main={innerHTML:'',addEventListener(){},querySelector(){return null}};
    const fields=new Map();
    const ctx={console,setInterval:()=>0,document:{title:'',querySelector:()=>main,querySelectorAll:()=>[],getElementById:id=>{if(!fields.has(id))fields.set(id,{value:''});return fields.get(id)}},location:{hash:'#'+route,pathname:'/'},window:{addEventListener(){},scrollTo(){}},fetch:(url,opts)=>fetch(base+url,opts),alert(){},confirm(){return false}};
    vm.createContext(ctx);
    await vm.runInContext(source,ctx);
    assert.ok(main.innerHTML.includes('<h1>'),route);
    assert.ok(!main.innerHTML.includes('Unable to load'),route+': '+main.innerHTML);
    if(route==='map'){assert.equal((main.innerHTML.match(/class="map-point"/g)||[]).length,30);assert.ok(main.innerHTML.includes(String(pilot.combined_total)));assert.ok(main.innerHTML.includes('Hebbal North, '+(5+(pilot.local_counts['BLR-012']||0))+' displayed fictional test reports'));}
    if(route==='circle/BLR-012')assert.ok(main.innerHTML.includes('Hebbal North'));
    if(route==='explore'||route==='reports'||route==='report')assert.ok(main.innerHTML.includes(String(pilot.combined_total)));
    if(route==='accountability')assert.equal((main.innerHTML.match(/COMMUNITY ACCOUNTABILITY NOTICE/g)||[]).length,15);
  }
  console.log('24 public/admin route markup checks passed.');
})().catch(e=>{console.error(e);process.exitCode=1});
