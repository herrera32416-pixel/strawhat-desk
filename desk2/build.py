#!/usr/bin/env python3
"""Grand Line Picks desk2 builder. Look is SportsLine-inspired; pick logic unchanged."""
import json, sys as _rcsys
_rcsys.path.insert(0, '/workspace/betsim')
import record_config as _RC,os,re,html,math,datetime as dt
from zoneinfo import ZoneInfo
H=os.path.dirname(os.path.abspath(__file__))
REAL="/workspace/betsim/desk2/data/games.json"; MOCK=os.path.join(H,"data/mock_games.json")
LOGO_PATH=os.path.join(H,"data/espn_logos.json")
CT=ZoneInfo("America/Chicago"); E=html.escape
def num(v):
    if isinstance(v,bool) or v is None: return None
    try: v=float(v)
    except (TypeError,ValueError): return None
    return None if math.isnan(v) else v
def pct(v):
    v=num(v); return None if v is None else (v*100 if abs(v)<=1 else v)
def be(o): return 100*(-o/(-o+100) if o<0 else 100/(o+100))
def am(o):
    o=num(o); return "—" if o is None else (f"+{o:g}" if o>0 else f"{o:g}")
def norm(r):
    if "away" not in r and " @ " in (r.get("game") or ""): r["away"],r["home"]=r["game"].split(" @ ",1)
    r.setdefault("away","?"); r.setdefault("home","?")
    if not isinstance(r.get("prices"),dict):
        bk=str(r.get("book") or "").lower(); k="bovada" if "bovada" in bk else "dk" if "draft" in bk else "betr" if "betr" in bk else None
        r["prices"]={k:r.get("best_price")} if k else {}
    r["prices"]={k:num(v) for k,v in r["prices"].items()}
    for k in ("pinnacle_novig_pct","betsim_pct","betsim_model_pct","board_pct","v3_pct","v5_pct","glp_pct"): r[k]=pct(r.get(k))
    for k in ("strawhat_pct","strawhat_src","blend_pct","agree"): r.pop(k,None)   # Strawhat model dropped Oct 17
    if not r.get("game_id"): r["game_id"]=f'{r["away"]}@{r["home"]}|{r.get("kickoff_ct")}'
    return r
def pick(r):
    s=str(r.get("side") or "").strip(); m=r["market"]; ln=num(r.get("line"))
    if s.lower() in ("home","away"): s=r[s.lower()]
    elif s.lower() in ("over","under"): s=s.title()
    if s.lower()=="nan": s=""
    has=bool(re.search(r"[+-]?\d+(\.\d+)?\s*$",s))   # side already carries its line -> don't repeat
    if m!="ml" and ln is not None and not has: s+=f" {ln:+g}" if m=="spread" else f" {ln:g}"
    if m=="ml": s=re.sub(r"\s*\bml\b\s*","",s,flags=re.I).strip()
    return s or "—"
def edge(r):
    b=r["prices"].get("bovada"); f=r["pinnacle_novig_pct"]
    return None if b is None or f is None else f-be(b)
def stars(e,r=None):
    if r is not None and r.get("playable") is False: return ""
    if r is not None and r.get("market") == "ml":  # 2026-10-21 D (Luis OK): never star ML at -200 or shorter
        _p = r["prices"].get("bovada")
        if _p is not None and _p <= -200: return ""
    if r is not None and r.get("prop_market") in ("points", "rebounds"): return ""  # 2026-10-21 D   # 2026-10-19 rec #3: CFB spread/total skip days
    return _stars(e)
def _stars(e): return "★★" if e is not None and e>=3 else "★" if e is not None and e>=1 else ""
def kick(r):
    try: return dt.datetime.fromisoformat(r["kickoff_ct"]).astimezone(CT)
    except Exception: return None

def nick(name):
    """Short team label for proj line (Flyers, Flames, Leafs, …)."""
    n=(name or "").strip()
    if not n: return "?"
    # multi-word nicknames that shouldn't be truncated to the last token alone
    specials=(
        ("Maple Leafs","Leafs"),("Blue Jackets","Jackets"),("Golden Knights","Knights"),
        ("Red Wings","Wings"),("Blue Jays","Jays"),("White Sox","Sox"),
        ("Trail Blazers","Blazers"),("Timberwolves","Wolves"),("SuperSonics","Sonics"),
        ("76ers","76ers"),("Football Team","WFT"),
    )
    nu=n
    for full,short in specials:
        if nu.endswith(full): return short
    # city + nick: take last word (Bears, Flyers, Celtics, …)
    parts=nu.split()
    return parts[-1] if parts else n

def _namekey(s):
    s=(s or "").lower()
    s=s.replace("’","'").replace("‘","'").replace("é","e").replace("í","i").replace("ó","o").replace("á","a").replace("ú","u").replace("ñ","n")
    s=re.sub(r"[^a-z0-9]+"," ",s)
    return re.sub(r"\s+"," ",s).strip()

_LOGO_IDX=None
_SPORT_LOGO={"NFL":"nfl","NBA":"nba","NHL":"nhl","CFB":"cfb","CBB":"cbb","NCAAF":"cfb","NCAAB":"cbb"}
def _logos():
    """Load ESPN CDN logo index (build-time cache). Fail soft."""
    global _LOGO_IDX
    if _LOGO_IDX is not None: return _LOGO_IDX
    idx={}
    try:
        data=json.load(open(LOGO_PATH))
        for sp, teams in (data.get("by_sport") or {}).items():
            lu={}; recs=[]
            for t in teams:
                recs.append(t)
                for k in t.get("keys") or []:
                    lu.setdefault(k,t)
            idx[sp]={"lu":lu,"recs":recs}
    except Exception:
        pass
    _LOGO_IDX=idx
    return _LOGO_IDX

def logo_info(sport, name):
    """Return (logo_url, abbr) for a team name, or ('', fallback abbr)."""
    sp=_SPORT_LOGO.get(str(sport or "").upper())
    fb=(nick(name) or "?")[:4].upper()
    if not sp: return "", fb
    pack=_logos().get(sp) or {}
    lu=pack.get("lu") or {}; recs=pack.get("recs") or []
    n=_namekey(name)
    if not n: return "", fb
    hit=lu.get(n)
    if not hit:
        parts=n.split()
        for i in range(0,len(parts)):
            cand=" ".join(parts[i:])
            if cand in lu and (len(cand.split())>=2 or sp in ("nfl","nba","nhl")):
                hit=lu[cand]; break
        if not hit and parts:
            last=parts[-1]
            if last in lu:
                t=lu[last]
                if sp in ("nfl","nba","nhl") or (_namekey(t.get("loc")) and _namekey(t.get("loc")) in n):
                    hit=t
        if not hit:
            for t in recs:
                loc=_namekey(t.get("loc")); full=_namekey(t.get("name"))
                if loc and parts and (n.startswith(loc) or loc.startswith(parts[0])):
                    if full in n or n in full or _namekey(t.get("nick")) in n:
                        hit=t; break
    if not hit: return "", fb
    abbr=(hit.get("abbr") or fb).upper()
    return hit.get("logo") or "", abbr

def logo_html(sport, name):
    url,abbr=logo_info(sport,name)
    fb=E(abbr or nick(name)[:3] or "?")
    if url:
        return (f'<span class="lgwrap"><img class="lg" src="{E(url)}" alt="" width="36" height="36" loading="lazy" '
                f"onerror=\"this.classList.add('off');this.nextElementSibling.classList.add('on')\">"
                f'<span class="lgfb">{fb}</span></span>')
    return f'<span class="lgwrap"><span class="lgfb on">{fb}</span></span>'

def proj_bits(rs):
    """Projected scores for the card: (away_score, home_score, summary_html). Always a proj slot."""
    r0=rs[0] if rs else {}
    ph=pa=None
    for r in rs:
        ph=num(r.get("proj_home_score")); pa=num(r.get("proj_away_score"))
        if ph is not None and pa is not None: break
    def s(x):
        return "—" if x is None else f"{x:.1f}"
    if ph is None or pa is None:
        return "—","—",'<div class="proj">Proj n/a</div>'
    ha,aa=r0.get("home") or "?", r0.get("away") or "?"
    hn,an=nick(ha),nick(aa)
    tot=ph+pa; marg=ph-pa
    if marg>0.05:
        by=f"{hn} by {s(marg)}"
    elif marg<-0.05:
        by=f"{an} by {s(-marg)}"
    else:
        by="pick'em"
    line=(f'<div class="proj">Sim: {E(an)} {s(pa)} – {E(hn)} {s(ph)}'
          f' · total {s(tot)} · {E(by)}</div>')
    return s(pa),s(ph),line


def proj_line(rs):
    """One Sim Bot projected-score line from feed proj_* fields. Omit if missing."""
    r0=rs[0] if rs else {}
    # prefer any row that actually carries projections
    ph=pa=None
    for r in rs:
        ph=num(r.get("proj_home_score")); pa=num(r.get("proj_away_score"))
        if ph is not None and pa is not None: break
    if ph is None or pa is None: return ""
    ha,aa=r0.get("home") or "?", r0.get("away") or "?"
    hn,an=nick(ha),nick(aa)
    tot=ph+pa; marg=ph-pa  # home minus away
    # one decimal for hockey-ish totals (<20), one for others too (matches board)
    def s(x):
        return f"{x:.1f}"
    if marg>0.05:
        by=f"{hn} by {s(marg)}"
    elif marg<-0.05:
        by=f"{an} by {s(-marg)}"
    else:
        by="pick'em"
    return (f'<div class="proj">Sim: {E(an)} {s(pa)} – {E(hn)} {s(ph)}'
            f' · total {s(tot)} · {E(by)}</div>')

