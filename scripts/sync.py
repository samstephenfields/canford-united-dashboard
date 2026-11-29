#!/usr/bin/env python3
"""Refresh a 2026/27 Dorset Senior League snapshot from NonLeagueMatters.

Never publish unverified or partially parsed results. Keep the last verified
snapshot when the source cannot be fetched or has changed its markup.
"""
import copy
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / 'public' / 'data' / 'season.json'
DIVISION_ID = '69783872'
TEAM = 'Canford United'

ALIASES = {
    'canford united first': TEAM,
    'canford united': TEAM,
    'stars football academy stars fc': 'Stars FC',
    'stars fc': 'Stars FC',
    'stars': 'Stars FC',
    'maiden newton & cattistock first': 'Maiden Newton & Cattistock',
    'maiden newton & cattistock': 'Maiden Newton & Cattistock',
    'cobham sports fc reserves': 'Cobham Sports Reserves',
    'cobham sports reserves': 'Cobham Sports Reserves',
    'parley football club': 'Parley',
    'parley': 'Parley',
    'bournemouth sports reserves': 'Bournemouth Sports Reserves',
    'shaftesbury reserves': 'Shaftesbury Reserves',
    'tisbury united first': 'Tisbury United',
    'tisbury united': 'Tisbury United',
    'westland sports reserves': 'Westland Sports Reserves',
    'bournemouth poppies reserves': 'Bournemouth Poppies Reserves',
    'bournemouth reserves': 'Bournemouth Poppies Reserves',
    'poole borough first': 'Poole Borough',
    'poole borough': 'Poole Borough',
}

def pick(obj, *keys, default=None):
    if not isinstance(obj, dict):
        return default
    index = {str(k).lower(): v for k, v in obj.items()}
    for key in keys:
        if key.lower() in index and index[key.lower()] is not None:
            return index[key.lower()]
    return default

def canonical(name):
    text = ' '.join(str(name or '').split()).strip().lower()
    if text not in ALIASES:
        raise ValueError('Unrecognized team (requires name mapping): ' + str(name))
    return ALIASES[text]

def number(value):
    if isinstance(value, bool):
        raise ValueError('Boolean number received')
    if isinstance(value, (int,float)) and value == int(value):
        return int(value)
    value = str(value).strip().replace('−','-').replace('*','')
    return int(value)

def parse_date(value):
    if not value:
        raise ValueError('Missing fixture date')
    text = str(value).strip()
    for spec in ('%d/%m/%y %H:%M','%d/%m/%Y %H:%M','%a %d %b %y %H:%M','%a %d %b %Y %H:%M','%a %d %B %Y %H:%M','%d %b %y %H:%M','%d %b %Y %H:%M','%Y-%m-%dT%H:%M:%S','%Y-%m-%dT%H:%M:%SZ','%d/%m/%y','%d/%m/%Y','%a %d %b %y','%a %d %b %Y','%a %d %B %Y','%d %b %y','%d %b %Y','%d %B %Y','%Y-%m-%d'):
        try:
            date = dt.datetime.strptime(text,spec)
            return date.strftime('%Y-%m-%d'), date.strftime('%H:%M') if ':' in text else None
        except ValueError:
            pass
    raise ValueError('Unrecognized date: '+text)

