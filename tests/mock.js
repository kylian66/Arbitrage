(()=>{
const DB={q:[],ans:[]};
const cats={macroeconomie:'macroeconomie','finance-de-marche':'finance-de-marche'};
for(let i=1;i<=6;i++)DB.q.push({id:'q'+i,title:'Titre '+i,content:'Énoncé '+i+' $x^2$',explanation:'Corr '+i,difficulty:(i%3)+1,is_premium:false,created_at:'2026-01-0'+i,companies:i<3?['Citadel']:[],jobs:[],desks:[],cat:i<4?'finance-de-marche':'macroeconomie',theme:i<4?'options':'taux',ch:[0,1,2,3].map(k=>({id:i*10+k,text:'Rep '+i+'-'+k,ok:k===2}))});
const today=()=>new Date().toISOString().slice(0,10);
const xpBase=d=>d==1?10:d==2?20:d==3?40:60;
const J=(o,s=200)=>new Response(JSON.stringify(o),{status:s,headers:{'Content-Type':'application/json'}});
const of=window.fetch;window.__calls=[];
window.__ws=[];window.WebSocket=class{constructor(url){this.url=url;this.readyState=0;this.sent=[];window.__ws.push(this);setTimeout(()=>{this.readyState=1;this.onopen&&this.onopen();},20);}send(m){this.sent.push(m);}close(){this.readyState=3;}};
window.fetch=async(u,op)=>{u=String(u);
 if(u.includes('okx.com')){window.__okx=(window.__okx||[]);window.__okx.push(u);if(u.includes('candles')){const base=Math.floor(Date.now()/60000)*60000;return J({data:Array.from({length:40},(_,i)=>[String(base-i*60000),'100','110','90',String(100+(i%5)),'5','500','500',i?'1':'0'])});}return J({data:[]});}
 if(!u.includes('/rest/v1/'))return of(u,op);
 const p=u.split('/rest/v1/')[1],body=op?.body?JSON.parse(op.body):{};window.__calls.push((op?.method||'GET')+' '+p.slice(0,60));
 if(p.startsWith('quizz_engine_question?select')){if(p.includes('content'))return J({message:'permission denied for column content'},403);return J(DB.q.map(q=>({id:q.id,title:q.title,difficulty:q.difficulty,is_premium:false,created_at:q.created_at,kind:q.kind||'mcq',unit:q.unit||'',companies:q.companies,jobs:q.jobs,desks:q.desks,category:{slug:q.cat},theme:{name:q.theme}})));}
 if(p==='rpc/my_progress'){const m={};DB.ans.forEach(a=>{m[a.q]=m[a.q]||{question_id:a.q,correct_ever:false,attempts:0};m[a.q].correct_ever=m[a.q].correct_ever||a.correct;m[a.q].attempts++;});return J(Object.values(m));}
 if(p==='rpc/my_stats'){const days={},xd={};let tot=0;DB.ans.forEach(a=>{days[a.day]=(days[a.day]||0)+1;xd[a.day]=(xd[a.day]||0)+a.xp;tot+=a.xp;});return J({xp_total:tot,xp_week:tot,answered:new Set(DB.ans.map(a=>a.q)).size,mastered:new Set(DB.ans.filter(a=>a.correct).map(a=>a.q)).size,streak:DB.ans.length?1:0,days,xp_days:xd});}
 if(p==='rpc/quiz_fetch')return J(body.ids.map(id=>{const q=DB.q.find(x=>x.id===id);return {qid:id,qtext:q.content,kind:q.kind||'mcq',unit:q.unit||'',choices:q.ch.map(c=>({id:c.id,text:c.text}))};}));
 if(p==='rpc/quiz_answer'&&DB.q.find(x=>x.id===body.qid).kind==='numeric'){const q=DB.q.find(x=>x.id===body.qid);const v=body.val==null?null:parseFloat(String(body.val).replace(/\s/g,'').replace(',','.'));const ok=v!=null&&!isNaN(v)&&Math.abs(v-q.val)<=q.tol+1e-12;const mine=DB.ans.filter(a=>a.q===q.id);const tdone=mine.some(a=>a.day===today());const pts=(ok&&!mine.some(a=>a.correct)&&!tdone)?xpBase(q.difficulty):0;if(!tdone)DB.ans.push({q:q.id,correct:ok,xp:pts,day:today()});return J({correct:ok,explanation:q.explanation,xp:pts,total_xp:DB.ans.reduce((s,a)=>s+a.xp,0),first_try:!mine.length,kind:'numeric',correct_value:q.val,unit:q.unit,tolerance:q.tol,tolerance_mode:q.mode});}
 if(p==='rpc/quiz_answer'){const q=DB.q.find(x=>x.id===body.qid),cid=q.ch.find(c=>c.ok).id,ok=body.choice===cid;const mine=DB.ans.filter(a=>a.q===q.id);const prevOk=mine.some(a=>a.correct),prevAny=mine.length>0,tdone=mine.some(a=>a.day===today());let pts=0;if(ok&&!prevOk&&!tdone)pts=prevAny?xpBase(q.difficulty)/2:xpBase(q.difficulty);if(!tdone)DB.ans.push({q:q.id,correct:ok,xp:pts,day:today()});else pts=0;const tot=DB.ans.reduce((s,a)=>s+a.xp,0);return J({correct:ok,correct_choice_id:cid,explanation:q.explanation,xp:pts,total_xp:tot,first_try:!prevAny});}
 if(p==='rpc/get_question'){const q=DB.q.find(x=>x.id===body.qid);if(!DB.ans.some(a=>a.q===q.id)&&!window.__admin)return J({message:'question locked'},403);if(q.kind==='numeric')return J({content:q.content,explanation:q.explanation,kind:'numeric',unit:q.unit,answer_value:q.val,tolerance:q.tol,tolerance_mode:q.mode,choices:[]});return J({content:q.content,explanation:q.explanation,choices:q.ch.map(c=>({id:c.id,text:c.text,is_correct:c.ok}))});}
 if(p==='rpc/leaderboard'){const L=[['Alice Martin',420,12],['Bob',310,9],['Joueur',60,2],['Dan',50,3]];return J(L.map((x,i)=>({rnk:i+1,name:x[0],xp:x[1],xp_total:x[1]*3,mastered:x[2],last_day:today(),me:x[0]==='Joueur',user_id:'u'+i,avatar:i==0?'owl':null,badge:i==0?'night':null,job:i==0?'Analyste Equity':null})));}
 if(p==='rpc/daily_ids')return J(DB.q.slice(0,5).map(q=>q.id));
 if(p==='rpc/daily_board')return J([{rnk:1,name:'Alice Martin',correct:5,xp:90,me:false}]);
 if(p==='rpc/my_extra')return J({night:true,weekend:false,best_run:11,marathon:3,hard:12,daily_any:true,daily_perfect:false});
 if(p==='rpc/public_profile')return J({name:'Alice Martin',job:'Analyste Equity — BNP',avatar:'owl',badge:'night',xp_total:1260,mastered:42,private:false});
 if(p.startsWith('profiles?id=eq.')&&op?.method==='PATCH'){window.__patch=body;return new Response(null,{status:204});}
 if((p.startsWith('quizz_engine_question')||p.startsWith('quizz_engine_choice'))&&op?.method&&op.method!=='GET'){window.__writes=(window.__writes||[]);window.__writes.push([op.method,p.slice(0,60),body]);return J([{id:'new1'}],201);}
 if(p.startsWith('quizz_engine_category')||p.startsWith('quizz_engine_theme'))return J([{id:1,name:'x',slug:'finance-de-marche',category_id:1}],op?.method==='POST'?201:200);
 if(p==='rpc/admin_dup_check')return J([]);
 if(p==='rpc/market_add_symbol'){window.__added=body.p_ticker;return body.p_ticker==='BAD'?J({message:'ticker invalide'},400):J({sym:'Y.'+body.p_ticker,created:true});}
 if(p.startsWith('market_')){   // fixtures de test (aucune valeur réelle) pour le cache de marché
  if(window.__mkErr)return J({message:'boom'},500);
  const SY=[['IDX.SPX','yahoo'],['IDX.CAC','yahoo'],['VOL.VIX','yahoo'],['FX.EUR','yahoo'],['FX.JPY','yahoo'],['CMD.BRENT','yahoo'],['EQ.AAPL','yahoo'],['EQ.MSFT','yahoo'],['EQ.NVDA','yahoo'],['EQ.AMZN','yahoo'],['EQ.MC','yahoo'],['GOV.US.10Y','treasury'],['GOV.EA.10Y','ecb'],['RATE.DFR','ecb'],['RATE.SNB','bis']];
  const Q={'IDX.SPX':[5000,4950],'IDX.CAC':[8000,8100],'VOL.VIX':[15,16],'FX.EUR':[1.1,1.09],'FX.JPY':[.0066,.0067],'CMD.BRENT':[80,82],'EQ.AAPL':[200,198],'EQ.MSFT':[400,402],'EQ.NVDA':[900,880],'EQ.AMZN':[180,181],'EQ.MC':[700,690],'GOV.US.10Y':[4.25,4.20],'GOV.EA.10Y':[2.5,2.45],'RATE.DFR':[3,3],'RATE.SNB':[0,0]};
  const CXF=[['CX.BTC','Bitcoin',60000,59000,{rank:1,mcap:1200,vol:40,chg7d:3.5}],['CX.ETH','Ethereum',1700,1750,{rank:2,mcap:200,vol:20,chg7d:-2}],['CX.SOL','Solana',150,149,{rank:3,mcap:70,vol:5}],['CXG.CAP','Capitalisation',2100,2000],['CXG.VOL','Volume',80,null],['CXG.BTCD','Dom BTC',57.8,null],['CXG.ETHD','Dom ETH',9.7,null],['CXG.FNG','Fear',12,19]];
  if(p.startsWith('market_symbols'))SY.push(...CXF.filter(c=>!SY.some(s=>s[0]===c[0])).map(c=>[c[0],c[0]==='CXG.FNG'?'alternative':'coingecko']));
  if(p.startsWith('market_symbols')&&!window.__noCx)return J(SY.map(([sym,provider])=>({sym,name:(CXF.find(c=>c[0]===sym)||[0,sym.split('.').pop()])[1],provider,sector:'',region:'',domain:null})));
  CXF.forEach(c=>{if(!SY.some(s=>s[0]===c[0]))SY.push([c[0],c[0]==='CXG.FNG'?'alternative':'coingecko']);Q[c[0]]=[c[2],c[3]];});
  if(p.startsWith('market_fundamentals'))return J([...CXF.filter(c=>c[4]).map(c=>({sym:c[0],data:c[4]})),{sym:'EQ.AAPL',data:{mcap:1234.5,pe:30.1,yield:.5,hi52:210,lo52:150,ccy:'USD'}},{sym:'EQ.MSFT',data:{mcap:900,ccy:'USD'}},{sym:'EQ.NVDA',data:{mcap:700,ccy:'USD'}},{sym:'EQ.AMZN',data:{mcap:500,ccy:'USD'}},{sym:'EQ.MC',data:{mcap:300,ccy:'EUR'}}]);
  if(p.startsWith('market_symbols'))return J(SY.map(([sym,provider])=>({sym,name:sym.split('.').pop(),provider,sector:'',region:'',domain:null})));
  if(p.startsWith('market_quotes'))return J(SY.map(([sym,provider])=>({sym,last:Q[sym][0],open:Q[sym][0],hi:Q[sym][0]+1,lo:Q[sym][0]-1,prev_close:Q[sym][1],state:'REGULAR',src_ts:provider==='yahoo'?new Date().toISOString():new Date().toISOString().slice(0,10)+'T00:00:00+00:00',ts:window.__old&&provider==='yahoo'?new Date(Date.now()-26*3600e3).toISOString():new Date().toISOString()})));
  if(p.startsWith('market_hist')){const t=[],v=[];for(let i=0;i<30;i++){t.push(1700000000+i*86400);v.push(100+i);}return J([{t,v}]);}
  if(p.startsWith('market_events')){const at=h=>new Date(Date.now()+h*3600e3).toISOString(),ev=(id,h,country,title,imp)=>({id,at:at(h),country,title,imp,prev:'1.0%',fcst:'1.2%',actual:null});
    return J([ev(9,-2,'US','Évènement test passé',2),ev(1,1,'US','Évènement test US',3),ev(2,2,'EU','German Évènement test',2),ev(8,.5,'AU','Évènement test AU',3),ev(3,3,'JP','Évènement test JP',3),ev(4,4,'ALL','Évènement test mondial',2)]);}
  if(p.startsWith('market_news')){const bc=/tag=eq\.Macro/.test(decodeURIComponent(p)),ALL=[{id:'n1',ts:new Date(Date.now()-3600e3).toISOString(),title:'Titre test',url:'https://example.com/a',src:'BCE',tag:'Macro',imp:2,sym:null},{id:'n2',ts:new Date(Date.now()-60e3).toISOString(),title:'Titre marché récent',url:'https://example.com/b',src:'Yahoo Finance',tag:'Marchés',imp:1,sym:'EQ.AAPL'},...Array.from({length:30},(_,i)=>({id:'f'+i,ts:new Date(Date.now()-(120+i)*1e3).toISOString(),title:'Flot '+i,url:'https://example.com/f'+i,src:i%2?'Yahoo':'Yahoo Finance Video',tag:'Marchés',imp:1,sym:null})),
    {id:'bc2',ts:new Date(Date.now()-20*3600e3).toISOString(),title:'Discours ancien',url:'https://example.com/c',src:'Fed',tag:'Macro',imp:1,sym:null}];
    ALL.push({id:'cx1',ts:new Date(Date.now()-30e3).toISOString(),title:'Titre crypto test',url:'https://example.com/cx',src:'CoinDesk',tag:'Crypto',imp:1,sym:'CX.BTC'});
    const want=(decodeURIComponent(p).match(/tag=eq\.([^&]+)/)||[])[1];return J(ALL.filter(n=>want?n.tag===want:(n.tag==='Macro')===bc).sort((a,b)=>b.ts.localeCompare(a.ts)));}
  if(p.startsWith('market_fundamentals'))return J([{sym:'EQ.AAPL',data:{mcap:1234.5,pe:30.1,yield:.5,hi52:210,lo52:150,ccy:'USD'}},{sym:'EQ.MSFT',data:{mcap:900,ccy:'USD'}},{sym:'EQ.NVDA',data:{mcap:700,ccy:'USD'}},{sym:'EQ.AMZN',data:{mcap:500,ccy:'USD'}},{sym:'EQ.MC',data:{mcap:300,ccy:'EUR'}}]);
  return J([]);}
 return of(u,op);};
DB.q.push({id:'q7',title:'Delta ATM',content:'Delta d\'un call ATM ?',explanation:'Environ 0,5',difficulty:2,is_premium:false,created_at:'2026-01-07',companies:[],jobs:[],desks:[],cat:'finance-de-marche',theme:'options',kind:'numeric',unit:'',val:0.52,tol:0.01,mode:'abs',ch:[]});
window.__DB=DB;
})();
