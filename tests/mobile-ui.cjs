// Smoke tests for the phone redesign without network or a browser runtime.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('site/index.html','utf8');
const script=fs.readFileSync('site/app.js','utf8');
const css=fs.readFileSync('site/style.css','utf8');
const data=JSON.parse(fs.readFileSync('site/data.json','utf8'));
const policyCities=JSON.parse(fs.readFileSync('bootstrap/zhejiang-cities.json','utf8'));
const recruitmentFixture={
 id:'test-zj-recruit',source:'zj-recruit-huzhou',title:'湖州2027年度公务员考试录用公告',
 reviewStatus:'policy-reference',quality:0,bucket:'other',offerType:'product',
 categoryType:'recruitment',region:'浙江省·湖州市',locality:'湖州市',policyType:'公务员招录',
 published:'2026-11-05',firstSeen:'2026-11-30',
 status:'招录线索 · 资格待核',
 recruitmentType:'公务员及参公人员需按具体职位表区分',
 audience:'满足官方职位报名条件者',
 amount:'具体工资按照岗位法定规定执行',
 conditions:'不代表当前开放报名。',
 application:'报名状态以政府官网为准。',
 url:'https://zzb.huzhou.gov.cn/gbgz/gwykl/zkgg/20261105/i4154508.html'};
const policyFixture={id:'test-zj-policy',source:'zj-policy-ningbo',title:'宁波社工证政策补贴测试记录',
 reviewStatus:'policy-reference',quality:0,bucket:'other',offerType:'product',
 region:'浙江省·宁波市',locality:'宁波市',policyType:'社工证',
 published:'2025-11-13',firstSeen:'2026-11-30',validity:'本期办理时间待核实',
 amount:'按当地实际文件核实',audience:'符合任职条件的社工',
 conditions:'此处仅为界面测试，不代表真实申领资格。',
 application:'咨询当地有关部门。',
 url:'https://www.zyshgzb.gov.cn/n1/2025/1113/c461303-40602975.html'};