def standings_from_api(raw,previous):
    rows = raw if isinstance(raw,list) else pick(raw,'table','standings','leagueTable')
    if not isinstance(rows,list):
        raise ValueError('Missing table array in response')
    original={r['name']:r for r in previous['standings']}
    normalized=[]
    for row in rows:
        name=canonical(pick(row,'teamName','team','name'))
        played=number(pick(row,'gamesPlayed','played','p'))
        won=number(pick(row,'gamesWon','won','w'))
        drawn=number(pick(row,'gamesDrawn','drawn','d'))
        lost=number(pick(row,'gamesLost','lost','l'))
        gd=number(pick(row,'goalDifference','gd'))
        points=number(pick(row,'points','pts'))
        if played!=won+drawn+lost or played>20 or played<0:
            raise ValueError(f'Invalid WDL for {name}')
        if points>won*3+drawn:
            raise ValueError(f'Unexpected points for {name}')
        older=original.get(name,{})
        gf=older.get('gf') if older.get('played')==played else None
        ga=older.get('ga') if older.get('played')==played else None
        normalized.append({'name':name,'played':played,'won':won,'drawn':drawn,'lost':lost,'gd':gd,'points':points,'gf':gf,'ga':ga})
    if len(normalized)!=len(previous['standings']) or set(r['name'] for r in normalized)!=set(original):
        raise ValueError('Table membership mismatch; manual review needed')
    return sorted(normalized,key=lambda r:(-r['points'],-r['gd'],r['name']))

def results_from_api(raw,standings,previous_results=None):
    rows=raw if isinstance(raw,list) else pick(raw,'results','matches')
    if not isinstance(rows,list):
        raise ValueError('Missing results array')
    output=[]
    for row in rows:
        home=canonical(pick(row,'homeTeam','home'))
        away=canonical(pick(row,'awayTeam','away'))
        if home==away:raise ValueError('A team is playing itself')
        date,_=parse_date(pick(row,'fixtureDateTime','dateTime','date'))
        hs=pick(row,'homeScore','homeGoals')
        ass=pick(row,'awayScore','awayGoals')
        if hs is None or ass is None:
            nums=re.match(r'^\s*(\d+)\s*[-–]\s*(\d+)',str(pick(row,'score','fullScore',default='')))
            if not nums:raise ValueError('Missing score for '+str(row))
            hs,ass=nums.groups()
        hs,ass=number(hs),number(ass)
        if hs<0 or ass<0:raise ValueError('Negative score')
        output.append({'date':date,'home':home,'away':away,'homeScore':hs,'awayScore':ass})
    # Some Full-Time views expose a limited recent-results window.
    # Merge newly fetched pairings with previously verified matches, so a
    # partial response cannot erase the season history.
    unique={(r['home'],r['away']):dict(r) for r in (previous_results or [])}
    for row in output:
        unique[(row['home'],row['away'])]=row
    output=sorted(unique.values(),key=lambda r:(r['date'],r['home'],r['away']))
    counts={x['name']:0 for x in standings}
    totals={x['name']:[0,0] for x in standings}
    for r in output:
        if r['home'] not in counts or r['away'] not in counts:
            raise ValueError('Result includes a team outside this league')
        counts[r['home']]+=1;counts[r['away']]+=1
        totals[r['home']][0]+=r['homeScore'];totals[r['home']][1]+=r['awayScore']
        totals[r['away']][0]+=r['awayScore'];totals[r['away']][1]+=r['homeScore']
    for r in standings:
        name=r['name']
        if counts[name]>r['played']:
            raise ValueError('More result rows than games played for '+name)
        # Require every Canford match: otherwise the predictor would miscount
        # the remaining fixtures and the captain's season view would be wrong.
        if name==TEAM and counts[name]!=r['played']:
            raise ValueError('Missing Canford league results; retaining previous snapshot')
        if counts[name]==r['played']:
            gf,ga=totals[name]
            if gf-ga!=r['gd']:
                raise ValueError('Goals conflict with league GD for '+name)
            r['gf'],r['ga']=gf,ga
        else:
            r['gf'],r['ga']=None,None
    return output

def fixtures_from_api(raw,results,previous):
    rows=raw if isinstance(raw,list) else pick(raw,'fixtures','matches')
    if not isinstance(rows,list):raise ValueError('Missing fixture array')
    finished={(x['home'],x['away']) for x in results}
    output={}
    for row in rows:
        home=canonical(pick(row,'homeTeam','home'))
        away=canonical(pick(row,'awayTeam','away'))
        if TEAM not in (home,away) or (home,away) in finished:continue
        try:
            date,time=parse_date(pick(row,'fixtureDateTime','dateTime','date'))
        except ValueError:
            continue  # The league has not scheduled this match yet.
        output[(home,away)]={'date':date,'time':time or 'Time TBC','home':home,'away':away,'venue':str(pick(row,'location','venue',default='Venue TBC'))}
    # Preserve previously published fixtures if a temporary API issue returns
    # fewer fixtures; completed matches are always removed.
    for old in previous['scheduledFixtures']:
        pair=(old['home'],old['away'])
        if pair not in finished and pair not in output:
            output[pair]=old
    return sorted(output.values(),key=lambda r:(r['date'],r['home']))

