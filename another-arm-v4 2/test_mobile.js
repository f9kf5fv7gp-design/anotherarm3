// Isolated phone controller test (synthetic DOM; not a layout/browser test).
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
class Fake {
 constructor(){this.children=[];this.dataset={};this.attrs={};this.classes=new Set();this.listeners={};this.style={};this.textContent='';this.value='';this.open=false;this.isConnected=true;this.offsetLeft=0;this.scrollLeft=0;this.scrollTop=0;this.classList={toggle:(k,v)=>v?this.classes.add(k):this.classes.delete(k),add:(...k)=>k.forEach(c=>this.classes.add(c)),remove:(...k)=>k.forEach(c=>this.classes.delete(c))};}
 setAttribute(k,v){this.attrs[k]=v} removeAttribute(k){delete this.attrs[k]}
 append(x){this.children.push(x)} prepend(x){this.children.unshift(x)} insertBefore(x,y){this.children.push(x)} before(x){this.inserted=x}
 addEventListener(k,f){this.listeners[k]=f} focus(){this.focused=true}
 querySelector(k){return this.selectors?.[k]||null} querySelectorAll(k){return this.lists?.[k]||[]}
 scrollTo(x,y){this.scrollLeft=x;this.scrollTop=y} showModal(){this.open=true} close(){this.open=false;this.listeners.close?.()}
 set innerHTML(v){this.html=v;this.selectors={};this.lists={};
  if(v.includes('phone-screen-name')){for(const k of ['.phone-back','.phone-screen-name','button'])this.selectors[k]=new Fake()}
  if(v.includes('data-phone-tab')){const nodes=['help','map','action','learn'].map(id=>{let el=new Fake();el.dataset.phoneTab=id;return el});this.lists['[data-phone-tab]']=nodes;}
  if(v.includes('phone-menu-title'))this.selectors.button=new Fake()
  if(v.includes('phone-circle-search')){this.selectors.input=new Fake();this.selectors.small=new Fake()}
  if(v.includes('Zoom in')){this.lists.button=[new Fake(),new Fake(),new Fake()];this.selectors.output=new Fake()}
 }
 get innerHTML(){return this.html}
}
const root=new Fake(),main=new Fake(),body=new Fake(),mode={matches:true,addEventListener(k,f){this.change=f}};
main.selectors={};main.lists={};
const doc={documentElement:root,body,getElementById:()=>main,createElement:()=>new Fake(),addEventListener(){},activeElement:null};
const window={matchMedia:q=>{assert.ok(q.includes('max-width: 767px'));return mode}};
vm.runInNewContext(fs.readFileSync('public/mobile.js','utf8'),{window,document:doc,Date,setTimeout});
const phone=window.ARMPhone;assert.ok(root.classes.has('arm-phone'));
const [shell,tabs]=body.children;assert.equal(body.children.length,2);assert.equal(tabs.querySelectorAll('[data-phone-tab]').length,4);assert.ok(!tabs.innerHTML.includes('More'));
phone.afterRender('help','help','help');
assert.equal(shell.querySelector('.phone-screen-name').textContent,'Help');
assert.equal(tabs.querySelectorAll('[data-phone-tab]')[0].attrs['aria-current'],'page');
phone.afterRender('action','action','action');
assert.equal(tabs.querySelectorAll('[data-phone-tab]')[2].attrs['aria-current'],'page');
const hub=main.children[0];for(const path of ['#report','#track','#reports','#petitions','#accountability','/admin'])assert.ok(hub.innerHTML.includes('href="'+path+'"'),path);
for(const page of ['report','track','reports','petitions','accountability','admin']){
 phone.afterRender(page,page,page==='admin'?'admin':'action');
 assert.equal(tabs.querySelectorAll('[data-phone-tab]')[2].attrs['aria-current'],'page',page);
}
let map=new Fake();main.selectors['.map-panel']=map;
phone.afterRender('map','map','map');let controls=map.inserted;
controls.querySelectorAll('button')[1].onclick();assert.ok(map.classes.has('phone-zoom-2'));
controls.querySelectorAll('button')[2].onclick();assert.ok(!map.classes.has('phone-zoom-2'));
let list=new Fake(),a=new Fake(),b=new Fake();a.textContent='BLR-012 Hebbal North';b.textContent='BLR-042 Indiranagar';
list.lists={' .index-link':[] ,'.index-link':[a,b]}; main.selectors['.index-grid']=list;
phone.afterRender('dossiers','dossiers','map');
const search=list.inserted.querySelector('input');search.value='Hebbal';search.listeners.input();
assert.ok(!a.classes.has('phone-search-hidden'));assert.ok(b.classes.has('phone-search-hidden'));
assert.equal(list.inserted.querySelector('small').textContent,'1 circle');
mode.matches=false;mode.change();assert.ok(!root.classes.has('arm-phone'));assert.ok(!phone.isInteracting());
mode.matches=true;mode.change();assert.ok(root.classes.has('arm-phone'));
console.log('Phone controller simulation passed: auto mode switching, four grouped tabs, action links, zoom, directory search.');