const needed=['menu','drawer-close','drawer-backdrop','mobile-query','mobile-submit','mobile-update','mobile-page-title','query','sidebar','note','results','policy-intro','policy-region','source-details','source-summary'];
for(const id of needed)assert(html.includes('id="'+id+'"'),'missing '+id);
assert(html.includes('特别感谢原作者'),'credit lost');
assert(css.includes('@media(max-width:760px)'),'responsive missing');
assert(css.includes('.mobile-search-band'),'search not styled');
assert(css.includes('.sidebar.open'),'drawer not styled');
assert(!html.includes('GitHub 配置'),'internal ops exposed');
for(const icon of new Set([...html.matchAll(/data-icon="([a-z]+)"/g)].map(m=>m[1]))){
 assert(fs.existsSync('site/art/nav-'+icon+'.svg'),'missing nav SVG: '+icon);
}
class Element{
 constructor(tag='div'){
  this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.attrs={};this.handlers={};
  this.value='';this.checked=false;this.hidden=false;this.className='';this.textContent='';
  const names=new Set();
  this.classList={add:x=>names.add(x),remove:x=>names.delete(x),contains:x=>names.has(x),
   toggle:x=>names.has(x)?(names.delete(x),false):(names.add(x),true)};
 }
 addEventListener(name,fn){this.handlers[name]=fn}
 setAttribute(name,v){this.attrs[name]=v}
 replaceChildren(...args){this.children=args}
 append(...args){this.children.push(...args)}
 focus(){this.focused=true}
 blur(){this.focused=false}
 scrollIntoView(){this.scrolled=true}
 click(){this.handlers.click?.()}
}
const ids=Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m=>[m[1],new Element()]));
const modes=[...html.matchAll(/<button[^>]+data-mode="([^"]+)"/g)].map(m=>{const e=new Element('button');e.dataset.mode=m[1];return e});
const views=[...html.matchAll(/<button[^>]+data-view="([^"]+)"/g)].map(m=>{const e=new Element('button');e.dataset.view=m[1];return e});
function testSession(phone){
 const node=Object.fromEntries(Object.keys(ids).map(k=>[k,new Element()]));
 const modeBtns=modes.map(x=>{const e=new Element('button');e.dataset.mode=x.dataset.mode;return e});
 const viewBtns=views.map(x=>{const e=new Element('button');e.dataset.view=x.dataset.view;return e});
 node.quality.value='0';node.sort.value='latest';node['show-summary'].checked=true;
 const body=new Element('body');
 const document={body,
  getElementById:k=>node[k],createElement:t=>new Element(t),createTextNode:v=>v,
  querySelectorAll:k=>k==='[data-mode]'?modeBtns:k==='[data-view]'?viewBtns:[],
  addEventListener:()=>{}};
 const stored={};
 const localStorage={getItem:k=>stored[k]??null,setItem:(k,v)=>{stored[k]=v}};
 const window={innerWidth:phone?390:1280,
  matchMedia:q=>({matches:phone?q.includes('max-width'):false}),
  addEventListener:()=>{}};
 const env={document,window,localStorage,fetch:()=>Promise.resolve({ok:true,json:()=>Promise.resolve({...data,policyBenefits:[policyFixture,recruitmentFixture],policyNews:[],policySources:policyCities})}),
  URL,Blob,Date,Intl,console,setTimeout};
 const api=vm.runInNewContext(script+
  '\n;({inspect:()=>({mode,view,visible:visible.length,theme}),setMode,showSearchResults,usable,deadlineMs,todayDue,expiringSoon,itemObtain,relTime,buildPreferenceMultipliers,applyTheme})',
  env,{timeout:10000});
 return {node,body,api,modeBtns,viewBtns,stored};
}
(async()=>{
 const {node,body,api,modeBtns,viewBtns,stored}=testSession(true);
 for(let i=0;i<12;i++)await Promise.resolve();
 assert.equal(api.inspect().mode,'daily','default homepage must be daily');
 assert.equal(api.usable({expires:'2026-12-01T04:00:00Z'},Date.parse('2026-12-01T04:00:00Z')),false);
 assert.equal(api.usable({validThrough:'2026-12-01'},Date.parse('2026-12-01T15:59:59Z')),true);
 assert.equal(api.usable({validThrough:'2026-12-01'},Date.parse('2026-12-01T16:00:00Z')),false);
 assert.equal(api.usable({status:'报名已截止 · 官方历史公告'}),false);
 assert.equal(api.usable({}),true);
 assert(html.includes('<details id="source-details" class="source-details">'),'source list needs native collapsed details');
 assert(!html.includes('<details id="source-details" class="source-details" open'),'source list must start collapsed');
 assert(!script.includes("if(mode==='retail')return data.shoppingLeads||[]"),'unreviewed source must not be retail mode');
 assert.equal(api.inspect().view,'list','phone must default to readable list');
 assert(node['mobile-update'].textContent.includes('最近更新'),'mobile timestamp missing');
 node.menu.click();
 assert.equal(node.menu.attrs['aria-expanded'],'true');
 assert.equal(node['drawer-backdrop'].hidden,false);
 assert.equal(body.classList.contains('drawer-active'),true);
 node['drawer-close'].click();
 assert.equal(node['drawer-backdrop'].hidden,true);
 assert.equal(body.classList.contains('drawer-active'),false);
 node['mobile-query'].value='红包';node['mobile-query'].handlers.input();
 assert.equal(api.inspect().mode,'search');
 assert.equal(node.query.value,'红包','both search inputs must synchronize');
 assert.equal(node['mobile-page-title'].textContent,'全站搜索');
 assert(api.inspect().visible>=0,'search must render');
 node['mobile-submit'].click();assert(node.note.scrolled,'search button must reach results');
 node['mobile-query'].value='';node['mobile-query'].handlers.input();
 assert.equal(api.inspect().mode,'daily','clearing search should restore previous mode');
 node.query.value='京东';node.query.handlers.input();
 assert.equal(node['mobile-query'].value,'京东','sidebar search sync to mobile');
 node['mobile-query'].value='';node['mobile-query'].handlers.input();
 const policy=modeBtns.find(x=>x.dataset.mode==='policy');assert(policy,'Zhejiang policy navigation missing');
 policy.click();
 assert.equal(api.inspect().mode,'policy');
 assert.equal(node['policy-intro'].hidden,false,'policy guidance must be visible');
 assert.equal(node['policy-directory'].hidden,false,'official cities must be accessible');
 assert.equal(node['policy-source-grid'].children.length,11,'all 11 official city links required');
 assert.equal(api.inspect().visible,1,'only subsidy reference in policy view');
 const recruit=modeBtns.find(x=>x.dataset.mode==='civil');
 assert(recruit,'civil-service separate navigation missing');
 recruit.click();
 assert.equal(api.inspect().mode,'civil');
 assert.equal(api.inspect().visible,1,'civil-service reference must be visible');
 assert.equal(node['policy-intro'].hidden,false);
 node['policy-region'].value='杭州';node['policy-region'].handlers.input();
 assert.equal(api.inspect().visible,0,'wrong city recruitment should be hidden');
 node['policy-region'].value='湖州';node['policy-region'].handlers.input();
 assert.equal(api.inspect().visible,1,'Huzhou recruitment missing');
 node['policy-region'].value='';
 node['policy-topic'].value='公务员';node['policy-topic'].handlers.input();
 assert.equal(api.inspect().visible,1,'civil-service type filter failed');
 node['policy-topic'].value='';node['policy-topic'].handlers.input();
 policy.click();
 assert.equal(api.inspect().mode,'policy');
 node['policy-region'].value='宁波';node['policy-region'].handlers.input();
 assert.equal(api.inspect().visible,1,'Ningbo reference missing');
 node['policy-region'].value='杭州';node['policy-region'].handlers.input();
 assert.equal(api.inspect().visible,0,'region filter should not show other cities');
 node['policy-region'].value='';node['policy-region'].handlers.input();
 node['mobile-query'].value='社工证';node['mobile-query'].handlers.input();
 assert.equal(api.inspect().mode,'search');
 assert(api.inspect().visible>=1,'policy reference must be searchable');
 node['mobile-query'].value='';node['mobile-query'].handlers.input();
 const food=modeBtns.find(x=>x.dataset.mode==='food');assert(food,'dining channel missing');food.click();assert.equal(api.inspect().mode,'food');assert.equal(api.inspect().visible,data.items.filter(x=>x.foodDeal&&x.reviewStatus==='ai-screened'&&x.quality>=4&&(!x.expires||Date.parse(x.expires)>Date.now())).length,'food channel should only contain screened food deals');
 const voucher=modeBtns.find(x=>x.dataset.mode==='vouchers');assert(voucher);
 voucher.click();assert.equal(api.inspect().mode,'vouchers','voucher shortcut broken');
 viewBtns.find(x=>x.dataset.view==='two').click();
 assert.equal(api.inspect().view,'two');assert.equal(stored['radar.editorial.mobileView'],'"two"');
 const desktop=testSession(false);
 for(let i=0;i<12;i++)await Promise.resolve();
 assert.equal(desktop.api.inspect().mode,'daily');
 assert.equal(desktop.api.inspect().view,'two','desktop preference must stay separate');
 // Upstream v1.5.0+ UI enhancements: obtain filter, active chips, theme toggle, like preference, relTime, RSS
 assert(html.includes('href="rss.xml"'),'static RSS entry missing');
 assert.equal(desktop.api.itemObtain({title:'AWS 30 天免费试用'}),'trial');
 assert.equal(desktop.api.itemObtain({title:'Epic 喜加一免费领取'}),'free');
 assert.equal(desktop.api.itemObtain({title:'抽奖送月卡'}),'lottery');
 assert.equal(desktop.api.relTime(new Date(Date.now()-5*60000).toISOString()),'5 分钟前');
 desktop.node['theme-toggle'].click();
 assert.equal(desktop.api.inspect().theme,'dark','theme toggle should switch to dark');
 assert.equal(desktop.stored['radar.editorial.theme'],'"dark"');
 desktop.node['theme-toggle'].click();
 assert.equal(desktop.api.inspect().theme,'light','theme toggle should switch back to light');
 desktop.node.obtain.value='clean';desktop.node.obtain.handlers.input();
 assert.equal(desktop.node['active-filters'].hidden,false,'active filter chips should show when obtain filter is set');
 desktop.node.reset.click();
 assert.equal(desktop.node.obtain.value,'','reset should clear obtain filter');
 assert.equal(desktop.node['active-filters'].hidden,true,'active filter chips should hide after reset');
 desktop.node.sort.value='prefer';desktop.node.sort.handlers.input();
 assert(desktop.api.inspect().visible>=0,'prefer sort must render cleanly');
 // Expiring soon (72h window aligned with upstream urgent preset) & UTC 23:59:59 boundary
 const refNow=Date.parse('2026-12-08T07:45:00Z');
 assert.equal(desktop.api.todayDue({expires:'2026-12-08T23:59:59Z'},refNow),true,'UTC end-of-day within 24h must count as todayDue');
 assert.equal(desktop.api.expiringSoon({expires:'2026-12-10T16:00:00Z'},refNow),true,'item within 72h must appear in deadline view');
 assert.equal(desktop.api.expiringSoon({expires:'2026-12-14T15:59:00Z'},refNow),false,'item beyond 72h must not appear in deadline view');
 assert.equal(desktop.api.expiringSoon({expires:'2026-12-08T07:00:00Z'},refNow),false,'expired item must not appear in deadline view');
 desktop.api.setMode('deadline');
 assert.equal(desktop.api.inspect().mode,'deadline');
 const expectedSoon=Array.from(new Map([...data.daily.flatMap(d=>d.items||[]),...data.items,...(data.officialBenefits||[]),policyFixture,recruitmentFixture].map(x=>[x.id,x])).values()).filter(x=>desktop.api.expiringSoon(x)).length;
 assert.equal(desktop.api.inspect().visible,expectedSoon,'deadline mode must show 72h expiring items');
 console.log('Mobile search, drawer, navigation, rendering, preferences and privacy: PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