def col(r):
    m=r["market"]; e=edge(r); s=stars(e,r); pr=r["prices"]
    # fair / no-vig % is used only for the Bovada-vs-fair star; it is never shown (model % only)
    _sr=str(r.get("skip_reason") or "")
    if "NBA totals" in _sr: _sr="SKIP: paper"
    elif "NHL totals" in _sr: _sr="SKIP: paper"
    elif len(_sr)>28: _sr=_sr[:26]+"…"
    star=f'<span class="star" title="{e:+.1f}pp vs Bovada">{s}</span>' if s else ""
    tag=f'<div class="tag s">{s} <small>{e:+.1f}pp</small></div>' if s else (f'<div class="tag pass">{E(_sr)}</div>' if r.get("skip_reason") else "")
    res=f' <span class="r{r["result"]}">{r["result"]}</span>' if r.get("result") in ("W","L","P") else ""
    def p(k): v=r.get(k); return "—" if v is None else f"{v:.0f}%"
    mk={"ml":"MONEYLINE","spread":"SPREAD","total":"TOTAL"}[m]
    if r.get("board_pct") is not None:
        shown=p("board_pct")
    elif r.get("pct_label"):
        shown=p("betsim_model_pct")
    else:
        shown=p("betsim_pct")
    label=r.get("board_label") or "v3"
    a3='<div class="agree3" title="all three models agree — paper">agree3 · paper</div>' if r.get("agree3") else ""
    paper=""
    pres=str(r.get("board_presentation") or "")
    if str(r.get("sport") or "").upper()=="CBB" or pres=="paper":
        paper='<div class="paper-slot">PAPER · not a bet</div>'
    elif pres=="off_live":
        paper='<div class="paper-slot">off live card · paper</div>'
    elif r.get("board_proven"):
        paper='<div class="proven-slot" title="100+ graded games, best $ at $20 flat">PROVEN slot</div>'
    return (
        f'<div class="col{" star" if s else ""}{" agree3col" if r.get("agree3") else ""}"><div class="mk">{mk}{res}{star}</div>'
        f'<div class="pk">{E(pick(r))}</div>'
        f'<div class="px">Bovada <b>{am(pr.get("bovada"))}</b></div><div class="ref">ref DK {am(pr.get("dk"))} · Betr {am(pr.get("betr"))}</div>'
        f'<div class="mo"><div class="mg"><div><b>{shown}</b><span>{E(label)}</span></div></div>{tag}{a3}{paper}</div></div>'
    )
def tier_pill(tag, reason="", under_pct=False):
    """Always render a tag slot under model % (Luis Nov 8 10:55 PM CT). Empty -> muted PASS."""
    t = (str(tag).upper() if tag else "PASS")
    tip = E(reason) if reason else t
    extra = ""
    if t == "FADE":
        extra = '<div class="paper">paper</div>'
    elif t == "LEAN":
        extra = '<div class="paper">unproven</div>'
    elif t == "PASS":
        tip = tip if reason else "no tag"
    cls = "tier-under" if under_pct else "tag"
    return f'<div class="{cls}"><span class="pill {t.lower()}" title="{tip}">{t}</span>{extra}</div>'


def lookup_tier(P, away, home, market):
    by=(P.get("tiers") or {}).get("by_game") or {}
    if not by: return "", ""
    mk=str(market or "").upper()
    NFL={"Cardinals":"ARI","Falcons":"ATL","Ravens":"BAL","Bills":"BUF","Panthers":"CAR","Bears":"CHI","Bengals":"CIN","Browns":"CLE","Cowboys":"DAL","Broncos":"DEN","Lions":"DET","Packers":"GB","Texans":"HOU","Colts":"IND","Jaguars":"JAX","Chiefs":"KC","Raiders":"LV","Chargers":"LAC","Rams":"LAR","Dolphins":"MIA","Vikings":"MIN","Patriots":"NE","Saints":"NO","Giants":"NYG","Jets":"NYJ","Eagles":"PHI","Steelers":"PIT","49ers":"SF","Seahawks":"SEA","Buccaneers":"TB","Titans":"TEN","Commanders":"WSH"}
    NBA={"Hawks":"ATL","Celtics":"BOS","Nets":"BKN","Hornets":"CHA","Bulls":"CHI","Cavaliers":"CLE","Mavericks":"DAL","Nuggets":"DEN","Pistons":"DET","Warriors":"GSW","Rockets":"HOU","Pacers":"IND","Clippers":"LAC","Lakers":"LAL","Grizzlies":"MEM","Heat":"MIA","Bucks":"MIL","Timberwolves":"MIN","Pelicans":"NOP","Knicks":"NYK","Thunder":"OKC","Magic":"ORL","76ers":"PHI","Suns":"PHX","Blazers":"POR","Kings":"SAC","Spurs":"SAS","Raptors":"TOR","Jazz":"UTA","Wizards":"WSH"}
    NHL={"Ducks":"ANA","Bruins":"BOS","Sabres":"BUF","Flames":"CGY","Hurricanes":"CAR","Blackhawks":"CHI","Avalanche":"COL","Stars":"DAL","Wings":"DET","Oilers":"EDM","Panthers":"FLA","Kings":"LA","Wild":"MIN","Canadiens":"MTL","Predators":"NSH","Devils":"NJ","Islanders":"NYI","Rangers":"NYR","Senators":"OTT","Flyers":"PHI","Penguins":"PIT","Kraken":"SEA","Blues":"STL","Lightning":"TB","Leafs":"TOR","Canucks":"VAN","Knights":"VGK","Capitals":"WSH","Jets":"WPG","Sharks":"SJ"}
    def ab(n):
        n=(n or "").strip()
        if not n: return ""
        if " " not in n and len(n)<=4: return n.upper()
        nu=n.upper()
        for M in (NFL,NBA,NHL):
            for nick,a in sorted(M.items(), key=lambda kv:-len(kv[0])):
                if nu.endswith(nick.upper()): return a
        return n.split()[-1].upper()[:4]
    cands=[
        f"{ab(away)}@{ab(home)}|{mk}",
        f"{(away or '').replace(' ','').upper()}@{(home or '').replace(' ','').upper()}|{mk}",
        f"{(away or '').split()[-1].upper() if away else ''}@{(home or '').split()[-1].upper() if home else ''}|{mk}",
    ]
    for c in cands:
        if c in by:
            return by[c].get("tag") or "", by[c].get("reason") or ""
    au,hu=(away or "").upper(),(home or "").upper()
    for k,v in by.items():
        if not k.endswith("|"+mk) or "@" not in k: continue
        g=k.split("|",1)[0]; a,h=g.split("@",1)
        if (a in au.replace(" ","") or au.endswith(a)) and (h in hu.replace(" ","") or hu.endswith(h)):
            return v.get("tag") or "", v.get("reason") or ""
    return "", ""

def load_picks_panel():
    """Picks Desk panels for LIVE CARD / RECORD tabs. Empty live is fine before ~11 AM CT."""
    for path in (os.path.join(os.path.dirname(REAL),"picks_panel.json"),
                 "/workspace/betsim/desk2/data/picks_panel.json"):
        try:
            return json.load(open(path))
        except Exception:
            continue
    return {}
def _tbl(cols, rows):
    # Standing rule: leave expert consensus out of the desk/report display (data stays in the feed).
    rows=[r for r in (rows or []) if not any("expert consensus" in str(x).lower() for x in (r or ()))]
    if not rows: return '<p class="pass" style="padding:4px 0">None yet.</p>'
    h=''.join(f'<th>{E(c)}</th>' for c in cols)
    body=[]
    for r in rows:
        cells=''.join(f'<td>{E(str(x if x is not None else ""))}</td>' for x in r)
        body.append(f'<tr>{cells}</tr>')
    return f'<table><thead><tr>{h}</tr></thead><tbody>{"".join(body)}</tbody></table>'
COMBOS="/workspace/shared-desk/model/combos_latest.json"
def combos_panels():
    """Teasers & Parlays (Luis Nov 24 2026): PAPER, weekends only (Sat CFB, Sun NFL) unless forced. Model % only."""
    try:
        D=json.load(open(COMBOS))
    except Exception:
        return []
    out=[]
    for day,b in sorted((D.get("display") or {}).items()):
        rows=[]
        for c in (b.get("parlays") or [])+(b.get("teasers") or []):
            kind="Parlay" if c.get("type")=="parlay" else "6-pt teaser"
            legs="<br>".join(E(f'{x.get("side")} {("ML" if x.get("market")=="ml" else (x.get("teaser_line") if c.get("type")!="parlay" else x.get("line")))} ({x.get("price")}) · {x.get("p",0)*100:.1f}%') for x in c.get("legs") or [])
            am=c.get("american"); am=f"+{am}" if isinstance(am,(int,float)) and am>0 else str(am)
            rows.append(f'<tr><td>{E(kind)} · {c.get("n")}</td><td>{legs}</td><td>{c.get("p",0)*100:.1f}%</td><td>{E(am)}</td><td>{c.get("ev",0)*100:+.1f}%</td></tr>')
        body=("<table><thead><tr><th>Type</th><th>Legs (model %)</th><th>Combined %</th><th>Bovada pays</th><th>EV</th></tr></thead><tbody>"+"".join(rows)+"</tbody></table>") if rows else '<p class="pass" style="padding:6px 0">No +EV combos from strong legs for this day.</p>'
        out.append(f'<div class="c panel" data-sp="TEASERS PARLAYS" data-date="{E(day)}"><div class="h">TEASERS &amp; PARLAYS · {E(b.get("label") or "")} · {E(day)} · PAPER (graded, not counted as bets until it has a track record)</div>'
                   '<div class="m">Legs: strong picks (60%+, fair Bovada price, different games). Paper-only markets and CBB are never legs. Teaser payouts are an assumed standard table; check Bovada.</div>'
                   +body+'</div>')
    return out

