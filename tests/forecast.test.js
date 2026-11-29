const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const F=require('../public/assets/forecast.js');
const data=JSON.parse(fs.readFileSync(path.join(__dirname,'../public/data/season.json'),'utf8'));
const fixtures=F.remainingFixtures(data);
const own=data.standings.find(t=>t.name===data.team);
assert(own,'Canford must be in the saved table');
assert.equal(fixtures.length,data.totalMatchesPerTeam-own.played);
assert.equal(data.results.filter(r=>r.home===data.team||r.away===data.team).length,own.played);
assert.equal(new Set(fixtures.map(f=>f.id)).size,fixtures.length);
for(const fixture of fixtures){
 assert.equal(fixture.id,F.key(fixture.home,fixture.away));
 assert.equal(fixture.opponent,F.opponent(fixture,data.team));
 assert(!data.results.some(r=>r.home===fixture.home&&r.away===fixture.away));
}
assert.deepEqual(Object.keys(F).sort(),['key','opponent','ordinal','remainingFixtures']);
assert.equal(F.ordinal(1),'ST');
assert.equal(F.ordinal(2),'ND');
assert.equal(F.ordinal(3),'RD');
assert.equal(F.ordinal(11),'TH');
console.log('Fixture utility tests passed');
