/* Dependency-free fixture and league display utilities. */
(function(root,factory){
  const out=factory();
  if(typeof module==='object' && module.exports) module.exports=out;
  if(root) root.CanfordForecast=out;
})(typeof window!=='undefined'?window:null,function(){
  'use strict';
  const key=(home,away)=>`${home}||${away}`;
  const opponent=(f,team)=>f.home===team?f.away:f.home;
  function remainingFixtures(data){
    const club=data.team;
    const names=data.standings.map(t=>t.name).filter(n=>n!==club);
    const finished=new Set((data.results||[]).filter(f=>f.home===club||f.away===club).map(f=>key(f.home,f.away)));
    const scheduled=new Map((data.scheduledFixtures||[]).filter(f=>f.home===club||f.away===club).map(f=>[key(f.home,f.away),f]));
    const list=[];
    for(const name of names){
      for(const [home,away] of [[club,name],[name,club]]){
        const k=key(home,away);
        if(finished.has(k))continue;
        const info=scheduled.get(k)||{};
        list.push({id:k,home,away,opponent:name,date:info.date||null,time:info.time||null,venue:info.venue||null,scheduled:!!info.date});
      }
    }
    return list.sort((a,b)=>{
      if(!!a.date!==!!b.date) return a.date?-1:1;
      if(a.date!==b.date) return (a.date||'').localeCompare(b.date||'');
      return a.opponent.localeCompare(b.opponent)||a.home.localeCompare(b.home);
    });
  }
  function ordinal(n){return n===1?'ST':n===2?'ND':n===3?'RD':'TH'}
  return {key,opponent,remainingFixtures,ordinal};
});