def picks_panels(P):
    """HTML cards for LIVE CARD + RECORD tabs (desk2 style). data-sp must match tab labels."""
    if not P: return []
    out=[]
    live=P.get('live') or {}
    rows=live.get('rows') or []
    frec=live.get('filtered_rec') or ['','']
    a3=live.get('agree3_rec') or ['','']
    note=E(live.get('note') or '')
    upd=E(P.get('upd') or '')
    head=f'<div class="c panel" data-sp="LIVE CARD"><div class="h">LIVE CARD · Filtered + agree3 · updated {upd}</div>'
    head+=f'<div class="m">Filtered {E(" ".join(frec))} · Agree3 {E(" ".join(a3))}</div>'
    _T=P.get('tiers') or {}; _br=( _T.get('records') or {}).get('BET') or {}
    if _br:
        head+=f'<div class="recstrip"><span class="pill bet">BET</span> {E(str(_br.get("rec") or ""))} {E(str(_br.get("usd") or ""))} · $20 flat</div>'
    head+=f'<div class="warn">{note}</div>'
    if rows:
        head+=_tbl(live.get('cols') or [], rows)
    else:
        head+='<p class="pass" style="padding:6px 0">No live bets today. Empty until the ~11 AM CT Filtered run fills the card.</p>'
    head+='</div>'
    out.append(head)
    # RECORD / PAPER
    sc=P.get('score') or []
    sc_rows=[[s.get('label',''), s.get('rec',''), s.get('usd','')] for s in sc]
    out.append('<div class="c panel" data-sp="RECORD"><div class="h">SCOREBOARD · ' + _RC.record_label() + ' · $20 flat</div>'
               +_tbl(['Column','W-L-P','$'], sc_rows)+'</div>')
    desk=P.get('desk') or {}
    out.append('<div class="c panel" data-sp="RECORD"><div class="h">DESK CARD · lean / fade</div>'
               f'<div class="warn">{E(desk.get("note") or "")}</div>'
               +_tbl(desk.get('cols') or [], desk.get('rows') or [])+'</div>')
    watch=P.get('watch') or {}
    out.append('<div class="c panel" data-sp="RECORD"><div class="h">WATCHLIST · n≥50</div>'
               +_tbl(watch.get('cols') or [], watch.get('rows') or [])
               +f'<div class="n">pick_log {E(str(P.get("nlog") or 0))} lines · desk {E(P.get("desk_upd") or "")}</div></div>')
    rt=P.get('research') or {}
    out.append('<div class="c panel" data-sp="RECORD"><div class="h">RESEARCH / FIX-IT TRACK · not bets</div>'
               f'<div class="warn">Promotion needs 50+ unseen graded games with positive $ at $20. See FIXIT_TRACK.md.</div>'
               +_tbl(rt.get('cols') or [], rt.get('rows') or [])+'</div>')
    fx=P.get('fixit') or []
    fx_rows=[[f.get('segment',''), f.get('baseline',''), f.get('status','')] for f in fx]
    out.append('<div class="c panel" data-sp="RECORD" id="fixit"><div class="h">FIX-IT STATUSES</div>'
               +_tbl(['Segment','Baseline','Status'], fx_rows)+'</div>')
    sh=P.get('shared') or {}
    sh_rows=[[s.get('label',''), s.get('rec',''), s.get('usd','')] for s in (sh.get('rows') or [])]
    out.append('<div class="c panel" data-sp="RECORD"><div class="h">THREE-WAY · shared picks only</div>'
               +_tbl(['Column','W-L-P','$'], sh_rows)
               +f'<div class="n">Only the {E(str(sh.get("n") or ""))} graded picks all three made.</div></div>')
    # BOARD AGREE panel removed from the desk (Luis Nov 9 2026). Data still lives in picks_panel.json.

    # BET / LEAN / FADE (Luis Nov 8 2026)
    T=P.get('tiers') or {}
    defs=T.get('defs') or {}
    recs=T.get('records') or {}
    counts=T.get('today_counts') or {}
    since=T.get('since') or {}
    bf=E(str(T.get('backfill_start') or '2026-11-01'))
    def _tier_rec(tag):
        r=recs.get(tag) or {}
        return f'{E(tag)} {E(str(r.get("rec") or "—"))} {E(str(r.get("usd") or ""))}'
    strip=' · '.join(_tier_rec(t) for t in ('BET','LEAN','FADE'))
    today_c=' · '.join(f'{E(k)} {v}' for k,v in counts.items()) if counts else 'none yet'
    def_lines=''.join(
        f'<div class="n"><span class="pill {E(k.lower())}">{E(k)}</span> {E(v)}</div>'
        for k,v in defs.items()
    )
    tcols=T.get('cols') or []
    trows=[]
    for row in (T.get('rows') or []):
        row=list(row)
        if row:
            tag=str(row[0]).upper()
            row[0]=f'<span class="pill {tag.lower()}">{E(tag)}</span>'
        trows.append(row)
    if trows:
        h=''.join(f'<th>{E(c)}</th>' for c in tcols)
        body=[]
        for r in trows:
            cells=[]
            for i,x in enumerate(r):
                if i==0: cells.append(f'<td>{x}</td>')
                else: cells.append(f'<td>{E(str(x if x is not None else ""))}</td>')
            body.append(f'<tr>{"".join(cells)}</tr>')
        ttbl=f'<table><thead><tr>{h}</tr></thead><tbody>{"".join(body)}</tbody></table>'
    else:
        ttbl='<p class="pass" style="padding:4px 0">No tagged markets today.</p>'
    out.append(
        f'<div class="c panel" data-sp="BET LEAN FADE"><div class="h">BET · LEAN · FADE · updated {E(T.get("upd") or "")}</div>'
        f'<div class="m">Today: {today_c}</div>'
        f'<div class="recstrip">{strip}</div>'
        f'<div class="n">Records at $20 flat · backfill from {bf}'
        f' · BET since {E(str(since.get("BET") or bf))} · LEAN since {E(str(since.get("LEAN") or bf))} · FADE since {E(str(since.get("FADE") or bf))}</div>'
        + def_lines
        + f'<div class="warn">{E(T.get("note") or "")}</div>'
        + ttbl
        + '</div>'
    )

    return out

CSS=r''':root{--bg:#07101c;--navy:#0a1628;--navy2:#10203a;--card:#152238;--box:#1b2b45;--gold:#f0c14b;--line:#243552;--text:#eef2f8;--muted:#8b97ad;--model:#7ec2ff;--pos:#3ddc97;--neg:#ff6b6b}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--text);font-family:"Segoe UI",system-ui,-apple-system,sans-serif}
body{min-height:100%}
.top{background:var(--navy);border-bottom:1px solid var(--line)}
.top-inner,.nav-inner,.board{max-width:1100px;margin:0 auto;padding:0 14px}
.top-inner{padding:12px 14px 10px}
.brandrow{display:flex;align-items:center;justify-content:space-between;gap:12px}
.brand{display:flex;align-items:center;gap:10px;min-width:0}
.brand img{width:48px;height:48px;border-radius:10px;object-fit:cover;background:#081018;border:1px solid var(--line);flex-shrink:0}
.brand .t{font-size:22px;font-weight:800;line-height:1.1;letter-spacing:.01em}
.brand .sub{font-size:12px;color:var(--muted);font-weight:600;margin-top:2px}
.recstrip-top{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 6px}
.betsbox{background:var(--card);border:1px solid var(--gold);border-radius:12px;padding:10px 12px;margin:6px 0 8px}
.betsbox .bh{font-weight:800;color:var(--gold);font-size:14px;margin-bottom:4px}
.betsbox .bn{color:var(--muted);font-size:13px}
.betsbox .bi{font-size:14px;padding:4px 0;border-top:1px solid var(--line)}
.betsbox .bi:first-of-type{border-top:0}
.betsbox .bm{display:block;color:var(--muted);font-size:12px}
.rec-item{background:var(--navy2);border:1px solid var(--line);border-radius:10px;padding:7px 10px;font-size:14px;font-weight:800;display:flex;align-items:center;gap:6px;line-height:1.2}
.rec-item .rlab{font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:700}
.rec-item .usd.pos{color:var(--pos)}
.rec-item .usd.neg{color:var(--neg)}
.rec-item.live{border-color:#1e6b4a}
.cbbbox{background:var(--card);border:1px dashed var(--line);border-radius:12px;padding:8px 12px;margin:0 0 8px;font-size:13px}
.cbbbox summary{cursor:pointer}
.cbbbox .pp{font-size:11px;border:1px solid var(--muted);color:var(--muted);border-radius:6px;padding:0 5px}
.cbbbox .sh{font-weight:700;margin:6px 0 2px;color:var(--muted)}
.cbbbox .ci{padding:3px 0;border-top:1px solid var(--line)}
.cbbbox .bm{display:block;color:var(--muted);font-size:12px}
.cbbbox .bn{color:var(--muted)}
.cbbbox .cr.W{color:#3fb950}.cbbbox .cr.L{color:#f85149}
.rec-note{font-size:11px;color:var(--muted);margin:2px 0 8px;line-height:1.4}
.fixit-strip{display:flex;gap:6px;overflow-x:auto;-webkit-overflow-scrolling:touch;padding:0 0 8px;scrollbar-width:thin}
.fixit-strip a{text-decoration:none;color:inherit}
.fx-lab{flex-shrink:0;font-size:10px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--gold);padding:6px 0;position:sticky;left:0;background:var(--navy)}
.fx-chip{flex-shrink:0;font-size:10px;font-weight:700;background:var(--navy2);border:1px solid var(--line);border-radius:999px;padding:5px 8px;color:var(--muted);white-space:nowrap}
.fx-chip.paper{color:#d8c48a}
.navstick{position:sticky;top:0;z-index:5;background:var(--navy);border-bottom:1px solid var(--line)}
.nav-inner{padding:8px 14px 10px}
.dates{display:flex;gap:6px;overflow-x:auto;-webkit-overflow-scrolling:touch;margin:0 0 8px;scrollbar-width:thin}
.dates button,.tabs button{appearance:none;border:0;cursor:pointer;white-space:nowrap;font-weight:700}
.dates button{background:var(--navy2);color:var(--text);border:1px solid var(--line);border-radius:10px;padding:7px 12px;font-size:13px}
.dates button.on{background:var(--gold);color:#111;border-color:var(--gold)}
.tabs{display:flex;gap:6px;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:thin}
.tabs button{background:var(--navy2);color:#d5deea;border-radius:999px;padding:8px 14px;font-size:14px;font-weight:700}
.tabs button.on{background:var(--gold);color:#111}
.mock{background:#b00;color:#fff;padding:8px;text-align:center;font-weight:700}
.board{padding:12px 10px 40px}
.c{margin:0 0 10px;padding:12px;border-radius:12px;background:var(--card);border:1px solid var(--line);border-left:4px solid #3a4a63}
.c.hot{border-left-color:var(--gold)}
.ghead{display:flex;align-items:stretch;justify-content:space-between;gap:10px;margin-bottom:6px}
.teams{flex:1;min-width:0}
.tm{display:grid;grid-template-columns:36px minmax(0,1fr) auto;align-items:center;gap:8px;min-height:36px}
.tm + .tm{margin-top:4px}
.lgwrap{width:36px;height:36px;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;background:#f4f7fb;border-radius:50%;overflow:hidden}
.lg{width:30px;height:30px;object-fit:contain;display:block}
.lg.off{display:none}
.lgfb{display:none;width:36px;height:36px;border-radius:50%;background:#0d1a2e;border:0;align-items:center;justify-content:center;font-size:10px;font-weight:800;color:var(--gold)}
.lgfb.on{display:flex}
.tn{font-weight:800;font-size:15px;line-height:1.2;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tn .at{color:var(--muted);font-weight:600;font-size:12px;margin-right:2px}
.ps{font-weight:800;font-size:18px;color:#fff;font-variant-numeric:tabular-nums;min-width:3.2em;text-align:right}
.meta{display:flex;flex-direction:column;align-items:flex-end;justify-content:center;flex-shrink:0;text-align:right}
.when{font-size:12px;font-weight:700;color:var(--text)}
.meta .sp{font-size:11px;font-weight:800;letter-spacing:.06em;color:var(--gold);margin-top:2px}
.proj{font-size:12px;color:#9ec1e6;margin:0 0 8px;font-weight:600;letter-spacing:.01em;line-height:1.35}
.h{font-size:11px;color:var(--muted);font-weight:700}
.m{font-weight:700;font-size:15px;margin:3px 0 8px}
.m span{color:var(--muted);font-weight:400}
.cols{display:grid!important;grid-template-columns:1fr 1fr 1fr!important;grid-template-rows:auto;gap:6px;align-items:stretch;width:100%;box-sizing:border-box}
.cols>.col{min-width:0!important;width:auto;max-width:100%;overflow:hidden}
.col{background:var(--box);border-radius:10px;padding:7px 6px 6px;min-width:0;overflow:hidden;display:flex;flex-direction:column;box-sizing:border-box;border:1px solid transparent}
.col.star{outline:none;border-color:var(--gold);box-shadow:inset 0 0 0 1px var(--gold)}
.col.empty{justify-content:flex-start;opacity:.85}
.mk{font-size:9px;letter-spacing:.08em;color:var(--muted);font-weight:800;display:flex;align-items:center;gap:4px}
.pk{font-size:12px;font-weight:700;margin:3px 0 2px;line-height:1.2;min-height:2.3em;max-height:2.4em;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;word-break:break-word;overflow-wrap:anywhere}
.f{font-size:22px;font-weight:800;line-height:1.1}.f.na{font-size:14px;color:var(--muted);padding:4px 0}.fs{font-size:9px;color:var(--muted)}
.tag{font-size:9px;margin:2px 0 0;font-weight:700;line-height:1.2;max-height:2.4em;overflow:hidden}
.s{color:var(--gold)}.s small{font-size:9px;font-weight:400}
.pass{color:#8893a6;font-weight:400;font-size:9px}
.star{color:var(--gold);font-size:11px;line-height:1;margin-left:auto}
.px{font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#c9d3e0}
.ref{font-size:9px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mo{font-size:8px;color:var(--muted);margin-top:auto;padding-top:4px;line-height:1.2}
.mg{display:flex;gap:3px;margin:1px 0 2px}
.mg div{flex:1;background:#121c2e;border-radius:6px;padding:4px 0 3px;text-align:center;min-width:0}
.mg b{display:block;font-size:20px;color:var(--model);font-weight:800;letter-spacing:-.02em;line-height:1.05}
.mg span{font-size:8px;color:var(--muted);letter-spacing:.02em}
.agree3{display:inline-block;margin:3px 0 0;padding:1px 7px;border-radius:999px;background:#3a2e10;color:var(--gold);font-size:9px;font-weight:800;letter-spacing:.03em;line-height:1.5}
.meta .agree3{margin-left:6px;margin-top:2px}
.paper-slot{display:inline-block;margin:3px 0 0;padding:1px 7px;border-radius:999px;background:#1a2436;color:#c9d2e3;font-size:9px;font-weight:700;letter-spacing:.02em}
.meta .paper-slot{margin-left:6px}
.proven-slot{display:inline-block;margin:3px 0 0;padding:1px 7px;border-radius:999px;background:#0f3a22;color:#7ee2a8;font-size:9px;font-weight:800;letter-spacing:.03em}
.col.agree3col{box-shadow:inset 0 0 0 1px rgba(240,193,75,.35)}
.c.agree3play{box-shadow:0 0 0 1px rgba(240,193,75,.28)}
.n{font-size:11px;color:#aa9;margin-top:6px}
.rW{color:#3c3}.rL{color:#e44}.rP{color:#aaa}
.panel{overflow-x:auto}
.panel table{width:100%;border-collapse:collapse;font-size:12px;margin-top:6px}
.panel th,.panel td{text-align:left;padding:6px 7px;border-bottom:1px solid var(--line);vertical-align:top}
.panel th{color:var(--muted);font-size:10px;letter-spacing:.04em;text-transform:uppercase}
.warn{color:var(--gold);font-size:11px;margin:4px 0;line-height:1.35}
.pill{display:inline-block;font-size:10px;font-weight:800;letter-spacing:.04em;padding:2px 7px;border-radius:999px;margin:0 4px 0 0;vertical-align:middle;color:#111}
.pill.bet{background:#3ddc97;color:#062}
.pill.lean{background:var(--gold);color:#221}
.pill.fade{background:#ff6b6b;color:#400}
.pill.pass{background:#3a3f4a;color:#9aa}
.recstrip{font-size:13px;font-weight:700;margin:4px 0 6px;color:var(--text)}
.tier-under{margin-top:4px;text-align:center;line-height:1.15;flex-shrink:0}
.tier-under .pill{margin:0;font-size:10px;padding:3px 8px;max-width:100%;box-sizing:border-box}
.tier-under .paper{display:block;font-size:8px;color:var(--muted);font-weight:600;letter-spacing:.02em;margin-top:2px}
@media (max-width:640px){
  .brand img{width:40px;height:40px}
  .brand .t{font-size:18px}
  .recstrip-top{flex-wrap:nowrap;overflow-x:auto;-webkit-overflow-scrolling:touch;padding-bottom:4px;scrollbar-width:thin}
  .rec-item{flex-shrink:0}
  .tm{grid-template-columns:28px minmax(0,1fr) auto;gap:6px}
  .lgwrap,.lgfb{width:28px;height:28px}
  .lg{width:22px;height:22px}
  .tn{font-size:13px}
  .ps{font-size:16px;min-width:2.8em}
  .when{font-size:11px}
  .pk{font-size:11px}
  .mg b{font-size:17px}
  .cols{gap:4px}
  .col{padding:6px 4px 5px}
  .board{padding:8px 6px 32px}
  .c{padding:10px 8px;margin-bottom:8px;border-radius:10px}
  .rec-item{font-size:13px;padding:6px 8px}
  .top-inner,.nav-inner{padding-left:10px;padding-right:10px}
}
'''