def preserve_club_dates(results, verified_dates):
    corrected = []
    for result in results:
        row = result.copy()
        if TEAM in (row["home"], row["away"]):
            key = row["home"] + "|" + row["away"]
            if key in verified_dates:
                row["date"] = verified_dates[key]
        corrected.append(row)
    return sorted(corrected, key=lambda r: (r["date"], r["home"], r["away"]))


def refresh_fixtures():
    # Fixture access is independent of results validation, so an incomplete
    # results response cannot stop the upcoming fixture update.
    from nonleague_matters import fetch_fixtures
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    try:
        incoming = fetch_fixtures()
        data["scheduledFixtures"] = fixtures_from_api(incoming, data["results"], data)
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()
        data["scheduledFixtures"] = [f for f in data["scheduledFixtures"] if f["date"] >= today]
        data["fixtureCheckStatus"] = "ok"
        data["fixturesCheckedAt"] = dt.datetime.now(dt.timezone.utc).isoformat()
        tmp = DATA_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(DATA_PATH)
        print("Upcoming fixtures refreshed from NonLeagueMatters")
    except (HTTPError, URLError, TimeoutError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, OSError) as exc:
        data["fixtureCheckStatus"] = "failed"
        data["fixturesCheckedAt"] = dt.datetime.now(dt.timezone.utc).isoformat()
        tmp = DATA_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(DATA_PATH)
        print("::warning::NonLeagueMatters fixtures unavailable; retaining saved fixtures: " + str(exc))


