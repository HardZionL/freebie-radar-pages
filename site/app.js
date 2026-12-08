'use strict';
const $=id=>document.getElementById(id);
const groups={ai:['AI 与开发者','AI & Dev'],shopping:['电商优惠','E-commerce Deals'],media:['影音会员','Media Membership'],other:['其他福利','More Benefits']};
const sources={'linuxdo-welfare':'LINUX DO','v2ex-free':'V2EX 免费赠送','v2ex-deals':'V2EX 优惠','rss-smzdm':'什么值得买','rss-smzdm-coupon':'值得买·领券频道','rss-smzdm-delivery':'值得买·外卖频道','aws-official-ai':'AWS 官方 AI 公告','aws-quick-official':'AWS Quick 官方文档','hn-offers':'Hacker News 社区优惠','producthunt-deals':'Product Hunt 新品优惠','xhs-public-index':'小红书公开索引 · 未核实','xhs-curated':'小红书公开链接 · 站长整理','xhs-community':'小红书公开笔记 · 读者提供','zj-policy-index':'浙江11市政府政策索引 · AI 初筛','zj-recruit-province':'浙江省考 · 官方公告','zj-recruit-wenzhou':'温州市公务员局 · 招录公告','zj-recruit-huzhou':'湖州组织工作 · 招录公告','zj-policy-national':'国家部门政策（浙江税务）','zj-policy-ningbo':'中央社会工作部 · 宁波政策','zj-policy-hangzhou':'中央社会工作部 · 杭州政策','rss-fuliba':'福利吧','rss-ithome':'IT之家','openrouter-free':'OpenRouter','rss-llm-intel':'LLM 情报 · 额度变更流','rss-meta-appinn':'小众软件 Appinn','rss-9to5toys':'9to5Toys 优惠','rss-isthereanydeal':'IsThereAnyDeal 游戏史低','rss-giveawayoftheday':'Giveaway of the Day','rss-nodeseek':'NodeSeek','epic-free':'Epic','gamerpower':'GamerPower'};
Object.assign(sources,{"rss-deepflood":"DeepFlood","rss-nodeloc":"NodeLoc","rss-lowendtalk":"LowEndTalk","rss-lowendspirit":"LowEndSpirit","rss-vpsgo":"VPSGO","rss-vpsjxw":"VPS精选网","rss-laozuo":"老左博客","rss-veidc":"VEIDC","rss-vpser":"VPS侦探","rss-banwagong":"搬瓦工中文网","steam-free":"Steam 官方","gog-free":"GOG 官方","cheapshark-free":"CheapShark","rss-itch-free":"itch.io","gamerpower-loot":"GamerPower 礼包","rss-indiegamebundles":"IndieGameBundles","rss-freesteamkeys":"FreeSteamKeys","rss-ggdeals":"GG.deals","rss-keylol":"其乐 Keylol","rss-tickcoupon":"TickCoupon","rss-ghxi":"果核剥壳","rss-yxssp":"异星软件空间","rss-reddit-freegames":"Reddit 免费游戏","rss-reddit-freebies":"Reddit 福利","rss-reddit-efreebies":"Reddit 电子福利","rss-reddit-apphookup":"Reddit App限免","rss-reddit-freeebooks":"Reddit 免费电子书","rss-reddit-freegamesonsteam":"Reddit Steam限免","github-official":"GitHub 官方","cloudflare-official":"Cloudflare 官方","azure-official":"Azure 官方"});
Object.assign(sources,{'food-local-news':'餐饮福利 · 本地宝','food-deals-index':'餐饮福利 · 值得买','food-media-index':'餐饮福利 · 公开资讯','food-official':'餐饮品牌官方','food-wechat-public':'餐饮福利 · 公众号公开文章'});
const modes={all:'资源流',hot:'今日热点',daily:'每日精选',retail:'电商优惠 · AI 初筛',vouchers:'红包与优惠券',food:'茶饮咖啡 · 餐饮福利',policy:'浙江政策补贴',civil:'公务员／参公招录',search:'全站搜索',deadline:'今日截止',favorites:'我的收藏',hidden:'已关闭'};
const obtainNames={free:'直接领取',conditional:'有条件',trial:'试用/限时',paid:'特价好价',lottery:'抽奖',promo:'推广'};
const obtainFilterNames={clean:'排除抽奖/推广',free:'仅直接领取',conditional:'有条件',trial:'试用/限时',paid:'特价好价',lottery:'仅抽奖'};
function loadLocal(key,fallback){try{return JSON.parse(localStorage.getItem('radar.editorial.'+key))??fallback}catch{return fallback}}
function store(key,value){try{localStorage.setItem('radar.editorial.'+key,JSON.stringify(value))}catch{}}
const setLocal=key=>{const v=loadLocal(key,[]);return new Set(Array.isArray(v)?v:[])};
const fav=setLocal('favorites'),liked=setLocal('likes'),read=setLocal('read'),closed=setLocal('closed');
const actionTimes=loadLocal('actionTimes',{});
let theme=loadLocal('theme','light');
if(!['light','dark'].includes(theme))theme='light';
let data={items:[],daily:[],shoppingLeads:[],officialBenefits:[],policyBenefits:[],policyNews:[],policySources:[]},mode='daily',returnMode='daily',bucket='',view=loadLocal('view','two'),visible=[];
if(!['list','two','three'].includes(view))view='two';
if(window.matchMedia('(max-width: 760px)').matches){
 const mobileChoice=loadLocal('mobileView','list');
 view=['list','two','three'].includes(mobileChoice)?mobileChoice:'list';
}
function applyTheme(next){
 theme=next==='dark'?'dark':'light';
 const root=document.documentElement||document.body;
 if(root&&root.dataset)root.dataset.theme=theme;
 if(document.body&&document.body.dataset)document.body.dataset.theme=theme;
 for(const id of ['theme-toggle','mobile-theme']){
  const btn=$(id);
  if(btn){btn.setAttribute('aria-pressed',String(theme==='dark'));btn.textContent=theme==='dark'?'☀ 浅色':'☾ 深色'}
 }
 store('theme',theme);
}
applyTheme(theme);
function el(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=String(text);if(cls)e.className=cls;return e}
function button(text,action,pressed){const b=el('button',text);b.type='button';if(pressed!==undefined)b.setAttribute('aria-pressed',String(pressed));b.addEventListener('click',action);return b}
function dateKey(v){const d=new Date(v);if(!v||Number.isNaN(d.getTime()))return '';return new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(d)}
function time(v){if(!v)return '未知';const d=new Date(v);return Number.isNaN(d.getTime())?'未知':new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(d)}
function relTime(v,now=Date.now()){
 if(!v)return '未知';
 const ms=Date.parse(v);
 if(!Number.isFinite(ms))return '未知';
 const diff=now-ms;
 if(diff<0||diff>7*86400000)return time(v);
 if(diff<60000)return '刚刚';
 if(diff<3600000)return Math.floor(diff/60000)+' 分钟前';
 if(diff<86400000)return Math.floor(diff/3600000)+' 小时前';
 return Math.floor(diff/86400000)+' 天前';
}
function stamp(x){const n=Date.parse(x.published||x.firstSeen);return Number.isFinite(n)?n:0}
const couponNames={coupon:'抵扣／优惠券',redpacket:'平台红包',delivery:'外卖／闪购券'};
function offerType(x){
 if(['coupon','redpacket','delivery'].includes(x.offerType))return x.offerType;
 const t=x.title||'';
 if(!/红包|优惠券|代金券|券包|领券|神券|无门槛|满\s*\d+\s*(?:减|-|—)\s*\d+|每日可领|支付立减/.test(t))return 'product';
 if(/外卖|闪购|饿了么/.test(t))return 'delivery';
 if(/红包|赠金/.test(t))return 'redpacket';
 return 'coupon'
}
function itemObtain(x){
 if(x.obtain&&x.obtain in obtainNames)return x.obtain;
 const t=(x.title||'')+' '+(x.reason||'');
 if(/抽奖|抽选|抽签|随机送|摇号|sweepstakes|raffle/i.test(t))return 'lottery';
 if(/招商|代理|加盟|软广|推广位|商务合作/.test(t))return 'promo';
 if(/试用|体验期|首月免费|30\s*天免费|free\s+trial/i.test(t))return 'trial';
 const cond=t.replace(/(?:无需|不用|不必|不需要)\s*(?:注册|登录|绑卡|实名|关注)/g,' ');
 if(/新人专享|新客|邀请|拉新|签到|回帖|盖楼|关注.*领|实名|绑卡|学生认证/.test(cond))return 'conditional';
 if(!/免费(?:领|喝|吃|兑|赠|入库)|免单|0\s*元|白嫖|限免|喜加一|无门槛/.test(x.title||'')&&(typeof x.price==='number'&&x.price>0||/到手价|券后\s*\d|元包邮|史低|年付|月付|\d+(?:\.\d+)?\s*折/.test(t)))return 'paid';
 return 'free';
}
function deadlineMs(x){const values=[x.expires,x.validThrough].filter(Boolean).map(v=>/^\d{4}-\d{2}-\d{2}$/.test(v)?Date.parse(v+'T00:00:00+08:00')+86400000:Date.parse(v)).filter(Number.isFinite);return values.length?Math.min(...values):Infinity}
function usable(x,now=Date.now()){return deadlineMs(x)>now&&!(/(?:报名|申领|申请|领取|兑换|活动)(?:阶段|时间|期限|窗口)?(?:已截止|已结束|已关闭|已停止|已经结束|已经截止)|已过期|活动已失效/.test(x.status||'')&&!/是否|待核|未核|须核实|以.*为准/.test(x.status||''))}
function union(){return Array.from(new Map([...data.daily.flatMap(d=>d.items||[]),...data.items,...(data.officialBenefits||[]),...(data.policyBenefits||[]),...(data.policyNews||[])].map(x=>[x.id,x])).values()).filter(x=>usable(x))}
function todayDue(x,now=Date.now()){const end=deadlineMs(x);return Number.isFinite(end)&&usable(x,now)&&(dateKey(end-1)===dateKey(now)||end-now<=86400000)}
function expiringSoon(x,now=Date.now()){const end=deadlineMs(x);return Number.isFinite(end)&&usable(x,now)&&end-now<=3*86400000}
function foodItems(){return (data.items||[]).filter(x=>x.foodDeal&&x.reviewStatus==='ai-screened'&&x.quality>=4&&usable(x))}
function getBase(){return rawBase().filter(x=>usable(x))}
function rawBase(){if(mode==='food')return foodItems();if(mode==='search')return union();if(mode==='vouchers')return union().filter(x=>offerType(x)!=='product');if(mode==='retail')return (data.items||[]).filter(x=>x.bucket==='shopping'&&x.reviewStatus==='ai-screened');if(mode==='policy'||mode==='civil'){
 const all=[...(data.policyBenefits||[]),...(data.policyNews||[])];
 return all.filter(x=>mode==='civil'?x.policyType==='公务员招录':x.policyType!=='公务员招录');
}if(mode==='daily')return data.daily.find(d=>d.date===$('date').value)?.items||[];if(mode==='favorites')return union().filter(x=>fav.has(x.id));if(mode==='hidden')return union().filter(x=>closed.has(x.id));if(mode==='hot')return data.items.filter(x=>stamp(x)>Date.now()-86400000&&x.quality>=4);if(mode==='deadline')return union().filter(x=>expiringSoon(x));return [...(data.policyBenefits||[]),...(data.policyNews||[]),...(data.officialBenefits||[]),...data.items]}
function closeMenu(restoreFocus=false){
 $('sidebar').classList.remove('open');
 $('drawer-backdrop').hidden=true;
 $('menu').setAttribute('aria-expanded','false');
 document.body.classList.remove('drawer-active');
 if(restoreFocus && window.matchMedia('(max-width: 760px)').matches) $('menu').focus();
}
function openMenu(){
 $('sidebar').classList.add('open');
 $('drawer-backdrop').hidden=false;
 $('menu').setAttribute('aria-expanded','true');
 document.body.classList.add('drawer-active');
 $('drawer-close').focus();
}
function parseHash(){
 if(typeof location==='undefined'||!location||!location.hash)return {};
 const raw=location.hash.replace(/^#/,'');
 const out={};
 for(const pair of raw.split('&')){
  const idx=pair.indexOf('=');
  if(idx<=0)continue;
  try{out[decodeURIComponent(pair.slice(0,idx))]=decodeURIComponent(pair.slice(idx+1))}catch{}
 }
 return out;
}
function syncHash(){
 if(typeof location==='undefined'||typeof history==='undefined'||!history.replaceState)return;
 const parts=[];
 if(mode!=='daily')parts.push('mode='+encodeURIComponent(mode));
 if(bucket)parts.push('bucket='+encodeURIComponent(bucket));
 const q=$('query').value.trim();
 if(q)parts.push('q='+encodeURIComponent(q));
 const obt=$('obtain').value;
 if(obt)parts.push('obtain='+encodeURIComponent(obt));
 const next=parts.length?'#'+parts.join('&'):'';
 if((location.hash||'')!==next){
  try{history.replaceState(null,'',next||location.pathname+location.search)}catch{}
 }
}
function applyHash(){
 const p=parseHash();
 if(p.mode&&p.mode in modes){mode=p.mode;returnMode=p.mode==='search'?'daily':p.mode}
 if(p.bucket&&p.bucket in groups)bucket=p.bucket;
 if(p.obtain&&p.obtain in obtainFilterNames)$('obtain').value=p.obtain;
 if(p.q){$('query').value=p.q;$('mobile-query').value=p.q;mode='search'}
}
function recordActionTime(id){
 actionTimes[id]=Date.now();
 const keys=Object.keys(actionTimes);
 if(keys.length>800){
  keys.sort((a,b)=>actionTimes[b]-actionTimes[a]);
  for(const old of keys.slice(800))delete actionTimes[old];
 }
 store('actionTimes',actionTimes);
}
function behaviorWeight(id){
 if(fav.has(id))return 1;
 if(liked.has(id))return 0.5;
 if(read.has(id))return 0.2;
 if(closed.has(id))return -0.5;
 return 0;
}
function buildPreferenceMultipliers(pool,now=Date.now()){
 const stats=new Map();
 let totalSum=0,totalWeight=0,signals=0;
 for(const x of pool){
  const w=behaviorWeight(x.id);
  if(w!==0)signals++;
  const at=actionTimes[x.id]||stamp(x)||now;
  const decay=Math.pow(0.5,Math.max(0,(now-at)/86400000)/30);
  const key=x.bucket||'other';
  totalSum+=w*decay;
  totalWeight+=decay;
  const cur=stats.get(key)||{sum:0,weight:0,count:0};
  cur.sum+=w*decay;cur.weight+=decay;cur.count+=1;
  stats.set(key,cur);
 }
 if(signals<3||totalWeight<=0||totalSum===0)return new Map();
 const baseline=Math.max(totalSum/totalWeight,0.01);
 const out=new Map();
 let lo=Infinity,hi=-Infinity;
 for(const [key,acc] of stats){
  if(acc.count<2||acc.weight<=0)continue;
  const ratio=acc.sum/acc.weight/baseline;
  if(!Number.isFinite(ratio))continue;
  const mult=Math.min(1.15,Math.max(0.85,1+(ratio-1)*0.5));
  lo=Math.min(lo,mult);hi=Math.max(hi,mult);
  if(Math.abs(mult-1)>1e-6)out.set(key,mult);
 }
 if(!Number.isFinite(lo)||hi-lo<1e-6)return new Map();
 return out;
}
function setMode(next){
 if(!(next in modes))return;
 mode=next;returnMode=next;bucket='';
 $('query').value='';$('mobile-query').value='';
 $('source').value='';$('period').value='';$('obtain').value='';$('unread').checked=false;
 $('sort').value=mode==='hot'?'quality':mode==='deadline'?'expiry':mode==='vouchers'||mode==='retail'?'coupon':'latest';
 closeMenu();render();
}
function toggle(set,k,id){if(set.has(id))set.delete(id);else set.add(id);store(k,[...set]);recordActionTime(id);render()}
function card(x){
 const isPolicy=x.reviewStatus==='policy-reference'||x.reviewStatus==='policy-news-screened';const kind=offerType(x),unverified=x.reviewStatus==='unverified',obt=itemObtain(x);const a=el('article',null,'item'+(read.has(x.id)?' read':'')+(kind!=='product'?' voucher-card':'')+(unverified?' unverified':'')+(isPolicy?' policy-card':'')), art=el('div',null,'thumb');a.dataset.offer=kind;art.dataset.art=groups[x.bucket]?x.bucket:'other';art.setAttribute('aria-hidden','true');a.append(art);
 const body=el('div',null,'item-content'),head=el('div',null,'item-top');const badges=el('div',null,'item-badges');badges.append(el('span',isPolicy?(x.locality||'浙江省')+' · '+(x.policyType||'政策动态'):kind!=='product'?(couponNames[kind]||'优惠信息'):(groups[x.bucket]||groups.other)[0],'tag'));if(!isPolicy&&x.reviewStatus!=='official-confirmed'&&obt in obtainNames){const ob=el('span',obtainNames[obt],'obtain-badge');ob.dataset.obtain=obt;badges.append(ob)}const score=el('span',isPolicy?(x.policyType==='公务员招录'?(x.status||'').includes('截止')?'官方历史公告 · 报名已截止':'招录线索 · 资格待核':x.reviewStatus==='policy-reference'?'官方出处 · 条件待核':'政策线索 · 待核实'):x.reviewStatus==='official-confirmed'?'官方条款已核验':x.reviewStatus==='unverified'?'尚未核实':'★ '+x.quality+'/5','quality');score.dataset.score=x.quality;head.append(badges,score);const headline=el('h3',x.title);headline.title=x.title;body.append(head,headline);
 if($('show-summary').checked)body.append(el('p',isPolicy?(x.conditions||x.reason||'以官方公告为准'):x.reason||'活动信息以原平台为准','reason'));
 if(isPolicy){
   const facts=el('div',null,'policy-facts');
   for(const [label,value] of (x.policyType==='公务员招录'?[['招录性质',x.recruitmentType],['工资待遇',x.amount],['岗位要求',x.audience],['报名说明',x.application]]:[['适用对象',x.audience],['补贴标准',x.amount],['办理提示',x.application]])){
     if(value){const line=el('p');line.append(el('b',label+'：'),el('span',value));facts.append(line)}
   }
   if(x.validity)facts.append(el('p','期限：'+x.validity,'policy-validity'));
   body.append(facts);
 }
 const meta=el('div',null,'meta');
 const timeLabel=x.reviewStatus==='official-confirmed'?'官方核验 '+(x.verifiedAt||'以原文为准'):(x.published?'发布':'发现')+' '+relTime(x.published||x.firstSeen);
 const timeSpan=el('span',timeLabel);
 if(x.published||x.firstSeen)timeSpan.title='北京时间 '+time(x.published||x.firstSeen);
 const expMs=deadlineMs(x);
 const leftMs=Number.isFinite(expMs)?expMs-Date.now():Infinity;
 const expText=x.reviewStatus==='official-confirmed'?'活动条件以 AWS 官方为准':x.expires?(leftMs>0&&leftMs<=3*86400000?'截止 '+time(x.expires)+'（剩 '+(leftMs<3600000?Math.max(1,Math.ceil(leftMs/60000))+' 分钟':leftMs<86400000?Math.ceil(leftMs/3600000)+' 小时':Math.ceil(leftMs/86400000)+' 天')+'）':'截止 '+time(x.expires)):'截止未注明';
 meta.append(el('span',sources[x.source]||x.source),timeSpan,el('span',expText));if(isPolicy){meta.replaceChildren(el('span',x.region||'浙江省'),el('span',x.sourceKind||sources[x.source]||'政府公开网页'),el('span',x.published?'政策信息日期 '+x.published:'政策发布日期以原文为准'),el('span','需核实当地办理资格'));}if(x.officialEvidence)meta.append(el('span','官方来源已关联 · 条件以原文为准'));else if(!isPolicy&&x.reviewStatus==='ai-screened')meta.append(el('span','社区AI初筛 · 官方条件待核'));if(x.foodDeal)meta.append(el('span','高价值餐饮福利'));if(typeof x.price==='number')meta.append(el('span','来源提取价 '+x.price+'（币种待核）'));body.append(meta);if(x.foodEvidence){body.append(el('p',x.foodEvidence,'description'));}
 if(Array.isArray(x.tags)&&x.tags.length){
   const tagRow=el('div',null,'item-tags');
   for(const tag of x.tags.slice(0,4)){
     const chip=button('#'+tag,()=>searchChanged(tag,'tag'));
     chip.className='tag-chip';
     chip.title='搜索标签：'+tag;
     tagRow.append(chip);
   }
   body.append(tagRow);
 }
 const links=el('div',null,'links');
 if(x.officialEvidence&&x.officialEvidence!==x.url){try{const proof=new URL(x.officialEvidence);if(proof.protocol==='https:'&&!proof.username&&!proof.password){const link=el('a','官方依据 ↗','visit-link');link.href=proof.href;link.target='_blank';link.rel='noopener noreferrer';links.append(link)}}catch{}}
 try{const url=new URL(x.url);if(url.protocol==='https:'&&!url.username&&!url.password){const a=el('a',isPolicy?'查看政府原文核对 ↗':x.reviewStatus==='official-confirmed'?'查看 AWS 官方条款 ↗':String(x.source||'').startsWith('xhs-')?'查看小红书笔记核实 ↗':unverified?'查看原文核实 ↗':kind!=='product'?'查看活动详情 ↗':'查看原始信息 ↗','visit-link');a.href=url.href;a.target='_blank';a.rel='noopener noreferrer';a.addEventListener('click',e=>{if(!usable(x)){e.preventDefault();render();return}read.add(x.id);store('read',[...read]);recordActionTime(x.id);render()});links.append(a)}}catch{}
 const likeBtn=button('',()=>toggle(liked,'likes',x.id),liked.has(x.id));likeBtn.className='action-button action-like';likeBtn.title=liked.has(x.id)?'取消赞':'赞（提升本地偏好）';likeBtn.setAttribute('aria-label',likeBtn.title);
 const star=button('',()=>toggle(fav,'favorites',x.id),fav.has(x.id));star.className='action-button action-fav';star.title=fav.has(x.id)?'取消收藏':'收藏';star.setAttribute('aria-label',star.title);
 const seen=button('',()=>toggle(read,'read',x.id),read.has(x.id));seen.className='action-button action-read';seen.title=read.has(x.id)?'标记未读':'标记已读';seen.setAttribute('aria-label',seen.title);
 const hide=button('',()=>toggle(closed,'closed',x.id),closed.has(x.id));hide.className='action-button action-hide';hide.title=closed.has(x.id)?'恢复资源':'关闭资源';hide.setAttribute('aria-label',hide.title);links.append(likeBtn,star,seen,hide);body.append(links);a.append(body);return a
}
function resetFilters(){
 for(const id of ['query','mobile-query','source','period','obtain','price','expiry','policy-region','policy-topic'])$(id).value='';
 $('quality').value='0';$('unread').checked=false;bucket='';
 if(mode==='search'){mode=returnMode;$('sort').value=mode==='vouchers'||mode==='retail'?'coupon':'latest'}
 render();
}
function renderActiveFilters(){
 const host=$('active-filters');
 host.replaceChildren();
 const chips=[];
 const q=$('query').value.trim();
 if(q)chips.push({label:'搜索：'+q,clear:()=>searchChanged('','reset')});
 if(bucket&&groups[bucket])chips.push({label:'分类：'+groups[bucket][0],clear:()=>{bucket='';render()}});
 if($('source').value)chips.push({label:'来源：'+(sources[$('source').value]||$('source').value),clear:()=>{$('source').value='';render()}});
 if($('period').value)chips.push({label:'时间：近 '+$('period').value+' 小时',clear:()=>{$('period').value='';render()}});
 if($('obtain').value)chips.push({label:'方式：'+(obtainFilterNames[$('obtain').value]||$('obtain').value),clear:()=>{$('obtain').value='';render()}});
 if(Number($('quality').value)>0)chips.push({label:'评分：'+$('quality').value+' 星+',clear:()=>{$('quality').value='0';render()}});
 if($('price').value)chips.push({label:'价格：'+({free:'0 元',paid:'有标价',unknown:'未注明'}[$('price').value]||$('price').value),clear:()=>{$('price').value='';render()}});
 if($('expiry').value)chips.push({label:'期限：'+($('expiry').value==='known'?'已知截止':'未知截止'),clear:()=>{$('expiry').value='';render()}});
 if($('unread').checked)chips.push({label:'仅未读',clear:()=>{$('unread').checked=false;render()}});
 if(['policy','civil'].includes(mode)&&$('policy-region').value)chips.push({label:'地区：'+$('policy-region').value,clear:()=>{$('policy-region').value='';render()}});
 if(['policy','civil'].includes(mode)&&$('policy-topic').value)chips.push({label:'主题：'+$('policy-topic').value,clear:()=>{$('policy-topic').value='';render()}});
 host.hidden=!chips.length;
 if(!chips.length)return;
 host.append(el('span','当前筛选','active-filters-label'));
 for(const chip of chips){
  const wrap=el('span',null,'filter-chip');
  wrap.append(el('span',chip.label,'filter-chip-text'));
  const rm=button('×',chip.clear);
  rm.className='filter-chip-remove';
  rm.setAttribute('aria-label','移除筛选：'+chip.label);
  rm.title='移除筛选：'+chip.label;
  wrap.append(rm);
  host.append(wrap);
 }
 const clearAll=button('全部清除',resetFilters);
 clearAll.className='filter-chips-reset';
 host.append(clearAll);
}
function sourceMenu(){
 const list=$('source-list');list.replaceChildren();
 const selected=$('source').value;
 const pool=['retail','food','policy','civil','daily'].includes(mode)?getBase():union();
 const counts=new Map();
 for(const item of pool){
   if(item.reviewStatus==='unverified')continue;
   if(item.source)counts.set(item.source,(counts.get(item.source)||0)+1);
 }
 const active=Array.from(counts.keys()).map(id=>[id,sources[id]||id])
   .sort((a,b)=>counts.get(b[0])-counts.get(a[0]));
 $('source-summary').textContent='已审核来源 '+active.length+' 个 · 点击展开';
 const select=$('source');select.replaceChildren();
 const optAll=el('option','本视图全部');optAll.value='';select.append(optAll);
 for(const [id,name] of active){
   const op=el('option',name+' · '+counts.get(id));op.value=id;select.append(op);
 }
 select.value=counts.has(selected)?selected:'';
 const all=button('本视图全部',()=>{$('source').value='';render()},selected==='');
 all.append(el('b',String(Array.from(counts.values()).reduce((a,b)=>a+b,0))));list.append(all);
 for(const [id,name] of active){
   const b=button(name,()=>{$('source').value=id;render()},id===selected);
   b.append(el('b',String(counts.get(id))));list.append(b);
 }
 if(!active.length)list.append(el('p','暂无已审核内容，后台仍在采集','source-empty'));
}

function renderInsights(){
 const aside=$('insights'),list=$('insight-list');
 aside.hidden=mode!=='daily';
 if(mode!=='daily'){list.replaceChildren();return}
 list.replaceChildren();
 const items=(data.daily.find(d=>d.date===$('date').value)?.items||[]) .filter(x=>!closed.has(x.id)&&usable(x));
 for(const [key,[name]] of Object.entries(groups)){
   const rows=items.filter(x=>x.bucket===key);
   const tile=button('',()=>{bucket=key;render()},bucket===key);
   tile.className='insight-tile';
   tile.dataset.bucket=key;
   const header=el('div',null,'insight-tile-head');
   const glyph=el('span',null,'insight-icon');glyph.dataset.bucket=key;
   header.append(glyph,el('strong',name),el('b',rows.length));
   tile.append(header,el('p',rows.length?rows.slice().sort((a,b)=>b.quality-a.quality)[0].title:'本期暂无该类精选'));
   list.append(tile);
 }
}
function renderOfficial(){
 const root=$('official-spotlight');
 const item=(data.officialBenefits||[]).find(x=>x.source==='aws-quick-official'&&x.reviewStatus==='official-confirmed'&&usable(x));
 root.hidden=mode!=='daily'||!item;
 if(!item)return;
 $('official-title').textContent=item.title;
 $('official-detail').textContent=item.reason;
 $('official-verified').textContent='来源：AWS 官方文档 · 官方核验日期：'+(item.verifiedAt||'以原文为准')+' · 非 Claude API 额度';
 $('official-link').href=item.url;
}

function renderPolicyDirectory(){
 const grid=$('policy-source-grid');
 grid.replaceChildren();
 if(!['policy','civil'].includes(mode))return;
 $('policy-heading').textContent=mode==='civil'?'公务员／参公招录 · 11 市官方来源':'浙江 11 市 · 持证、毕业生与人才政策';
 $('policy-guidance').textContent=mode==='civil'
  ?'仅显示政府网站明确涉及公务员/参公或公务员待遇的招录。普通事业编、编外、劳务派遣不冒充公务员；历史公告不等于开放报名。'
  :'已覆盖全部11个设区市的官方政府域名，政策类别含社工证、职业资格、大学生就业创业、人才引进和其他补贴。具体金额与申请资格以原文为准。';
 for(const c of data.policySources||[]){
   const a=el('a');
   a.href=c.url;a.target='_blank';a.rel='noopener noreferrer';
   const name=el('b',c.name+'市');
   const caption=el('small','官方门户 · 可核实本地细则');
   a.append(name,caption);grid.append(a);
 }
}
function render(){
 $('crumb').textContent=modes[mode];$('mobile-page-title').textContent=modes[mode];document.body.classList.toggle('search-active',mode==='search');$('heading').replaceChildren(document.createTextNode(mode==='all'?'资源雷达':modes[mode]),el('span','.'));$('subtitle').textContent=mode==='daily'?'每日甄选公开福利 · 把值得关注的好东西一次看完':mode==='hot'?'近 24 小时 AI 评分较高的资源 · 非社区热度排名':mode==='deadline'?'未来 72 小时内即将截止的已审核资源（对齐源项目口径，按截止时间升序）':mode==='retail'?'经 MiMo 初步筛选的商品和平台优惠；最终价格以原平台为准':mode==='vouchers'?'集中展示平台抵扣券、无门槛红包和外卖优惠，审核状态分别标注':mode==='food'?'只收录免费领、极低价、买一送一及大额优惠；不凑数，资格和库存以活动原文为准':mode==='search'?'全站搜索：AI 初筛、政策补贴、标签与获取方式':mode==='policy'?'浙江 11 市 · 社工证、职业技能、高校毕业生与人才补贴官方信息':mode==='civil'?'仅收录政府网站明确载明公务员／参公或公务员待遇的招录线索；报名截止与岗位性质须核实':'寻找真正有价值的资源，让信息有序浮现。';
 document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===mode)));document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));
 $('nav-count').textContent=data.items.filter(x=>usable(x)).length;$('food-count').textContent=foodItems().length;$('overview').hidden=mode!=='daily';$('retail-banner').hidden=mode!=='daily';$('policy-intro').hidden=!['policy','civil'].includes(mode);$('policy-directory').hidden=!['policy','civil'].includes(mode);$('retail-count').textContent=(data.items||[]).filter(x=>x.bucket==='shopping'&&x.reviewStatus==='ai-screened'&&usable(x)).length;$('coupon-count').textContent=union().filter(x=>offerType(x)!=='product').length;$('controls').hidden=false;$('export').disabled=false;$('content-shell').classList.toggle('daily-layout',mode==='daily');sourceMenu();renderInsights();renderOfficial();renderPolicyDirectory();renderActiveFilters();syncHash();
 const target=$('results');target.replaceChildren();target.className='';
 let base=getBase();if(mode!=='hidden')base=base.filter(x=>!closed.has(x.id));
 if(mode==='daily'){$('total').textContent=base.length;$('deals').textContent=base.filter(x=>x.reason?.includes('优惠')||x.reason?.includes('会员')).length;$('due').textContent=base.filter(x=>todayDue(x)).length;$('high').textContent=base.filter(x=>x.quality===5).length;$('summary').textContent=base.length?'本期共 '+base.length+' 条精选，涵盖 '+Object.keys(groups).filter(k=>base.some(x=>x.bucket===k)).map(k=>groups[k][0]).join('、')+'。不凑数，活动细节以原平台为准。':'暂无符合精选标准的资源，晚间云端更新后可查看。'}
 const channel=$('channels');channel.replaceChildren();for(const [key,label] of (['policy','civil'].includes(mode)?[['','全部官方信息']]:[['','全部分类'],...Object.entries(groups).map(([k,v])=>[k,v[0]])])){const n=base.filter(x=>!key||x.bucket===key).length;const pill=button('',()=>{bucket=key;render()},bucket===key);pill.className='channel-pill';pill.append(el('span',label,'channel-name'),el('span',n,'channel-count'));channel.append(pill)}
 const query=$('query').value.trim().toLowerCase(),src=$('source').value,period=Number($('period').value),obtain=$('obtain').value,minQuality=Number($('quality').value),price=$('price').value,expiry=$('expiry').value;
 let rows=base.filter(x=>(!bucket||x.bucket===bucket)&&(!src||x.source===src)&&(!obtain||['policy','civil'].includes(mode)||x.reviewStatus==='policy-reference'||x.reviewStatus==='policy-news-screened'||(obtain==='clean'?!['lottery','promo'].includes(itemObtain(x)):itemObtain(x)===obtain))&&(!['policy','civil'].includes(mode)||!$('policy-region').value||x.locality==='省级'||(x.region||'').includes($('policy-region').value))&&(!['policy','civil'].includes(mode)||!$('policy-topic').value||(x.policyType||'').includes($('policy-topic').value)||( $('policy-topic').value==='就业创业'&&/大学生|高校毕业生|创业|就业/.test(x.policyType||'')))&&(!query||[x.title,x.foodEvidence,x.reason,x.region,x.audience,x.amount,x.conditions,x.application,sources[x.source],(groups[x.bucket]||groups.other)[0],obtainNames[itemObtain(x)],...(Array.isArray(x.tags)?x.tags:[])].join(' ').toLowerCase().includes(query))&&(['policy','civil'].includes(mode)||!period||stamp(x)>=Date.now()-period*3600000)&&(mode==='retail'||mode==='policy'||mode==='civil'||x.reviewStatus==='policy-reference'||x.reviewStatus==='policy-news-screened'||x.quality>=minQuality)&&(!$('unread').checked||!read.has(x.id))&&(!price||(price==='free'&&x.price===0)||(price==='paid'&&typeof x.price==='number'&&x.price>0)||(price==='unknown'&&x.price==null))&&(!expiry||(expiry==='known'&&x.expires)||(expiry==='unknown'&&!x.expires)));
 const sort=$('sort').value;
 if(sort==='prefer'){
  const mults=buildPreferenceMultipliers(union());
  rows.sort((a,b)=>{
   const sa=(a.quality||3)*(mults.get(a.bucket||'other')||1);
   const sb=(b.quality||3)*(mults.get(b.bucket||'other')||1);
   return sb-sa||stamp(b)-stamp(a);
  });
 }else{
  rows.sort((a,b)=>sort==='coupon'?((offerType(a)==='product')-(offerType(b)==='product')||((a.reviewStatus==='unverified')-(b.reviewStatus==='unverified'))||stamp(b)-stamp(a)):sort==='quality'?b.quality-a.quality||stamp(b)-stamp(a):sort==='expiry'?(Date.parse(a.expires)||Infinity)-(Date.parse(b.expires)||Infinity)||stamp(b)-stamp(a):stamp(b)-stamp(a));
 }
 visible=rows;$('count').textContent='共 '+rows.length+' 条';$('note').textContent=(mode==='daily'?$('date').value||'等待晚间日报':mode==='all'?'近 7 天已审核资源':modes[mode])+' · '+rows.length+(mode==='food'?' 条 · 高价值餐饮福利 · 未核验官方条件请打开原文':mode==='retail'?' 条 · AI初筛优惠 · 未关联官方依据的资源请自行核对商家条件':mode==='policy'||mode==='civil'?' 条 · 政府网站信息不代表可申领、开放报名或享受统一公务员待遇':mode==='vouchers'||mode==='search'?' 条 · 包含官方政策参考与已审核资源':' 条 · 插画为类别装饰，非商品实拍');
 if(!rows.length){target.append(el('div',mode==='food'?'◇ 暂无符合标准的茶饮咖啡或餐饮福利。只展示通过AI审核的高价值活动，不以普通折扣充数。':['policy','civil'].includes(mode)?'◇ 当前筛选没有经核对的政府政策或招录线索。可通过下方政府门户核查最新公告。':'◇ 当前筛选暂无符合条件的资源。可尝试其他分类或调整筛选条件。','empty'));return}
 if(mode==='daily'&&!bucket&&view==='two')target.className='group-grid';
 for(const [key,[originalName,originalEn]] of Object.entries(groups)){const name=mode==='policy'?'浙江政策补贴':mode==='civil'?'公务员／参公招录':originalName,en=mode==='policy'?'PUBLIC POLICY':mode==='civil'?'CIVIL SERVICE':originalEn;const list=rows.filter(x=>x.bucket===key);if(!list.length)continue;const group=el('section',null,'group'),head=el('div',null,'group-head');const pixel=el('span',null,'pix');pixel.dataset.bucket=key;head.append(pixel,el('h2',name),el('em',en));if(!bucket)head.append(button('查看本类 →',()=>{bucket=key;render()}));group.append(head);const cards=el('div',null,'cards '+view);for(const x of list)cards.append(card(x));group.append(cards);target.append(group)}
}
for(const b of document.querySelectorAll('[data-mode]'))b.addEventListener('click',()=>setMode(b.dataset.mode));
for(const b of document.querySelectorAll('[data-view]'))b.addEventListener('click',()=>{view=b.dataset.view;store(window.matchMedia('(max-width: 760px)').matches?'mobileView':'view',view);render()});
function searchChanged(next,origin){
 // Both search fields share one source of truth; typing anywhere always searches
 // across reviewed items and distinctly unverified shopping leads.
 if(origin!=='query')$('query').value=next;
 if(origin!=='mobile-query')$('mobile-query').value=next;
 const q=next.trim();
 if(q && mode!=='search'){
   returnMode=mode;mode='search';bucket='';$('source').value='';$('period').value='';$('sort').value='coupon';
 }
 if(!q && mode==='search'){mode=returnMode;$('sort').value=mode==='vouchers'||mode==='retail'?'coupon':'latest'}
 render();
}
$('query').addEventListener('input',()=>searchChanged($('query').value,'query'));
$('mobile-query').addEventListener('input',()=>searchChanged($('mobile-query').value,'mobile-query'));
function showSearchResults(){
 if($('mobile-query').value.trim() && mode!=='search')searchChanged($('mobile-query').value,'mobile-query');
 $('mobile-query').blur();
 $('note').scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'});
}
$('mobile-submit').addEventListener('click',showSearchResults);
$('mobile-query').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();showSearchResults()}});