JS=r'''(function(){
  var sport="ALL", date=(function(){
    var on=document.querySelector(".dates button.on");
    return (on && on.getAttribute("data-d")) || new Intl.DateTimeFormat("en-CA",{timeZone:"America/Chicago"}).format(new Date());
  })();
  function isPanel(c){return c.classList.contains("panel")||c.classList.contains("pc")}
  function apply(){
    document.querySelectorAll(".tabs button").forEach(function(x){x.classList.toggle("on", x.getAttribute("data-t")===sport)});
    document.querySelectorAll(".dates button").forEach(function(x){x.classList.toggle("on", x.getAttribute("data-d")===date)});
    document.querySelectorAll(".c").forEach(function(c){
      var sp=c.getAttribute("data-sp")||"", dd=c.getAttribute("data-date")||"";
      var show;
      if(sport==="ALL") show=!isPanel(c) && (!dd || dd===date);
      else if(sport==="LIVE CARD"||sport==="BET LEAN FADE"||sport==="RECORD") show=isPanel(c) && sp===sport;
      else if(sport==="TEASERS PARLAYS") show=isPanel(c) && sp===sport && (!dd || dd===date);
      else show=!isPanel(c) && sp===sport && (!dd || dd===date);
      c.style.display=show?"":"none";
    });
  }
  document.querySelectorAll(".tabs button").forEach(function(b){
    b.addEventListener("click", function(){ sport=b.getAttribute("data-t"); apply(); window.scrollTo(0,0); });
  });
  document.querySelectorAll(".dates button").forEach(function(b){
    b.addEventListener("click", function(){
      date=b.getAttribute("data-d");
      if(sport==="LIVE CARD"||sport==="BET LEAN FADE"||sport==="RECORD") sport="ALL";
      apply(); window.scrollTo(0,0);
    });
  });
  document.querySelectorAll("[data-open]").forEach(function(a){
    a.addEventListener("click", function(ev){
      ev.preventDefault();
      sport=a.getAttribute("data-open")||"RECORD";
      apply();
      var t=document.getElementById("fixit");
      if(t) t.scrollIntoView({behavior:"smooth",block:"start"});
      else window.scrollTo(0,0);
    });
  });
  document.querySelectorAll(".pc,.panel").forEach(function(c){c.style.display="none"});
  apply();
})();
'''

def _usd_class(s):
    t=str(s or "")
    return "neg" if t.startswith("-") or t.startswith("−") else ("pos" if t.strip().startswith("+") or (t and t[0].isdigit()) else "")

def _rec_item(label, rec, usd, cls=""):
    rec=rec or "—"; usd=usd or ""
    uc=_usd_class(usd)
    return (f'<div class="rec-item {E(cls)}"><span class="rlab">{E(label)}</span> '
            f'{E(str(rec))} <span class="usd {uc}">{E(str(usd))}</span></div>')

def cbb_paper_html(today):
    """Nov 25 2026 11:13 AM CT (Luis 'Yes'): compact PAPER-ONLY CBB section. No stake; never on the live card.
    Picks = shared-desk/ledger/cbb_paper_graded.csv (locked pre-game rows from model/cbb/paper/cbb_paper_<date>.csv);
    record = shared-desk/ledger/cbb_paper_summary.json (grader/grade_cbb_paper.py, $20 flat at Bovada price)."""
    import csv as _csv
    try:
        S=json.load(open("/workspace/shared-desk/ledger/cbb_paper_summary.json"))
        R=[r for r in _csv.DictReader(open("/workspace/shared-desk/ledger/cbb_paper_graded.csv")) if r.get("date")==str(today)]
    except Exception:
        return ""
    def rs(d):
        u=float(d.get("usd") or 0); sg="+" if u>0 else ("-" if u<0 else "")
        pu=f'-{d["p"]}' if d.get("p") else ""
        return f'{d.get("w",0)}-{d.get("l",0)}{pu} <span class="usd {"pos" if u>0 else ("neg" if u<0 else "")}">{sg}${abs(u):.2f}</span>'+(f' ({d["pending"]} pending)' if d.get("pending") else "")
    def px(v):
        try: v=int(float(v)); return f"+{v}" if v>0 else str(v)
        except Exception: return E(str(v))
    def ln(v):
        try: v=float(v); return (f"+{v:g}" if v>0 else f"{v:g}")
        except Exception: return ""
    def ct(u):
        try: return dt.datetime.strptime(u[:16],"%Y-%m-%dT%H:%M").replace(tzinfo=dt.timezone.utc).astimezone(CT).strftime("%-I:%M %p")
        except Exception: return ""
    def pick(r):
        if r["market"]=="TOTAL": t=f'{r["side"]} {float(r["line"]):g}'
        elif r["market"]=="SPREAD": t=f'{r["side"]} {ln(r["line"])}'
        else: t=f'{r["side"]} ML'
        res=f' <b class="cr {r["result"]}">{r["result"]}</b>' if r.get("result") else ""
        return f'{E(t)} ({px(r["price"])}) · model {float(r["model_pct"]):.0f}%{res}'
    val=[r for r in R if r.get("flag")=="PAPER_VALUE"]
    games={}
    for r in R: games.setdefault(r["espn_id"],{})[r["market"]]=r
    gl=sorted(games.values(),key=lambda g:next(iter(g.values())).get("start_utc",""))
    vl="".join(f'<div class="ci"><b>{pick(r)}</b><span class="bm">{E(r["away"])} @ {E(r["home"])} · {E(ct(r.get("start_utc","")))} CT · edge {float(r["edge_pts"]):.1f} pts</span></div>' for r in val) or '<div class="bn">No value picks today.</div>'
    al="".join(f'<div class="ci">{E(next(iter(g.values()))["away"])} @ {E(next(iter(g.values()))["home"])} <span class="bm">{E(ct(next(iter(g.values())).get("start_utc","")))} CT'
               +"".join(f' · {m.title()}: {pick(g[m])}' for m in ("SPREAD","TOTAL") if m in g)+'</span></div>' for g in gl)
    return ('<details class="cbbbox"><summary><b>College basketball · PAPER</b> <span class="pp">no stake</span> '
            f'· value picks {rs(S.get("value",{}))} · all picks {rs(S.get("all",{}))}</summary>'
            f'<div class="sh">Value picks today ({len(val)})</div>{vl}'
            f'<details><summary class="sh">Every game today ({len(gl)}) · spread + total pick</summary>{al}</details>'
            '<div class="bm">Paper only: tracked and graded at $20 flat at the Bovada price. Not bets.</div></details>')