def sync():
    previous=json.loads(DATA_PATH.read_text(encoding='utf-8'))
    # NonLeagueMatters is the primary league-wide results source. It includes
    # all clubs, unlike the private sheet which only tracks Canford matches.
    from nonleague_matters import fetch_nonleague
    incoming = fetch_nonleague()
    next_data = copy.deepcopy(previous)
    expected = {row["name"] for row in previous["standings"]}
    old_results = {(r["home"], r["away"]): r for r in previous["results"]}
    fresh = {(r["home"], r["away"]): r for r in incoming}
    if not set(fresh).issuperset(old_results):
        raise ValueError("NonLeagueMatters omitted previously verified results")
    if len(incoming) < len(old_results):
        raise ValueError("NonLeagueMatters returned fewer results than saved")
    if any(r["home"] not in expected or r["away"] not in expected for r in incoming):
        raise ValueError("Unexpected club in NonLeagueMatters results")
    if len(incoming) != len(fresh):
        raise ValueError("Duplicate league fixture")
    season_start = int(previous["season"].split("/")[0])
    start = dt.date(season_start, 7, 1).isoformat()
    end = min(dt.date.today(), dt.date(season_start + 1, 7, 1)).isoformat()
    if any(r["date"] < start or r["date"] > end for r in incoming):
        raise ValueError("Result outside current season")
    # Reject implausible date collapse rather than corrupt opposition form.
    if len(incoming) > 10 and (len({r["date"] for r in incoming}) < 3 or any(sum(1 for r in incoming if r["date"] == day) > len(expected)//2 for day in {r["date"] for r in incoming})):
        raise ValueError("Suspicious result dates: too few distinct matchdays")
    # Never silently replace a previously verified score.
    for pair, old in old_results.items():
        if (fresh[pair]["homeScore"], fresh[pair]["awayScore"]) != (old["homeScore"], old["awayScore"]):
            raise ValueError("NonLeagueMatters score differs from verified result: " + str(pair))
    # The club tracker is authoritative for verified Canford fixture dates.
    # External feeds sometimes assign their refresh date to historical results.
    verified_dates = previous.get("clubVerifiedDates", {})
    incoming = preserve_club_dates(incoming, verified_dates)
    standings = {name: dict(name=name, played=0, won=0, drawn=0, lost=0,
                            gf=0, ga=0, gd=0, points=0) for name in expected}
    for r in incoming:
        home, away = standings[r["home"]], standings[r["away"]]
        hs, ass = r["homeScore"], r["awayScore"]
        home["played"] += 1
        away["played"] += 1
        home["gf"] += hs
        home["ga"] += ass
        away["gf"] += ass
        away["ga"] += hs
        if hs > ass:
            home["won"] += 1
            away["lost"] += 1
            home["points"] += 3
        elif hs < ass:
            away["won"] += 1
            home["lost"] += 1
            away["points"] += 3
        else:
            home["drawn"] += 1
            away["drawn"] += 1
            home["points"] += 1
            away["points"] += 1
    # Known FA disciplinary deduction for Poole Borough.
    standings["Poole Borough"]["points"] -= 1
    for row in standings.values():
        row["gd"] = row["gf"] - row["ga"]
        if row["played"] > previous["totalMatchesPerTeam"]:
            raise ValueError("More games than season maximum: " + row["name"])
    next_data["results"] = incoming
    next_data["standings"] = sorted(standings.values(),
                                   key=lambda r: (-r["points"], -r["gd"], r["name"]))
    finished = set(fresh)
    next_data["scheduledFixtures"] = [
        f for f in previous["scheduledFixtures"]
        if (f["home"], f["away"]) not in finished
    ]
    latest = max(r["date"] for r in incoming)
    next_data["dataAsOf"] = latest
    # Record every successful check, even if scores have not changed.
    now=dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z')
    ignored=('lastSuccessfulSync','sourceNote','lastCheckedAt','lastCheckStatus','lastCheckIssue')
    old_data={k:v for k,v in previous.items() if k not in ignored}
    new_data={k:v for k,v in next_data.items() if k not in ignored}
    changed=(old_data!=new_data)
    next_data['lastCheckedAt']=now
    next_data['lastCheckStatus']='ok'
    next_data.pop('lastCheckIssue',None)
    if changed:
        next_data['lastSuccessfulSync']=now
        next_data['sourceNote']='League results refreshed from NonLeagueMatters (nonleaguematters.co.uk/divisions/117/); Poole Borough one-point deduction retained.'
    tmp=DATA_PATH.with_suffix('.tmp')
    tmp.write_text(json.dumps(next_data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    tmp.replace(DATA_PATH)
    print(('Updated league data through ' if changed else 'Verified unchanged league data through ')+latest)

if __name__=='__main__':
    try:
        sync()
    except (HTTPError,URLError,TimeoutError,subprocess.TimeoutExpired,ValueError,KeyError,TypeError,OSError,json.JSONDecodeError) as exc:
        print('Data refresh skipped; keeping last verified snapshot: '+str(exc),file=sys.stderr)
        # Keep old verified football data; update only the freshness indicator.
        # The workflow should still publish the static page rather than fail closed.
        try:
            previous=json.loads(DATA_PATH.read_text(encoding='utf-8'))
            previous['lastCheckedAt']=dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z')
            previous['lastCheckStatus']='failed'
            previous['lastCheckIssue']='The latest data could not be verified; results may be out of date.'
            tmp=DATA_PATH.with_suffix('.tmp')
            tmp.write_text(json.dumps(previous,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
            tmp.replace(DATA_PATH)
        except (OSError,ValueError,json.JSONDecodeError) as stamp_error:
            print('Could not record failure status: '+str(stamp_error),file=sys.stderr)
        print('::warning::NonLeagueMatters league data refresh failed; website is displaying last verified results.')
        if '--strict' in sys.argv:
            sys.exit(1)
    refresh_fixtures()
