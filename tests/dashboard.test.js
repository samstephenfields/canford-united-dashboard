const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

const root=path.join(__dirname,'..');
const html=fs.readFileSync(path.join(root,'public/index.html'),'utf8');
const app=fs.readFileSync(path.join(root,'public/assets/app.js'),'utf8');
const stylesheet=fs.readFileSync(path.join(root,'public/assets/styles.css'),'utf8');
const cssMobile=stylesheet.slice(stylesheet.indexOf('/* Mobile-browser typography and layout, including iPhone landscape.'));
const F=require('../public/assets/forecast.js');
const data=JSON.parse(fs.readFileSync(path.join(root,'public/data/season.json'),'utf8'));
const squad=JSON.parse(fs.readFileSync(path.join(root,'public/data/squad.json'),'utf8'));
new vm.Script(app,{filename:'app.js'});

const canonical='https://samstephenfields.github.io/canford-united-dashboard/';
assert(html.includes('<meta property="og:title"'));
assert(html.includes('<meta property="og:description"'));
assert(html.includes('<meta property="og:url" content="'+canonical+'"'));
assert(html.includes('property="og:image" content="'+canonical+'assets/whatsapp-preview.png'));
assert(html.includes('name="twitter:card" content="summary_large_image"'));
const previewBuilder=fs.readFileSync(path.join(root,'scripts/build_social_preview.py'),'utf8');
assert(previewBuilder.includes('Results. Form. The next match.'),
 'Share preview must describe the fact-led site');
assert(!previewBuilder.includes('Predict the run-in.'),
 'Share preview must not promote the removed predictor');