def winners_tier_html(today):
    """Winners tier (Luis OK Dec 14 2026 5:24 PM CT): unanimous ML, model win % >= 70, official straights.
    Reads /workspace/betsim/desk2/data/winners_tier_ledger.csv (written by bet_only_card.py). Model win % only."""
    import csv as _csv
    try:
        rows=[r for r in _csv.DictReader(open("/workspace/betsim/desk2/data/winners_tier_ledger.csv"))
              if r.get("date")==str(today) and r.get("tier")=="WINNERS"]
    except Exception:
        return ''
    # Always render Official Winners Picks box (shows "No plays today." when rows is empty).
    try:
        _rcsys.path.insert(0, "/workspace/betsim/desk2")
        import winners_tier as _wt
        rec=_wt.record()
        recline=f"Record since Dec 14: {rec['rec']} · hit {rec['hit']} · {rec['pending']} pending"
    except Exception:
        recline="Record since Dec 14: 0-0"
    rows.sort(key=lambda r: -float(r.get("win_pct") or 0))
    def t12(x):
        try: return dt.datetime.strptime(x, "%H:%M").strftime("%-I:%M %p")
        except Exception: return x
    li=[]
    for r in rows:
        if r.get("status")!="official": continue
        res=r.get("result") or "pending"
        tail="" if res in ("pending","") else f" · {E(res)}"
        li.append(f'<div class="bi"><b>{E(r["pick"])}</b> ML · model {float(r["win_pct"]):.1f}%{tail}'
                  f'<span class="bm">{E(r["sport"])} · {E(r["game"])} · {E(t12(r.get("start_ct") or ""))} CT · agree {E(r.get("agree") or "")}</span></div>')
    for r in rows:
        if r.get("status")=="wait":
            li.append(f'<div class="bi bn">WAIT: <b>{E(r["pick"])}</b> ML · model {float(r["win_pct"]):.1f}%'
                      f'<span class="bm">{E(r["sport"])} · {E(r["game"])} · {E(t12(r.get("start_ct") or ""))} CT · {E(r.get("note") or "")}</span></div>')
    hdr='Official Winners Picks'
    if not li:
        li.append('<div class="bn">No plays today.</div>')
    return (f'<div class="betsbox" id="winners-tier"><div class="bh">{hdr}</div>'
            f'<div class="bm">{E(recline)}</div>'
            + "".join(li) + '</div>')

def winners_parlays_html(today):
    """Dec 16 2026 parlays (Luis 6:38 AM CT: "Anything after that we can include in parlays."): 2-leg parlays of
    Winners-tier parlay legs, own ledger /workspace/betsim/desk2/data/winners_parlay_ledger.csv, separate from the
    straight Winners record. Grand Line only."""
    if str(today) < "2026-12-16":
        return ''
    import csv as _csv
    try:
        rows=[r for r in _csv.DictReader(open("/workspace/betsim/desk2/data/winners_parlay_ledger.csv"))
              if r.get("date")==str(today)]
    except Exception:
        rows=[]
    legs=[]
    try:
        legs=[r for r in _csv.DictReader(open("/workspace/betsim/desk2/data/winners_tier_ledger.csv"))
              if r.get("date")==str(today) and r.get("tier")=="WINNERS" and (r.get("status")=="parlay_leg"
              or (r.get("status")=="sit_out" and (r.get("note") or "").startswith("parlay leg left unpaired")))]
    except Exception:
        pass
    def t12(x):
        try: return dt.datetime.strptime(x, "%H:%M").strftime("%-I:%M %p")
        except Exception: return x
    def px(x):
        x=str(x or "").strip()
        return ("+"+x) if x and not x.startswith(("-","+")) else x
    li=[]
    ids=[]
    for r in rows:
        if r["parlay_id"] not in ids: ids.append(r["parlay_id"])
    for pid in ids:
        ls=[r for r in rows if r["parlay_id"]==pid]
        pr=ls[0].get("parlay_result") or "pending"
        tail="" if pr in ("pending","") else f" · {E(pr)}"
        parts=" + ".join(f'<b>{E(r["pick"])}</b> ML {float(r["win_pct"]):.1f}% ({E(px(r.get("price")))}, {E(t12(r.get("start_ct") or ""))} CT)' for r in ls)
        li.append(f'<div class="bi">Parlay {E(pid.split("-")[-1])}: {parts} · $20{tail}<span class="bm">[parlay · not in straight record]</span></div>')
    used={r["espn_id"] for r in rows}
    for r in legs:
        if r["espn_id"] not in used:
            li.append(f'<div class="bi bn">Sits out (odd parlay leg, not paired): <b>{E(r["pick"])}</b> ML · model {float(r["win_pct"]):.1f}%'
                      f'<span class="bm">{E(r["sport"])} · {E(r["game"])} · {E(t12(r.get("start_ct") or ""))} CT</span></div>')
    if not li:
        li.append('<div class="bn">No parlays today.</div>')
    hdr='PARLAYS · separate from straights · 2 legs · no nightly limit · $20 each'
    rule=('legs: Winners-tier picks (unanimous) worse than -300 up to -550 (CBB 75%+, NBA 73%+, NFL/CFB 70%+), no NHL, '
          'no ROUGH / low-sample, waiting or unpriced legs, no two legs from the same game · paired by highest model win %, each leg used once · an odd leftover leg sits out')
    return (f'<div class="betsbox" id="winners-parlays"><div class="bh">{hdr}</div>'
            f'<div class="bm">{rule}</div>' + "".join(li) + '</div>')

