// Copied into pinned upstream checkout; no AI credentials in this process.
import { migrate, get, all, run } from './src/server/db.ts';
import { ensureSources, runSource } from './src/server/collectors/index.ts';
import { writeFileSync } from 'node:fs';
import { setTimeout as sleep } from 'node:timers/promises';
const output = process.argv[2];
if (!output) throw new Error('output path required');
migrate(); ensureSources();
const bootstrap = process.env.RADAR_BOOTSTRAP === 'true';
const retail = process.env.RADAR_RETAIL === 'true';
const quick = process.env.RADAR_QUICK === 'true';
const maxPerSource = bootstrap ? 40 : retail ? 35 : quick ? 10 : 20;
const regular = [
  'linuxdo-welfare','v2ex-free','v2ex-deals','rss-smzdm','rss-fuliba',
  'rss-ithome','openrouter-free','rss-llm-intel','rss-nodeseek','epic-free','gamerpower',
  'rss-meta-appinn','rss-sharewareonsale','rss-giveawayoftheday',
  'rss-isthereanydeal','rss-9to5toys',
];
const fast = ['linuxdo-welfare','v2ex-free','v2ex-deals','rss-smzdm',
  'openrouter-free','rss-llm-intel','rss-nodeseek','rss-meta-appinn'];
const extended = [
 ['rss-deepflood','rss-nodeloc','rss-lowendtalk','rss-lowendspirit','rss-vpsgo','rss-vpsjxw','rss-laozuo','rss-veidc','rss-vpser','rss-banwagong'],
 ['steam-free','gog-free','cheapshark-free','rss-itch-free','gamerpower-loot','rss-indiegamebundles','rss-freesteamkeys','rss-ggdeals','rss-keylol'],
 ['rss-tickcoupon','rss-ghxi','rss-yxssp','rss-reddit-freegames','rss-reddit-freebies','rss-reddit-efreebies','rss-reddit-apphookup','rss-reddit-freeebooks','rss-reddit-freegamesonsteam'],
];
const initialOnly = extended.flat();
const rotation = Math.floor(Date.now()/3600000)%extended.length;
const ids = bootstrap ? [...regular, ...initialOnly]
  : retail ? ['rss-smzdm','v2ex-deals','rss-fuliba','rss-meta-appinn','rss-9to5toys']
  : quick ? fast : [...regular,...extended[rotation]];
console.log(bootstrap ? 'INITIAL BACKFILL: increased source scan' : retail ? 'RETAIL CHECK: shopping-first one-off validation' : 'NORMAL UPDATE: '+(quick?'15-minute fast incremental collection':'hourly full source rotation'));
const words = ['淘宝','天猫','京东','拼多多','88VIP','PLUS会员','腾讯视频','爱奇艺','优酷','芒果','哔哩哔哩','B站大会员','大会员','联合会员','年卡','折扣','特价','好价','史低','直降','立减','降价','购物津贴','券后','低价','网易云音乐','QQ音乐','会员','红包','免单','优惠券','限免','学生优惠','话费','外卖','美团','饿了么','满减','大促','史低','百亿补贴','五折','半价','免费领取'];
for (const id of ['rss-smzdm','rss-fuliba','rss-ithome','rss-nodeseek']) {
  const row=get('SELECT config FROM sources WHERE id = ?',id);
  if (!row) continue;
  const cfg=JSON.parse(row.config);
  for (const f of cfg.feeds ?? []) {
    f.limit=maxPerSource;
    // The original www.smzdm.com/rss/ endpoint serves lifestyle articles
    // linking to post.smzdm.com. The public SMZDM deal RSS is feed.smzdm.com.
    // It is read-only and all item links pass strict host+scheme sanitization.
    if(id==='rss-smzdm') f.url='http://feed.smzdm.com/';
    // Do not require "淘宝/京东" in a merchant product headline.
    f.titleKeywords=id==='rss-smzdm' ? [] : id==='rss-nodeseek'
      ? ['免费','白嫖','限免','福利','赠','free','0元','特价','黑五','优惠','促销','赠送']
      : words;
    f.excludeTitleKeywords=['账号出售','代充','求购','共享账号','拼车','合租','返佣'];
    if(id==='rss-nodeseek') f.includeCategories=['info','promotion'];
  }
  run('UPDATE sources SET config=? WHERE id=?',JSON.stringify(cfg),id);
}
// A free model already available is useful even if it was launched months ago.
const router=get('SELECT config FROM sources WHERE id = ?','openrouter-free');
if(router){const cfg=JSON.parse(router.config);cfg.maxAgeDays=90;run('UPDATE sources SET config=? WHERE id=?',JSON.stringify(cfg),'openrouter-free');}
const results=[];
const reason=(error)=>{const s=String(error||'');return /429|rate.limit/i.test(s)?'rate_limited':/403|forbidden/i.test(s)?'forbidden':/timeout|abort|timed.out/i.test(s)?'timeout':/404/i.test(s)?'not_found':/parse|xml|json|format/i.test(s)?'parse_error':s?'other_error':null};
for(const id of ids){
  try {
    let r=await runSource(id,{maxItems:maxPerSource,log:()=>{}});
    let attempts=1;
    if(r.status==='failed'&&['timeout','other_error'].includes(reason(r.error))){await sleep(1200);r=await runSource(id,{maxItems:maxPerSource,log:()=>{}});attempts++;}
    results.push({id,status:r.status,fetched:r.fetched,inserted:r.inserted,skipped:r.skipped,durationMs:r.durationMs,reason:reason(r.error),attempts});
    console.log(JSON.stringify(results.at(-1)));
  } catch(e) { results.push({id,status:'failed',fetched:0,inserted:0,reason:reason(e),attempts:1}); console.log(JSON.stringify(results.at(-1))); }
  await sleep(300);
}
for(const id of [...regular,...initialOnly])if(!ids.includes(id))results.push({id,status:'not_scheduled',fetched:null,inserted:null});
const items=all("SELECT source_id,title,url,url_key,title_key,summary,published_at,expires_at,category,kind,obtain,price,is_free,score FROM items WHERE status='active' AND id NOT IN (SELECT item_id FROM blocked_items)");
writeFileSync(output,JSON.stringify({items,sources:results,bootstrap,retail}));
if(!results.some(r=>r.status==='ok'||r.status==='degraded')) console.warn('All upstream adapters failed; continue independent discovery and retained queue.');