const social=fs.readFileSync(path.join(root,'public/assets/whatsapp-preview.png'));
assert(social.length>10000 && social.length<600000);
assert.equal(social.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
assert.equal(social.readUInt32BE(16),1200);
assert.equal(social.readUInt32BE(20),630);

const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
assert.equal(ids.length,new Set(ids).size,'HTML element IDs must be unique');
for(const id of [
 'current-position','hero-points','hero-played','hero-left','hero-next-fixture',
 'data-status-text',
 'scouting','scouting-details','scout-opponent','scout-card','scout-form-badges','scout-form-summary',
 'scout-match-detail','scout-results-coverage','briefing','briefing-match',
 'briefing-scenarios','league-body','table-note','form','form-badges',
 'form-summary','form-match-detail','stats-ppg','stats-gf','stats-ga',
 'squad','squad-rows','squad-sort','squad-status','squad-subtitle','squad-definitions'
]) assert(ids.includes(id),'Missing factual dashboard element: '+id);
for(const id of ['targets','predictor','forecast','target-rank','forecast-points',
 'projected-mode','actual-mode','fixtures-list','share-predictions',
 'reset-predictions','mobile-projection-rank','shared-mode-banner']){
 assert(!ids.includes(id),'Removed feature still appears in HTML: '+id);
}
assert(!html.includes('Predict the remaining fixtures'));
assert(!html.includes('What would a target finish require?'));
assert(!html.includes('Projected finish'));
assert(html.includes('What does the next result change?'));
assert(html.includes('Next match &amp; opposition'));
assert.equal((html.match(/<section\b/g)||[]).length,5,'There should be one matchweek section, plus other sections');
assert(html.indexOf('id="briefing"')>html.indexOf('id="scouting"'));
assert(html.indexOf('id="scouting-details"')>html.indexOf('id="briefing"'));
assert(!html.includes('class="decision-note"'));
assert(html.includes('Provisional positions use illustrative'));
assert(html.includes('Recorded league standings'));
const order=['01 / MATCHWEEK BRIEFING','02 / LEAGUE TABLE',
 '03 / SEASON FORM','04 / CANFORD SQUAD'];
let at=-1;
for(const section of order){
 const next=html.indexOf(section);
 assert(next>at,'Sections out of order: '+section);
 at=next;
}
assert(!app.includes('renderProjection()'));
assert(!app.includes('function renderPointsTarget()'));
assert(!app.includes('function sharePredictions()'));
assert(!app.includes('STATE.picks'));
assert(!app.includes('F.forecast('),'On-screen computations must not use season-end forecasts');
assert(app.includes('function provisionalNextResult('));
assert(app.includes('function renderPreviousMeetingSquad('));
assert(html.includes('id="previous-meeting-squad"'));
assert(Array.isArray(squad.matchSquads));
for(const record of squad.matchSquads){assert(record.players.length>0);assert.equal(new Set(record.players).size,record.players.length);assert(record.players.every(n=>squad.players.some(p=>p.name===n)));}

assert(!app.includes('function recentOpponentForm('));
assert(app.includes('Match dates require verification'));
assert(app.includes("fetch('data/squad.json',{cache:'no-cache'})"));
assert(app.includes("fetch('data/season.json',{cache:'no-cache'})"));
assert(!app.includes('?ts='+ 'Date.now()'));

const footer=html.slice(html.indexOf('<footer'));
assert(footer.includes('NonLeagueMatters'));

const matches=data.results.filter(r=>r.home===data.team||r.away===data.team);
const own=data.standings.find(r=>r.name===data.team);
assert(own,'The standings must include Canford United');
assert.equal(matches.length,own.played,'Club results should match recorded games played');
const orderedStandings=[...data.standings].sort((a,b)=>b.points-a.points||b.gd-a.gd||a.name.localeCompare(b.name));
assert.deepEqual(data.standings.map(r=>r.name),orderedStandings.map(r=>r.name),
 'The published standings must be ordered by points then goal difference');
const computed=new Map(data.standings.map(r=>[r.name,{
 played:0,won:0,drawn:0,lost:0,gf:0,ga:0,points:0
}]));
for(const r of data.results){
 const h=computed.get(r.home),a=computed.get(r.away);
 assert(h&&a,'Result includes an unknown league team');
 h.played++;a.played++;
 h.gf+=r.homeScore;h.ga+=r.awayScore;
 a.gf+=r.awayScore;a.ga+=r.homeScore;
 if(r.homeScore>r.awayScore){h.won++;a.lost++;h.points+=3;}
 else if(r.homeScore<r.awayScore){a.won++;h.lost++;a.points+=3;}
 else{h.drawn++;a.drawn++;h.points++;a.points++;}
}
for(const row of data.standings){
 const x=computed.get(row.name);
 for(const field of ['played','won','drawn','lost','gf','ga'])
  assert.equal(row[field],x[field],row.name+' '+field+' disagrees with published results');
 assert.equal(row.gd,x.gf-x.ga,row.name+' goal difference disagrees with results');
 assert.equal(row.points,x.points-(row.name==='Poole Borough'?1:0),
  row.name+' points disagree with results');
}
assert(data.scheduledFixtures.every(f=>!data.results.some(r=>r.home===f.home&&r.away===f.away)),
 'A completed fixture must not remain upcoming');

if(data.manualVerifiedAt){
 assert.equal(data.results.length,data.standings.reduce((sum,r)=>sum+r.played,0)/2);
}
assert.equal(squad.season,data.season);
assert.equal(squad.schemaVersion,2);
assert(squad.complete);
assert(squad.players.length>0);
const names=squad.players.map(p=>p.name);
assert.equal(names.length,new Set(names).size);
for(const p of squad.players){
 assert.equal(typeof p.name,'string');
 assert(p.name.trim());
 for(const metric of ['appearances','goals','assists','preAssists','goalInvolvements']){
  assert(Number.isInteger(p[metric]) && p[metric]>=0,'Invalid '+metric+' for '+p.name);
 }
 assert.equal(p.goalInvolvements,p.goals+p.assists+p.preAssists);
 assert(Number.isInteger(p.goalsConcededTotal)&&p.goalsConcededTotal>=0);
 if(p.appearances===0){
  assert.equal(p.goalsConceded,null);
  assert.equal(p.goalsConcededTotal,0);
 }else{
  assert.equal(typeof p.goalsConceded,'number');
  assert(Math.abs(p.goalsConceded*p.appearances-p.goalsConcededTotal)<1e-6);
 }
 assert(p.status==null||p.status==='Left');
 assert(['GK','DEF','MID','ATT'].includes(p.position),'Missing squad position for '+p.name);
}
assert(html.includes('Apps</abbr>'));
assert(html.includes('Goals + assists + pre-assists.'));
assert(html.includes('Goals Conceded'));
assert(html.includes('>Goal Involvements</abbr>'));
assert(stylesheet.includes('.squad-table td.squad-active-metric{font-weight:850'),
 'Only the selected sort metric should be bold');
assert(!stylesheet.includes('.squad-table td:last-child,.squad-active-metric'),
 'Last column must not always be bold');
assert(!stylesheet.includes('.squad-table td.squad-conceded{font-weight'),
 'Goals Conceded should inherit the same font weight as all other metrics');
assert(stylesheet.includes('td:last-child{font-weight:820;color:#263d30}'),
 'Legacy global last-column style should be detected');
assert(stylesheet.includes('.squad-table tbody td{font-weight:400;color:#617069}'),
 'Player-table cells must explicitly override global last-column bold styling');
assert(stylesheet.lastIndexOf('.squad-table tbody td{font-weight:400;color:#617069}') >
       stylesheet.lastIndexOf('td:last-child{font-weight:820;color:#263d30}'),
 'Scoped normal-weight rule must follow the global style');
assert(stylesheet.includes('.squad-table td.squad-active-metric{font-weight:850;color:#0d7850}'),
 'Only the active sorting metric should remain emphasised');
assert(cssMobile.startsWith('/* Mobile-browser typography and layout, including iPhone landscape.'),
 'Dedicated mobile/landscape CSS section is required');
assert(cssMobile.includes('html{-webkit-text-size-adjust:100%;text-size-adjust:100%}'),
 'Disable unintended WebKit text inflation on iPhone landscape');
assert(cssMobile.includes('.squad-definitions p{'),
 'Each definition paragraph should have its own consistent font size');
assert(cssMobile.includes('font-size:12px'),
 'Definitions should use readable fixed typography');
assert(cssMobile.includes('grid-template-columns:repeat(2,minmax(0,1fr))'),
 'Wide views should distribute definitions evenly');
assert(cssMobile.includes('@media(max-width:700px)'),
 'Portrait phone layout should have explicit small-screen rules');
assert(cssMobile.includes('(orientation:landscape) and (max-height:600px)'),
 'Short landscape viewports must receive mobile-specific layout');
assert(cssMobile.includes('.squad-scroll{width:100%;max-width:100%;touch-action:pan-x pan-y}'),
 'Statistics table must remain independently scrollable');
assert(html.includes('styles.css?v=20261129-streamlined'),
 'Updated mobile CSS must bypass browser caches');
assert(html.includes('class="mobile-section-nav"'));
assert(html.includes('Swipe sideways for all league columns.'));
assert(stylesheet.includes('env(safe-area-inset-bottom,0px)'));
assert(stylesheet.includes('prefers-reduced-motion:reduce'));
assert(stylesheet.includes('min-width:48px;min-height:48px'));
assert(!html.includes('>GI</abbr>'));
assert(!html.includes('class="header-link"'));
assert(!html.includes('id="stats-gd"'));
assert(html.includes('<details class="squad-definitions-toggle">'));
assert(!app.includes('View scouting details'));
assert(!app.includes('Recent opposition results:'));
assert(html.includes('Review any league opponent, including teams already played twice.'));
assert(html.includes('A squad-level average, not individual defensive responsibility.'));
assert(!html.includes('id="squad-source"'),'Private workbook link must not be published');

function dashboard(){
 const elements=new Map(),errors=[];
 const el=id=>{
  assert(ids.includes(id),'JS refers to missing element '+id);
  if(!elements.has(id)){
   elements.set(id,{
    id,textContent:'',innerHTML:'',value:'',href:'',dataset:{},style:{},
    listeners:{},attrs:{},hidden:true,scrollLeft:0,scrollWidth:300,
    classList:{toggle(){},add(){},remove(){}},
    setAttribute(k,v){this.attrs[k]=v;},
    addEventListener(k,fn){this.listeners[k]=fn;},
    closest(){return {classList:{toggle(){}}};},
    scrollIntoView(){},focus(){},select(){}
   });
  }
  return elements.get(id);
 };
 const document={getElementById:el,querySelectorAll(){return []},execCommand(){return false}};
 const window={CanfordForecast:F,location:{href:canonical,hash:''}};
 const fetch=async url=>({ok:true,json:async()=>url.includes('squad.json')?squad:data});
 const injected=app.replace(/\n init\(\);/, '\n window.__canfordTest={provisionalNextResult,oppositionImpact,scoutingMetricRank};\n init();');
 assert(injected.includes('window.__canfordTest'));
 vm.runInNewContext(injected,{document,window,fetch,Date,Intl,URL,console:{
  error(error){errors.push(String(error));},log(){}
 }},{filename:'app.js'});
 return {el,window,errors};
}

async function run(){
 const site=dashboard();
 await new Promise(resolve=>setImmediate(resolve));
 assert.deepEqual(site.errors,[]);
 assert(site.el('league-body').innerHTML.includes(data.team));
 assert.match(site.el('table-note').textContent,/Recorded league standings/);
 assert(site.el('squad-rows').innerHTML.includes(squad.players[0].name));
 assert(site.el('squad-rows').innerHTML.includes('Dean Fields'));
 assert(site.el('squad-rows').innerHTML.includes(' (ATT)'));
 assert(site.el('squad-rows').innerHTML.includes('squad-player-position'));
 assert(site.el('squad-rows').innerHTML.includes('17 conceded / 8 squad appearances'));
 assert(site.el('squad-rows').innerHTML.includes('2.1'));
 assert(site.el('squad-rows').innerHTML.includes('squad-conceded'));
 assert.equal((site.el('squad-rows').innerHTML.match(/<tr>/g)||[]).length,squad.players.length);
 assert.match(site.el('squad-subtitle').textContent,/club-recorded league statistics/);
 assert(site.el('form-badges').innerHTML.length>30);
 assert(site.el('scout-card').innerHTML.length>30);
 assert.equal((site.el('scout-card').innerHTML.match(/scout-metric-rank/g)||[]).length,4);
 const metricRank=site.window.__canfordTest.scoutingMetricRank;
 const sample=[{points:4,gf:4,ga:2,played:2},{points:8,gf:8,ga:4,played:4},{points:9,gf:3,ga:6,played:3},{points:0,gf:0,ga:0,played:0}];
 assert.equal(metricRank(sample,sample[0],'gf').rank,1);
 assert.equal(metricRank(sample,sample[0],'gf').tied,true);
 assert.equal(metricRank(sample,sample[0],'ga').rank,1);
 assert.equal(metricRank(sample,sample[2],'ga').rank,3);
 assert.equal(metricRank(sample,sample[0],'ppg').rank,2);
 assert.equal(metricRank(sample,sample[0],'ppg').total,3);
 assert.equal(metricRank(sample,sample[3],'ppg').rank,null);
 assert.equal(metricRank(sample,sample[0],'points').rank,3);
 for(const metric of ['ppg','gf','ga'])assert.match(site.el('stats-'+metric+'-rank').textContent,/of \d+/);
 assert(site.el('briefing-match').innerHTML.length>30);
 assert(site.el('briefing-scenarios').innerHTML.length===0 ||
        (site.el('briefing-scenarios').innerHTML.match(/briefing-case/g)||[]).length===3);
 for(const metric of ['appearances','goals','assists','preAssists','goalInvolvements','goalsConceded']){
  site.el('squad-sort').listeners.change({target:{value:metric}});
  assert.equal(site.el('squad-sort').value,metric);
 }
 const scout='Westland Sports Reserves';
 site.el('scout-opponent').listeners.change({target:{value:scout}});
 assert(site.el('scout-card').innerHTML.includes('Westland'));
 const previousSquadMarkup=site.el('previous-meeting-squad').innerHTML;
 const todayUK=new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/London',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());
 const dateKey=['year','month','day'].map(k=>todayUK.find(p=>p.type===k).value).join('-');
 const nextFixtures=data.scheduledFixtures.filter(f=>f.date>=dateKey&&!data.results.some(r=>r.home===f.home&&r.away===f.away)).sort((a,b)=>a.date.localeCompare(b.date)).slice(0,1);
 for(const f of nextFixtures){
  assert(previousSquadMarkup.includes(F.opponent(f,data.team)));
  if(!data.results.some(r=>r.home===f.away&&r.away===f.home&&r.date<f.date))assert(previousSquadMarkup.includes('N/A'));
 }
 assert.equal(site.el('previous-meeting-squad').hidden,nextFixtures.length===0);

 const previousSquadHidden=site.el('previous-meeting-squad').hidden;
 site.el('scout-opponent').listeners.change({target:{value:'Parley'}});
 assert.equal(site.el('previous-meeting-squad').innerHTML,previousSquadMarkup);
 assert.equal(site.el('previous-meeting-squad').hidden,previousSquadHidden);
 site.el('scout-opponent').listeners.change({target:{value:scout}});
 const opponentMarkup=site.el('scout-opponent').innerHTML;
 const allOpponents=data.standings.filter(t=>t.name!==data.team).map(t=>t.name);
 const openOpponents=new Set(F.remainingFixtures(data).map(f=>f.opponent));
 assert.equal((opponentMarkup.match(/<option /g)||[]).length,allOpponents.length,
  'All league opponents, not just future opponents, must be selectable');
 assert(opponentMarkup.includes('<optgroup label="Still to play">'));
 assert(opponentMarkup.includes('<optgroup label="Fixtures completed">'));
 assert(opponentMarkup.indexOf('Still to play')<opponentMarkup.indexOf('Fixtures completed'));
 for(const opponent of allOpponents){
  assert(opponentMarkup.includes('value="'+opponent.replace(/&/g,'&amp;')+'"'),
   'Missing opponent '+opponent);
 }
 const completed=allOpponents.filter(x=>!openOpponents.has(x));
 assert(completed.includes('Westland Sports Reserves'),
  'Westlands are a completed opponent after the two recorded meetings');
 for(const name of completed){
  assert(opponentMarkup.indexOf(name)>opponentMarkup.indexOf('Fixtures completed'),
   'Completed opponent should appear below the group label: '+name);
 }
 assert(site.el('scout-card').innerHTML.includes('League fixtures completed'),
  'Completed opponent should not claim that another fixture is TBC');

 const scoutChips=site.el('scout-form-badges').innerHTML;
 const matchCount=data.results.filter(r=>r.home===scout||r.away===scout).length;
 assert.equal((scoutChips.match(/data-scout-match-index=/g)||[]).length,matchCount);
 if(matchCount){
  site.el('scout-form-badges').listeners.click({
   target:{closest:()=>({dataset:{scoutMatchIndex:'0'}})}
  });
  assert(site.el('scout-match-detail').innerHTML.length>30);
 }
 const resultChips=site.el('form-badges').innerHTML;
 assert.equal((resultChips.match(/data-match-index=/g)||[]).length,matches.length);
 if(matches.length){
  site.el('form-badges').listeners.click({
   target:{closest:()=>({dataset:{matchIndex:'0'}})}
  });
  assert(site.el('form-match-detail').innerHTML.length>30);
 }
 const remaining=F.remainingFixtures(data);
 if(remaining.length){
  const fixture=remaining[0];
  const current=own.points;
  const calc=site.window.__canfordTest.provisionalNextResult;
  const win=calc(fixture,'win'),draw=calc(fixture,'draw'),loss=calc(fixture,'loss');
  assert.equal(win.points,current+3);
  assert.equal(draw.points,current+1);
  assert.equal(loss.points,current);
  const opp=F.opponent(fixture,data.team),oppPoints=data.standings.find(r=>r.name===opp).points;
  assert.equal(win.opponentPoints,oppPoints);
  assert.equal(draw.opponentPoints,oppPoints+1);
  assert.equal(loss.opponentPoints,oppPoints+3);
  assert.equal(win.gap,current-oppPoints+3);
  assert.equal(draw.gap,current-oppPoints);
  const impact=site.window.__canfordTest.oppositionImpact;
  assert.match(impact({beforeGap:0,gap:3},'Stars FC','win'),/above Stars FC, 3 points clear/);
  assert.match(impact({beforeGap:-1,gap:-1},'Stars FC','draw'),/gap to Stars FC at 1 point/);
  assert.match(impact({beforeGap:-3,gap:0,goalDifferenceGap:1},'Stars FC','win'),/level on points.*ahead on goal difference/);
  assert.match(impact({beforeGap:15,gap:18},'Poppies','win'),/15 points to 18 points/);
  for(const item of [win,draw,loss])
   assert(item.position>=1 && item.position<=data.standings.length);
 }
 console.log('Factual dashboard, matchweek comparison, scouting, league table, form and squad tests passed');
}
run().catch(e=>{console.error(e);process.exitCode=1});