def paper_boosters_html(today):
    """Dec 25 2026 (Luis OK, Edge War Room; Strawhat made the boosters official as their own lane):
    "Official Boosters (separate record)", shown directly BELOW the Official Winners box and kept out of the
    Winners record line. Display only: never writes picks, tiers, ledgers or grading, and never touches the
    Official Winners box. Model win % only (no prices, odds or market no-vig %).
    Reads BetSim's booster list, first file found:
      /workspace/betsim/boosters_official/boosters_official.csv   (BetSim's official booster lane, Dec 25)
      /workspace/betsim/desk2/data/paper_boosters_<YYYY-MM-DD>.csv
      /workspace/betsim/desk2/data/paper_boosters_latest.csv
    Columns used: date, booster (or item), sport, game, pick, win_pct (or model_wp / consensus_wp), start_ct, result, tag.
    If no BetSim booster file exists, 2026-12-25 only falls back to the two rows Strawhat posted that day."""
    import csv as _csv
    d=str(today)
    src=None
    for p in ("/workspace/betsim/boosters_official/boosters_official.csv",
              f"/workspace/betsim/desk2/data/paper_boosters_{d}.csv",
              "/workspace/betsim/desk2/data/paper_boosters_latest.csv"):
        if os.path.exists(p):
            src=p; break
    rows=[]; allrows=[]
    if src:
        try:
            with open(src, newline="") as f:
                allrows=list(_csv.DictReader(f))
            rows=[r for r in allrows if (r.get("date") or "").strip()==d]
        except Exception:
            rows=[]; allrows=[]
    elif d=="2026-12-25":
        rows=[
            {"date":d,"sport":"NBA","game":"Oklahoma City Thunder @ Minnesota Timberwolves","start_ct":"19:00",
             "pick":"Minnesota Timberwolves ML","booster":"rested_vs_b2b","model_wp":"62.0","tag":"rested vs OKC on its 3rd game in 4 nights"},
            {"date":d,"sport":"NBA","game":"Denver Nuggets @ Golden State Warriors","start_ct":"21:30",
             "pick":"Denver Nuggets ML","booster":"rested_vs_b2b","model_wp":"60.8","tag":"rested vs GSW on its 3rd game in 4 nights"},
        ]
    # Winners picks today (read only): a pick already in the Official Winners box is not repeated here
    official=set()
    try:
        for r in _csv.DictReader(open("/workspace/betsim/desk2/data/winners_tier_ledger.csv")):
            if r.get("date")==d and r.get("tier")=="WINNERS" and r.get("status")=="official":
                official.add(((r.get("game") or "").strip().lower(), re.sub(r"\s+ml$","",(r.get("pick") or "").strip().lower())))
    except Exception:
        pass
    labels=[("fs_confirm","Full-Site Preview confirms 65–69.9% all-agree"),
            ("fs_cbb","Full-Site Preview as the college basketball vote"),
            ("cbb_vote","Full-Site Preview as the college basketball vote"),
            ("v2.2","Preview v2.2 college basketball"),
            ("v22","Preview v2.2 college basketball"),
            ("rest","Rested team vs. a back-to-back team"),
            ("b2b","Rested team vs. a back-to-back team"),
            ("nhl","NHL over/under"),
            ("under_drop","Under dropped, key player hurt"),
            ("drop_under","Under dropped, key player hurt")]
    def lab(r):
        k=(r.get("booster") or r.get("item") or "").strip()
        kl=k.lower()
        for key,v in labels:
            if key in kl: return v
        return k.replace("_"," ")
    def wp(r):
        for c in ("win_pct","model_wp","consensus_wp"):
            v=pct(r.get(c))
            if v is not None: return v
        return None
    def t12(x):
        x=(x or "").strip()
        try: return dt.datetime.strptime(x, "%H:%M").strftime("%-I:%M %p")
        except Exception: return x
    # start time: use the file's start_ct; if absent, look it up from the board's games.json kickoff (same date + matchup)
    kick={}
    try:
        _G=json.load(open(REAL)); _G=_G.get("games",_G) if isinstance(_G,dict) else _G
        for g in _G:
            k=str(g.get("kickoff_ct") or "")
            if k[:10]==d and g.get("away") and g.get("home"):
                kick[f'{g["away"]} @ {g["home"]}'.strip().lower()]=k[11:16]
    except Exception:
        pass
    # Dec 25 detail Strawhat posted for the two rested-team plays
    detail25={("oklahoma city thunder @ minnesota timberwolves","minnesota timberwolves"):"rested vs OKC on its 3rd game in 4 nights",
              ("denver nuggets @ golden state warriors","denver nuggets"):"rested vs GSW on its 3rd game in 4 nights"}
    li=[]; seen=set()
    for r in rows:
        game=(r.get("game") or "").strip(); pick=(r.get("pick") or "").strip()
        start=(r.get("start_ct") or "").strip() or kick.get(game.lower(),"")
        if not pick: continue
        pk=re.sub(r"\s+ml$","",pick.lower())
        if (game.lower(), pk) in official: continue
        key=(game.lower(), pk, lab(r))
        if key in seen: continue
        seen.add(key)
        w=wp(r)
        res=(r.get("result") or "").strip()
        tail="" if res.lower() in ("","pending") else f" · {E(res)}"
        L=lab(r)
        if "nhl" in (r.get("booster") or r.get("item") or "").lower() and pick.lower().startswith("over"):
            L+=" · Over"
        det=(r.get("tag") or "").strip()
        if d=="2026-12-25" and (game.lower(), pk) in detail25:
            det=detail25[(game.lower(), pk)]
        meta=" · ".join(x for x in (E((r.get("sport") or "").strip()), E(game), (E(t12(start))+" CT") if start else "", E(L), E(det)) if x)
        li.append(f'<div class="bi"><b>{E(pick)}</b>' + ("" if re.search(r"\b(ml|over|under)\b", pick.lower()) else " ML")
                  + (f' · model {w:.1f}%' if w is not None else '') + tail + f'<span class="bm">{meta}</span></div>')
    if not li:
        li.append('<div class="bn">No boosters today.</div>')
    # running graded W-L for this lane only (separate from the Winners record), only when the file carries results
    W=L_=P=0
    for r in allrows:
        res=(r.get("result") or "").strip().upper()
        if res=="W": W+=1
        elif res=="L": L_+=1
        elif res in ("P","PUSH"): P+=1
    recline=(f'<div class="bm">Booster record: {W}-{L_}' + (f'-{P}' if P else '') + '</div>') if (W or L_ or P) else ''
    return ('<div class="betsbox" id="official-boosters"><div class="bh">Official Boosters (separate record)</div>'
            + "".join(li) + recline
            + '<div class="bm">These trends have only about 30–40 graded games each.</div></div>')


def all_models_html(today):
    """2026-12-14 (Luis OK, Edge War Room): full Combined Winner Board (every model's call) shown directly under the
    Winners tier, so Luis needs one link. Display only: reads /workspace/shared-desk/paper-agreement/combined-board/latest.csv
    at build time and never writes picks, tiers, ledgers or grading. Model win % only (no market figures)."""
    import csv as _csv
    src="/workspace/shared-desk/paper-agreement/combined-board/latest.csv"
    try:
        with open(src, newline="") as f:
            rows=list(_csv.DictReader(f))
    except Exception:
        return ''
    rows=[r for r in rows if (r.get("date") or "")==str(today) and (r.get("tier") or "").strip() != "No engine reported"]
    if not rows:
        return ''
    # sit-outs: same rule as the Winners tier (ML deep-check DROP on a Tier 1 game); the ledger status wins when present
    drops={}
    try:
        with open(f"/workspace/shared-desk/paper-agreement/deep-check/deep_check_{today}.csv", newline="") as f:
            for r in _csv.DictReader(f):
                if (r.get("market") or "").lower()=="ml" and (r.get("keep_drop") or "").strip().upper()=="DROP":
                    drops[(r.get("game") or "").strip()]=1
    except Exception:
        pass
    led={}
    try:
        with open("/workspace/betsim/desk2/data/winners_tier_ledger.csv", newline="") as f:
            for r in _csv.DictReader(f):
                if r.get("date")==str(today) and r.get("tier")=="WINNERS":
                    led[str(r.get("espn_id"))]=r.get("status") or ""
    except Exception:
        pass
    order=["Tier 1","Tier 2","Tier 3","2/2 Agreement (Tracking)","Split / Tracking","No engine reported"]
    labels={"Tier 1":"Tier 1 \u00b7 Winners tier candidates (all models agree, 70%+)",
            "Tier 2":"Tier 2 \u00b7 tracking (all agree, 65\u201370%)",
            "Tier 3":"Tier 3 \u00b7 tracking (all agree, under 65%)",
            "2/2 Agreement (Tracking)":"2/2 agreement \u00b7 tracking (only two models reported)",
            "Split / Tracking":"Splits \u00b7 tracking (models disagree)",
            "No engine reported":"No model reported"}
    def wp(v):
        try: return float(v)
        except Exception: return None
    def t12(x):
        try: return dt.datetime.strptime((x or "").strip(), "%H:%M").strftime("%-I:%M %p")
        except Exception: return x or "TBD"
    def tier_key(r):
        t=(r.get("tier") or "").strip()
        return order.index(t) if t in order else len(order)
    rows.sort(key=lambda r:(tier_key(r), -(wp(r.get("consensus_wp")) or 0), r.get("start_ct") or ""))
    engines=[("betsim","BetSim"),("fivesport","Five-Sport"),("modellab","Model Lab"),("upgraded","Upgraded")]
    out=[]; cur=None
    for r in rows:
        t=(r.get("tier") or "").strip()
        if t!=cur:
            cur=t
            n=sum(1 for x in rows if (x.get("tier") or "").strip()==t)
            out.append(f'<div class="amh">{E(labels.get(t, t or "Other"))} <span class="bm" style="display:inline">({n})</span></div>')
        pick=(r.get("consensus_pick") or "").strip()
        split="split" in t.lower()
        if pick and split: head=f'Split \u00b7 majority <b>{E(pick)}</b>'
        elif pick: head=f'Pick: <b>{E(pick)}</b>'
        else: head='<span class="bn">No consensus pick</span>'
        c=wp(r.get("consensus_wp"))
        if c is not None and pick: head+=f' \u00b7 model {c:.1f}%'
        agree=f'{r.get("agree_count") or 0}/{r.get("n_engines") or 0}'
        eng=[]
        for k,lab in engines:
            ep=(r.get(f"{k}_pick") or "").strip(); ew=wp(r.get(f"{k}_wp"))
            if k=="upgraded" and (r.get("upgraded_model") or "").strip(): lab=r["upgraded_model"].strip()
            if k=="modellab" and ep and "Grand Line" in (r.get("modellab_source") or ""): lab="Model Lab (GL panel)"
            if ep:
                dis=' class="amdis"' if pick and ep!=pick else ''
                eng.append(f'<span{dis}>{E(lab)}: {E(ep)}{"" if ew is None else f" {ew:.1f}%"}</span>')
            elif k!="upgraded" or (r.get("upgraded_model") or "").strip():
                eng.append(f'<span class="amna">{E(lab)}: \u2014</span>')
        tier1 = t=="Tier 1"
        st=led.get(str(r.get("espn_id")))
        sit = tier1 and (st=="sit_out" if st else (r.get("game") or "").strip() in drops)
        wait = tier1 and st=="wait"
        # Dec 15 tweaks: the Winners ledger decides; a Tier 1 game with no ledger row is not in the tier
        notin = tier1 and not sit and not wait and bool(led) and st!="official"
        tags=[]
        if sit: continue
        elif wait: tags.append('<span class="amtag">WAIT (questionable key starter)</span>')
        elif notin: tags.append('<span class="amtag">tracking (not in Winners tier)</span>')
        elif tier1: tags.append('<span class="amtag amoff">IN WINNERS TIER</span>')
        else: tags.append('<span class="amtag">tracking</span>')
        if (r.get("game_state") or "").strip().lower() in ("tipped","final","live","in_progress"):
            tags.append('<span class="amtag">tipped</span>')
        sd=""
        if split and (r.get("split_detail") or "").strip():
            sd=f'<span class="bm">{E(r["split_detail"])}</span>'
        out.append(f'<div class="bi{" amsitrow" if sit else ""}">{head} \u00b7 agree {E(agree)} {" ".join(tags)}'
                   f'<span class="bm">{E(r.get("sport"))} \u00b7 {E(r.get("game"))} \u00b7 {E(t12(r.get("start_ct")))} CT \u00b7 {E(t or "")}</span>'
                   + (f'<span class="bm ameng">{" \u00b7 ".join(eng)}</span>' if eng else '') + sd + '</div>')
    built=""
    try:
        m=re.search(r"Built (\d{4}-\d{2}-\d{2} \d{1,2}:\d{2} [AP]M) CT", open("/workspace/shared-desk/paper-agreement/combined-board/latest.md").read(2000))
        if m: built=f" \u00b7 board built {m.group(1)} CT"
    except Exception:
        pass
    return ('<details class="betsbox" id="all-models"><summary class="bh" style="cursor:pointer">All Games \u2014 Model Picks '
            f'({len(rows)} games)</summary>'
            '<style>#all-models .amh{font-weight:700;font-size:13px;margin:8px 0 2px;color:var(--gold)}'
            '#all-models .amtag{font-size:11px;border:1px solid var(--line);border-radius:4px;padding:0 5px;color:var(--muted)}'
            '#all-models .amoff{color:#2ecc71;border-color:#2ecc71}#all-models .amsit{color:#e74c3c;border-color:#e74c3c}'
            '#all-models .ameng span{white-space:nowrap}#all-models .amdis{text-decoration:underline dotted}'
            '#all-models .amna{opacity:.6}#all-models .amsitrow{opacity:.85}</style>'
            + "".join(out) + '</details>')