for(const k of ['date','source','period','obtain','sort','unread','show-summary','quality','price','expiry','policy-region','policy-topic'])$(k).addEventListener('input',render);
$('theme-toggle').addEventListener('click',()=>applyTheme(theme==='dark'?'light':'dark'));
$('mobile-theme').addEventListener('click',()=>applyTheme(theme==='dark'?'light':'dark'));
$('advanced').addEventListener('click',()=>{const open=$('advanced-panel').hidden;$('advanced-panel').hidden=!open;$('advanced').setAttribute('aria-expanded',String(open))});
$('reset').addEventListener('click',resetFilters);
$('menu').addEventListener('click',()=>$('sidebar').classList.contains('open')?closeMenu(true):openMenu());
$('drawer-close').addEventListener('click',()=>closeMenu(true));
$('drawer-backdrop').addEventListener('click',()=>closeMenu(true));
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&$('sidebar').classList.contains('open')){closeMenu(true);return}
 if(e.key==='/'&&!['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName)){
   e.preventDefault();
   if(window.matchMedia('(max-width: 760px)').matches){closeMenu();$('mobile-query').focus()}
   else $('query').focus();
 }
});
window.addEventListener('resize',()=>{if(window.innerWidth>760 && $('sidebar').classList.contains('open'))closeMenu()});
window.addEventListener('hashchange',()=>{applyHash();render()});
$('export').addEventListener('click',()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(visible.filter(x=>usable(x)),null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download='radar-resources.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
/* Source filter options are rebuilt from actual reviewed content per view. */
fetch('./data.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('data');return r.json()}).then(s=>{if(!Array.isArray(s.items)||!Array.isArray(s.daily)||!Array.isArray(s.shoppingLeads))throw Error('schema');data=s;$('update').textContent=s.updatedAt?'最近更新（北京） '+time(s.updatedAt):'等待首次云端更新';$('mobile-update').textContent=s.updatedAt?'最近更新（北京） '+time(s.updatedAt):'等待首次云端更新';data.daily.sort((a,b)=>b.date.localeCompare(a.date));for(const d of data.daily){const op=el('option',d.date);op.value=d.date;$('date').append(op)}if(data.daily.length)$('date').value=data.daily[0].date;applyHash();render()}).catch(()=>{$('note').textContent='数据加载失败，请稍后刷新。'});

// Even a long-open tab must not continue offering expired resources, and relative timestamps tick smoothly.
let expirySignature='';
function refreshExpiry(){const minuteBucket=Math.floor(Date.now()/60000);const next=minuteBucket+'|'+JSON.stringify([data.items,data.daily.flatMap(d=>d.items||[]),data.policyBenefits||[],data.policyNews||[],data.officialBenefits||[]].map(rows=>rows.filter(x=>usable(x)).length));if(next!==expirySignature){expirySignature=next;render()}}
window.addEventListener('focus',refreshExpiry);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshExpiry()});
if(typeof setInterval==='function')setInterval(refreshExpiry,30000);