def todays_bets_html(today):
    """Nov 25 2026 (Luis 11:11 AM CT): top box = only today's live BETs to place (price + model %). Read-only view of the
    tag ledger (tier_tags_PAPER.csv, BET rows) + board games.json; pick logic is unchanged."""
    import csv as _csv
    led="/workspace/betsim/out/ledger/tier_tags_PAPER.csv"
    try:
        G=json.load(open(REAL)); G=G.get("games",G) if isinstance(G,dict) else G
    except Exception:
        G=[]
    gi={(str(g.get("game_id")),str(g.get("market","")).lower()):g for g in G}
    # gate on the CURRENT tag run (tier_tags.json today rows); stale ledger BET rows from before a re-tag are ignored
    try:
        T=json.load(open("/workspace/pagebuild/tier_tags.json"))
        cur={(str(r[3]),str(r[5])) for r in (T.get("rows") or []) if r and str(r[0]).upper()=="BET"}
    except Exception:
        cur=set()
    items=[]
    try:
        for r in _csv.DictReader(open(led)):
            if r.get("date")!=str(today) or r.get("tag")!="BET":
                continue
            if (str(r.get("game") or ""),str(r.get("side") or "")) not in cur:
                continue
            g=gi.get((str(r.get("espn") or "").replace(".0",""),str(r.get("market","")).lower())) or {}
            px=num(r.get("bov_price"))
            if px is None:
                px=num((g.get("prices") or {}).get("bovada"))
            mp=num(g.get("board_pct"))
            if mp is None:
                mp=num(r.get("v5_p")) or num(r.get("v3_p"))
            items.append((r.get("kick") or "", r.get("sport") or "", r.get("game") or "", r.get("market") or "", r.get("side") or "", px, mp, r.get("result") or ""))
    except Exception:
        items=[]
    if not items:
        return '<div class="betsbox"><div class="bh">Bets to place today</div><div class="bn">No bets today. Every game below still shows our pick.</div></div>'
    li=[]
    for k,sp,gm,mk,sd,px,mp,res in sorted(items):
        t=k[11:16] if len(k)>=16 else k
        try: t=dt.datetime.strptime(t,"%H:%M").strftime("%-I:%M %p")
        except Exception: pass
        mps="" if mp is None else f"{mp*100:.0f}%"
        li.append(f'<div class="bi"><b>{E(sd)}</b> {E(mk.upper() if mk.lower()!="ml" else "ML")} · Bovada <b>{am(px) if px is not None else "—"}</b> · model {E(mps)} · $20'
                  f'<span class="bm">{E(sp)} · {E(gm)} · {E(t)} CT{(" · "+E(res)) if res else ""}</span></div>')
    return '<div class="betsbox"><div class="bh">Bets to place today</div>'+"".join(li)+'</div>'

def main():
    mock=not os.path.exists(REAL); rows=json.load(open(MOCK if mock else REAL))
    if isinstance(rows,dict): rows=rows.get("games",rows.get("rows",[]))
    rows=[norm(r) for r in rows if r.get("market") in ("ml","spread","total")]  # straight bets only
    w=l=p=0; usd=0.0
    for r in rows:
        if r.get("count_as_bet") is False or str(r.get("sport") or "").upper()=="CBB":
            continue
        if stars(edge(r),r):
            res=r.get("result"); w+=res=="W"; l+=res=="L"; p+=res=="P"; o=r["prices"].get("bovada")
            if res=="W" and o: usd+=20*(o/100 if o>0 else 100/-o)
            elif res=="L": usd-=20
    today=dt.datetime.now(CT).date(); games={}
    for r in rows:
        k=kick(r)
        if k is None or k.date()<today: continue  # today + upcoming (date chips); past days stay off
        games.setdefault(r["game_id"],[]).append(r)
    P=load_picks_panel()
    cards=[]
    dates=sorted({kick(rs[0]).date() for rs in games.values() if kick(rs[0])})
    for gid,rs in sorted(games.items(),key=lambda kv:min(kick(r) for r in kv[1])):
        r0=rs[0]; kt=kick(r0); t=kt.strftime("%a %-I:%M %p CT"); dstr=kt.date().isoformat()
        bym={}
        for r in rs:   # one row per market: prefer the starred / higher-edge side
            c=bym.get(r["market"])
            if c is None or ((edge(r) or -99) if r.get("playable") is not False else -99)>((edge(c) or -99) if c.get("playable") is not False else -99): bym[r["market"]]=r
        def _col_with_tier(m):
            mk={"ml":"ML","spread":"SPREAD","total":"TOTAL"}[m]
            label={"ml":"MONEYLINE","spread":"SPREAD","total":"TOTAL"}[m]
            tag,reason=lookup_tier(P, r0.get("away"), r0.get("home"), mk)
            # 2026-11-14: NBA spread + NFL spread are lean only (not Bet). Live Card rules unchanged.
            row=bym.get(m) or {}
            if row.get("slot_tag")=="LEAN" or row.get("board_presentation")=="lean_only":
                if (tag or "").upper()=="BET" or not tag:
                    tag="LEAN"
                    reason=row.get("slot_tag_reason") or reason or "lean only (slot rule)"
            if row.get("board_presentation")=="paper" or str(r0.get("sport") or "").upper()=="CBB":
                # keep existing tag but pill already marks paper/unproven for LEAN/FADE
                pass
            # Nov 28 2026 (Luis, -200 cap): board row leg_pool wins so a stale LEAN/BET
            # tag cannot mark a favorite shorter than -200 as a straight bet.
            lp=str(row.get("leg_pool") or "").upper()
            if lp in ("PARLAY_LEG","TEASER_LEG"):
                tag,reason=lp,(row.get("skip_reason") or reason or f"{lp}: shorter than -200 (not a straight bet)")
            pill=tier_pill(tag, reason, under_pct=True)  # PASS if none
            if m not in bym:
                # same-size empty box with PASS under a dashed %
                return (
                    f'<div class="col empty"><div class="mk">{label}</div>'
                    f'<div class="pk">—</div><div class="tag pass">no line</div>'
                    f'<div class="px">Bovada <b>—</b></div><div class="ref">&nbsp;</div>'
                    f'<div class="mo"><div class="mg"><div><b>—</b><span>v3</span></div></div>'
                    f'{pill}</div></div>'
                )
            base=col(bym[m])
            # Ensure exactly one tier-under under .mo (replace if injection already partial)
            if 'tier-under' in base:
                base=re.sub(r'<div class="tier-under">[\s\S]*?</div>', pill, base, count=1)
            else:
                i=base.find('<div class="mo">')
                if i!=-1:
                    j=base.find('</div></div>', i)
                    if j!=-1:
                        j+=len('</div></div>')
                        base=base[:j]+pill+base[j:]
                    else:
                        base=base+pill
                else:
                    base=base+pill
            return base
        cols="".join(_col_with_tier(m) for m in ("ml","spread","total"))
        hot=any(stars(edge(r),r) for r in bym.values())
        notes=" · ".join(dict.fromkeys(r["notes"] for r in rs if r.get("notes")))
        sp=str(r0.get("sport","")).upper()
        pa_s,ph_s,pl=proj_bits(rs)
        away,home=r0.get("away") or "?", r0.get("home") or "?"
        note_html=f'<div class="n">{E(notes)}</div>' if notes else ""
        a3any=any(r.get("agree3") for r in bym.values())
        a3head='<div class="agree3" title="all three models agree — strongest play, paper">agree3 · paper</div>' if a3any else ""
        cbb=sp=="CBB" or any(r.get("board_presentation")=="paper" and str(r.get("sport") or "").upper()=="CBB" for r in bym.values())
        paperhead='<div class="paper-slot">PAPER · not a bet</div>' if cbb else ""
        cards.append(
            f'<div class="c{" hot" if hot else ""}{" agree3play" if a3any else ""}" data-sp="{E(sp)}" data-date="{dstr}">'
            f'<div class="ghead"><div class="teams">'
            f'<div class="tm">{logo_html(sp,away)}<div class="tn">{E(away)}</div><div class="ps">{pa_s}</div></div>'
            f'<div class="tm">{logo_html(sp,home)}<div class="tn"><span class="at">@</span> {E(home)}</div><div class="ps">{ph_s}</div></div>'
            f'</div><div class="meta"><div class="when">{E(t)}</div><div class="sp">{E(sp)}{a3head}{paperhead}</div></div></div>'
            f'{pl}<div class="cols">{cols}</div>{note_html}</div>'
        )
    # 2026-12-22 (Luis OK, Edge War Room): add CBB game cards from combined_winner_board_<date>.csv so CBB tab renders on Grand Line.
    if not any('data-sp="CBB"' in c for c in cards):
        import csv as _cbbcsv
        _cbb_dates = sorted(set(dates) | {today})
        for _cd in _cbb_dates:
            _cf = f"/workspace/shared-desk/paper-agreement/combined-board/combined_winner_board_{_cd.isoformat()}.csv"
            if not os.path.exists(_cf):
                continue
            try:
                _crows = [r for r in _cbbcsv.DictReader(open(_cf)) if (r.get("sport") or "").strip().upper() == "CBB"]
            except Exception:
                continue
            _crows.sort(key=lambda r: (str(r.get("unanimous")).lower() != "true", -float(r.get("consensus_wp") or 0)))
            for r in _crows:
                _aw = (r.get("away_team") or "?").strip()
                _hm = (r.get("home_team") or "?").strip()
                _pk = (r.get("consensus_pick") or "").strip()
                try:
                    _wp = float(r.get("consensus_wp") or 0)
                except ValueError:
                    _wp = 0.0
                _uni = str(r.get("unanimous") or "").strip().lower() == "true"
                _ag = f'{r.get("agree_count") or ""}/{r.get("n_engines") or ""}'
                _st = (r.get("start_ct") or "").strip()
                try:
                    _tstr = dt.datetime.strptime(_st, "%H:%M").strftime("%-I:%M %p CT")
                except Exception:
                    _tstr = (_st + " CT") if _st else ""
                _m_bits = []
                for _ek, _el in (("betsim_wp", "BetSim"), ("fivesport_wp", "Five-Sport"), ("modellab_wp", "Model Lab")):
                    if r.get(_ek):
                        try:
                            _m_bits.append(f'<div><b>{float(r[_ek]):.1f}%</b><span>{_el}</span></div>')
                        except ValueError:
                            pass
                _badge = '<div class="agree3">unanimous ' + E(_ag) + '</div>' if _uni else f'<div class="paper-slot">split {E(_ag)}</div>'
                _col_ml = (
                    f'<div class="col{" star" if _uni and _wp >= 70 else ""}">'
                    f'<div class="mk">MONEYLINE</div>'
                    f'<div class="pk">{E(_pk)}</div>'
                    f'<div class="mo"><b>{_wp:.1f}%</b> model win %</div>'
                    f'<div class="mg">{"".join(_m_bits)}</div></div>'
                )
                cards.append(
                    f'<div class="c{" agree3play" if _uni and _wp >= 70 else ""}" data-sp="CBB" data-date="{_cd.isoformat()}">'
                    f'<div class="ghead"><div class="teams">'
                    f'<div class="tm">{logo_html("CBB", _aw)}<div class="tn">{E(_aw)}</div><div class="ps"></div></div>'
                    f'<div class="tm">{logo_html("CBB", _hm)}<div class="tn"><span class="at">@</span> {E(_hm)}</div><div class="ps"></div></div>'
                    f'</div><div class="meta"><div class="when">{E(_tstr)}</div><div class="sp">CBB{_badge}</div></div></div>'
                    f'<div class="cols">{_col_ml}</div></div>'
                )
    # sport tab order: NFL, CFB, NBA, NHL, CBB, then any others
    present=sorted({(c.split('data-sp="')[1].split('"')[0] if 'data-sp="' in c else "") for c in cards})
    present=[x for x in present if x]
    order=["NFL","CFB","NBA","NHL","CBB"]
    sports=[s for s in order if s in present]+[s for s in present if s not in order]
    # 2026-10-19 (Luis via Strawhat): NBA Props tab, today's CT date only, PAPER / UNPROVEN
    NP=os.path.join(os.path.dirname(REAL),"nba_props.json"); NL=os.path.join(os.path.dirname(REAL),"nba_props_ledger.json")
    try: npd=json.load(open(NP))
    except Exception: npd={"props":[],"date":str(today)}
    props=[x for x in npd.get("props",[]) if x.get("date")==str(today)]
    try: led=json.load(open(NL))["items"]
    except Exception: led=[]
    gl=[i for i in led if i.get("result") in ("W","L","P")]; pw=sum(i["result"]=="W" for i in gl); pl=sum(i["result"]=="L" for i in gl); pp=sum(i["result"]=="P" for i in gl); pu=sum(i["units"] for i in gl)*20
    def pcard(x):
        b=x["prices"].get("bovada"); d=x["prices"].get("dk"); e=x.get("edge_pct"); e=None if e is None else e*100; st=stars(e,{"prop_market":x.get("market"),"prices":x["prices"]})
        px=f'Bovada <b>{am(b)}</b>' if b is not None else (f'DK <b>{am(d)}</b> <span class="fs">(fallback, no Bovada)</span>' if d is not None else '<span class="pass">no price yet</span>')
        tag=f'<div class="tag s">{st} <small>{e:+.1f}pp</small></div>' if st else '<div class="tag pass">no star</div>'
        k=kick({"kickoff_ct":x.get("kickoff_ct")}); t=k.strftime("%-I:%M %p CT") if k else ""
        return (
            f'<div class="c pc" data-sp="NBA PROPS"><div class="h">NBA PROP · {E(t)} · {E(x["game"])}</div>'
            f'<div class="m">{E(x["player"])} <span>{E(str(x.get("team") or ""))}</span></div><div class="cols"><div class="col{" star" if st else ""}"><div class="mk">{E(x["market"].upper())}</div>'
            f'<div class="pk">{E(str(x["side"]).title())} {x["line"]:g}</div>{tag}<div class="px">{px}</div></div>'
            f'<div class="col"><div class="mk">MODEL</div><div class="mg"><div><b>{x["model_pct"]*100:.0f}%</b><span>Sim Bot props model</span></div></div></div></div></div>'
        )
    props.sort(key=lambda x:(x.get("kickoff_ct") or "", -x["model_pct"]))
    pcards=[pcard(x) for x in props]
    phead=f'<div class="c pc" data-sp="NBA PROPS"><div class="h">NBA PROPS · {E(str(today))} only · PAPER / UNPROVEN — NBA props have no graded history; not plays</div><div class="m">Paper record: {pw}-{pl}-{pp} · {"+" if pu>=0 else "−"}${abs(pu):.0f} at $20 flat</div></div>'
    if not pcards: pcards=['<div class="c pc" data-sp="NBA PROPS"><p>No NBA props today.</p></div>']
    # NBA Props tab removed from the desk (Luis Nov 9 2026); do not append prop cards.
    if not P: P=load_picks_panel()
    # Nov 25 2026 11:11 AM CT (Luis): Live Card / Lean / Fade / Record tabs and panels removed from the page.
    _cp=combos_panels(); cards=cards+_cp
    sport_btns="".join(f'<button type="button" data-t="{E(x)}">{E(x)}</button>' for x in sports)
    live_n=len((P.get("live") or {}).get("rows") or [])
    blf_n=len((P.get("tiers") or {}).get("rows") or [])
    tabs=('<div class="tabs"><button type="button" class="on" data-t="ALL">All</button>'
          +sport_btns
          +(f'<button type="button" data-t="TEASERS PARLAYS">Teasers &amp; Parlays</button>' if _cp else '')+'</div>')
    date_btns=[]
    for d in dates:
        lab=d.strftime("%a %-d")
        on=' class="on"' if d==today else ""
        date_btns.append(f'<button type="button" data-d="{d.isoformat()}"{on}>{E(lab)}</button>')
    dates_html='<div class="dates" id="datechips">'+("".join(date_btns) or f'<button type="button" class="on" data-d="{today.isoformat()}">{E(today.strftime("%a %-d"))}</button>')+'</div>'
    banner='<div class="mock">MOCK DATA — real feed not yet available</div>' if mock else ''
    now=dt.datetime.now(CT)
    now_s=now.strftime("%b %-d %-I:%M %p CT")
    date_label=now.strftime("%a %b %-d, %Y")
    live=P.get("live") or {}
    frec=live.get("filtered_rec") or ["",""]
    recs=(P.get("tiers") or {}).get("records") or {}
    lean=recs.get("LEAN") or {}
    fade=recs.get("FADE") or {}
    bet=recs.get("BET") or {}
    rec_html=""  # Nov 28 2026 (Luis 10:51 AM CT): removed the top "Bets" record chip
    bets_html=todays_bets_html(today)
    winners_html=winners_tier_html(today)
    cbb_html=cbb_paper_html(today)
    fx_chips=[]
    for f in (P.get("fixit") or []):
        seg=str(f.get("segment") or "").replace("FIX-IT","").strip()
        seg=re.sub(r"^\d+\.\s*","",seg)
        if len(seg)>28: seg=seg[:27]+"…"
        st=str(f.get("status") or "")
        paper=" paper" if "paper" in st.lower() or "not ready" in st.lower() else ""
        short="paper" if "paper" in st.lower() else (st[:18]+"…" if len(st)>18 else st)
        fx_chips.append(f'<a class="fx-chip{paper}" href="#fixit" data-open="RECORD">{E(seg)} · {E(short)}</a>')
    fixit_html='<div class="fixit-strip"><span class="fx-lab">Fix-it</span>'+("".join(fx_chips) or '<span class="fx-chip">none listed</span>')+'</div>'
    star_usd=("+" if usd>=0 else "−")+f"${abs(usd):.0f}"
    body_cards="".join(cards) or '<p style="padding:14px">No games today.</p>'
    page=(
        '<!doctype html><html lang="en" data-skin="glp-sl-20261110"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Grand Line Picks</title>'
        '<link rel="icon" type="image/png" sizes="32x32" href="assets/favicon-32.png">'
        '<link rel="icon" type="image/png" sizes="48x48" href="assets/favicon-48.png">'
        '<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">'
        '<meta property="og:title" content="Grand Line Picks">'
        '<meta property="og:image" content="assets/og-image.jpg">'
        '<meta name="twitter:card" content="summary">'
        '<meta name="twitter:title" content="Grand Line Picks">'
        '<meta name="twitter:image" content="assets/og-image.jpg">'
        '<!-- glp-restyle 2026-11-10 -->'
        '<style>\n'+CSS+'\n</style></head><body>'+banner+
        '<div class="top"><div class="top-inner">'
        '<div class="brandrow"><div class="brand">'
        '<img src="assets/glp_logo_256.png" width="48" height="48" alt="Grand Line Picks logo">'
        f'<div><div class="t">Grand Line Picks</div><div class="sub">{E(date_label)} · single board · model % only · $20 flat</div></div>'
        '</div></div>'
        +(f'<div class="recstrip-top">{rec_html}</div>' if rec_html else '')+
        f'{winners_html}{paper_boosters_html(today)}{all_models_html(today)}'
        f'<div class="rec-note">Updated {E(now_s)}</div>'
        '</div></div>'
        f'<div class="navstick"><div class="nav-inner">{dates_html}{tabs}</div></div>'
        f'<main class="board">{body_cards}</main>'
        '<script>\n'+JS+'\n</script></body></html>'
    )
    # Nov 6 2026 (Luis): page-side rollover at midnight CT: hide stale day's games/card/board until the next rebuild
    _bd=str(today)
    _roll=('<script>(function(){var bd="'+_bd+'";function td(){return new Intl.DateTimeFormat("en-CA",{timeZone:"America/Chicago"}).format(new Date())}'
      'function chk(){if(td()===bd)return;var today=td();'
      'document.querySelectorAll(".c").forEach(function(c){var sp=c.dataset.sp||"", dd=c.dataset.date||"";'
      'if(sp==="RECORD"||sp==="BET LEAN FADE")return;'
      'if(dd&&dd>=today)return;'
      'if(sp==="LIVE CARD"||sp==="BOARD AGREE"||sp==="NBA PROPS"||!c.classList.contains("panel")){'
      'c.querySelectorAll("table,.cols,.mo,.ghead,.proj").forEach(function(t){t.remove()});if(!c.querySelector(".stale")){var p=document.createElement("p");p.className="pass stale";'
      'p.textContent="New CT day: yesterday\u2019s games hidden. Today\u2019s board fills on the next refresh.";c.appendChild(p)}}});'
      'var chip=document.querySelector(".dates button[data-d=\'"+today+"\']")||document.querySelector(".dates button:not([data-d=\'"+bd+"\'])");'
      'if(chip){chip.click()}}'
      'chk();setInterval(chk,60000)})();</script>')
    page=page.replace("</body>",_roll+"</body>") if "</body>" in page else page+_roll
    open(os.path.join(H,"index.html"),"w").write(page); print("built","MOCK" if mock else "REAL",len(rows),"rows",sum(1 for c in cards if "data-date=" in c),"games")
main()
