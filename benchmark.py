"""OACI 0.2.2: frozen RRab benchmark, not discovery certification."""
import csv, hashlib, io, json, math, os, random, sqlite3, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import numpy as np
import requests
from astropy.timeseries import LombScargle
from scipy.stats import binomtest

R=Path("validation"); R.mkdir(exist_ok=True)
RAW=R/"raw"; RAW.mkdir(exist_ok=True)
GAIA="https://gea.esac.esa.int/tap-server/tap/sync"
SDSS="https://faculty.washington.edu/ivezic/sdss/calib82/dataV2/stripe82calibStars_v4.2.dat"
ZTF="https://irsa.ipac.caltech.edu/cgi-bin/ZTF/nph_light_curves"
C=dict(version="0.2.2",seed=20261129,cohort="sesar2010-sdss42-v1",target_per_class=150,band="g",collection="ztf_dr24",min_n=80,min_span=60,min_power=.35,min_amp=.08,min_snr=5,min_half_power=.22,phase_coverage=.8,period_min=.2,period_max=20,period_tolerance=.01,minimum_evaluable=100,minimum_sensitivity=.8,minimum_specificity=.95,minimum_period_recovery=.8)
STATES=("SIGNAL","REJECT_SCREEN","INSUFFICIENT","ERROR")
def now():return datetime.now(timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def h(p):return sha(Path(p).read_bytes())
def dump(p,x):
    p=R/p; t=p.with_suffix(".tmp");t.write_text(json.dumps(x,sort_keys=True,indent=2,allow_nan=False));t.replace(p)
def read(p):return json.loads((R/p).read_text())
def config():return dict(**C,code_sha256=h(__file__),git_sha=os.getenv("GITHUB_SHA"))
def request(url,params=None,method="GET"):
    for i in range(3):
        try:
            r=requests.request(method,url,params=params if method=="GET" else None,data=params if method=="POST" else None,timeout=(15,90),headers={"User-Agent":"OACI scientific pilot/0.2.2"})
            r.raise_for_status()
            return r.content
        except requests.RequestException as e:
            if i==2 or (e.response is not None and 400<=e.response.status_code<500 and e.response.status_code not in (408,429)):raise
            time.sleep(2**i)
def save(b):
    k=sha(b);p=RAW/(k+".dat")
    if not p.exists():p.write_bytes(b)
    return k
def rows(b,cols):
    rd=csv.DictReader(io.StringIO(b.decode("utf-8-sig")))
    if not set(cols)<=set(rd.fieldnames or []):raise ValueError("Unexpected CSV schema: "+str(rd.fieldnames))
    return list(rd)
def sep(ra,dec,x,y):
    a,b,c,d=np.radians([ra,dec,x,y]);return float(np.degrees(2*np.arcsin(np.sqrt(np.clip(np.sin((b-d)/2)**2+np.cos(b)*np.cos(d)*np.sin((a-c)/2)**2,0,1))))*3600)
def prepare():
    if (R/"commitment.json").exists():raise ValueError("Cohort already frozen")
    refs=[];sources={}
    # IRSA documented positive-position example, independent of the benchmark labels.
    p=dict(POS="CIRCLE 298.0025 29.87147 0.0014",BANDNAME="g",COLLECTION=C["collection"],FORMAT="CSV")
    z=request(ZTF,p); zrows=rows(z,["oid","hjd","mag","magerr","catflags","filtercode","ra","dec"])
    if not zrows:raise ValueError("ZTF preflight returned no data")
    sources["ztf_preflight"]=dict(url=ZTF,params=p,sha256=save(z),n=len(zrows),fetched=now())
    # New, separately identified cohort: published SDSS RRab reference, no Gaia TAP.
    import gzip
    base="https://raw.githubusercontent.com/astroML/astroML-data/main/datasets/S82_RRLyr/"
    tables={}
    for name in ("table2.dat.gz","table3.dat.gz"):
        b=request(base+name)
        if b[:2]!=b"\x1f\x8b":raise ValueError("Static source is not gzip")
        raw=gzip.decompress(b)
        tables[name]=[line.split() for line in raw.decode("ascii").splitlines() if line.strip() and not line.lstrip().startswith("#")]
        if len(tables[name])!=483:raise ValueError("Unexpected Sesar row count")
        sources[name]=dict(url=base+name,sha256=save(b),fetched=now(),rows=483,doi="10.1088/0004-637X/708/1/717")
    meta={x[0]:x for x in tables["table3.dat.gz"]}
    if len(meta)!=483 or len({x[0] for x in tables["table2.dat.gz"]})!=483:raise ValueError("Duplicate Sesar IDs")
    eligible=[]
    for fit in tables["table2.dat.gz"]:
        if fit[1].lower() not in ("ab","rrab"):continue
        x=meta[fit[0]]
        ra=float(x[1])%360;dec=float(x[2]);mag=float(x[7]);period=float(fit[2])
        if not (15<=mag<19.5 and -1.25<=dec<=1.25 and (ra>=310 or ra<=60) and .2<=period<=2):continue
        key="Sesar2010:"+fit[0]
        eligible.append((sha((str(C["seed"])+key).encode()),dict(ref=key,ra=ra,dec=dec,mag=mag,period=period,label=1,bin=int(mag),source_row_fit=" ".join(fit),source_row_position=" ".join(x))))
    if len(eligible)<150:raise ValueError(f"Sesar eligible count {len(eligible)} < 150; do not change cohort retrospectively")
    refs=[v for _,v in sorted(eligible,key=lambda a:a[0])[:150]]
    sources["cohort"]=dict(eligible=len(eligible),selected=150,selection="SHA256(seed+reference ID), no ZTF data used",magnitude="Sesar table3 g, as published; control match approximate")
    # Match control counts by the integer magnitude bins of the selected positives.
    quotas={lo:sum(v["bin"]==lo for v in refs) for lo in range(15,20)}
    # Publisher documents identical column layout in v2.6 and v4.2.
    b=request(SDSS);sources["sdss"]=dict(url=SDSS,sha256=sha(b),fetched=now(),bytes=len(b))
    import gzip
    stream=gzip.GzipFile(fileobj=io.BytesIO(b)) if b[:2]==b"\x1f\x8b" else io.BytesIO(b)
    pool={lo:[] for lo,n in quotas.items() if n};matched=0
    for raw in stream:
        if not raw.startswith(b"CALIBSTARS"):continue
        a=raw.split();matched+=1
        try:
            if len(a)<37:continue
            ra,dec,mag=float(a[1]),float(a[2]),float(a[14]);lo=int(mag)
            if lo not in pool or not (15<=mag<19.5) or not(-1.25<=dec<=1.25 and (ra>=310 or ra<=60)):continue
            if any(int(a[i])<10 or not 0<=float(a[i+4])<=.03 or not 0<=float(a[i+5])<3 for i in (13,19,25)):continue
            key=f"SDSS:{ra:.8f}:{dec:.8f}"
            pool[lo].append((sha((str(C["seed"])+key).encode()),dict(ref=key,ra=ra,dec=dec,mag=mag,period=None,label=0,bin=lo,source_row=raw.decode().strip())))
        except (ValueError,IndexError):continue
    if matched<100000:raise ValueError("SDSS schema or truncated catalogue")
    sources["sdss"]["rows"]=matched
    sources["sdss"]["sha256"]=save(b)
    for lo,items in pool.items():
        sel=[]
        for _,x in sorted(items,key=lambda z:z[0]):
            if any(sep(x["ra"],x["dec"],v["ra"],v["dec"])<3 for v in refs+sel):continue
            sel.append(x)
            if len(sel)==quotas[lo]:break
        if len(sel)!=quotas[lo]:raise ValueError(f"Insufficient controls {lo}")
        refs.extend(sel)
    if len({v["ref"] for v in refs})!=300:raise ValueError("Duplicate reference")
    random.Random(C["seed"]).shuffle(refs)
    labels={f"B{i+1:04d}":v for i,v in enumerate(refs)}
    targets=[dict(id=k,ra=v["ra"],dec=v["dec"]) for k,v in labels.items()]
    dump("labels.json",labels);dump("targets.json",targets);dump("sources.json",sources)
    dump("commitment.json",dict(config=config(),target_sha256=h(R/"targets.json"),label_sha256=h(R/"labels.json"),source_sha256=h(R/"sources.json"),created=now()))
def spectrum(t,y,e):
    f=np.linspace(.05,5,max(1000,int(np.ceil(4.95*np.ptp(t)*5))+1))
    if len(f)>100000:raise ValueError("Grid cap")
    p=LombScargle(t-t.min(),y,e,fit_mean=True).power(f,method="fast",assume_regular_frequency=True)
    i=int(np.nanargmax(p));return f,p,i
def analyze(pts):
    t,y,e=np.asarray(pts,float).T
    ok=np.isfinite(t)&np.isfinite(y)&np.isfinite(e)&(e>0)&(e<=.15)
    t,y,e=t[ok],y[ok],e[ok]
    _,i=np.unique(t,return_index=True);t,y,e=t[i],y[i],e[i]
    m=dict(n=len(t),span_days=float(np.ptp(t)) if len(t) else 0.)
    if len(t)<80 or m["span_days"]<60:return "INSUFFICIENT",m
    f,p,i=spectrum(t,y,e);freq=float(f[i]);power=float(p[i]);half=[]
    for sel in (t<=np.median(t),t>np.median(t)):
        span=float(np.ptp(t[sel]))
        if span<10:return "INSUFFICIENT",m
        ff,pp,ii=spectrum(t[sel],y[sel],e[sel]);half.append(dict(frequency=float(ff[ii]),power=float(pp[ii]),span=span))
    stable=all(abs(x["frequency"]-freq)<=max(2/x["span"],.005*freq) and x["power"]>=.22 for x in half)
    amp=float(np.percentile(y,95)-np.percentile(y,5));snr=amp/float(np.median(e))
    phase=((t-t.min())*freq)%1;coverage=len(np.unique(np.floor(phase*20)))/20
    alias=abs(freq-round(freq))<.02 or i in (0,len(f)-1)
    # Spectral window at common cadence frequencies, diagnostic only.
    window={str(k):float(abs(np.mean(np.exp(2j*np.pi*k*(t-t.min()))))**2) for k in (1/365.25,1,2,3)}
    peaks=np.flatnonzero((p[1:-1]>p[:-2])&(p[1:-1]>=p[2:]))+1
    top=sorted(peaks,key=lambda j:p[j],reverse=True)[:5]
    m.update(period_days=1/freq,power=power,amplitude=amp,range_to_error=snr,phase_coverage=coverage,stable=stable,alias_warning=alias,halves=half,spectral_window=window,alternative_peaks=[dict(period_days=float(1/f[j]),power=float(p[j])) for j in top])
    passed=power>=.35 and amp>=.08 and snr>=5 and coverage>=.8 and stable and not alias and m["span_days"]*freq>=5
    return ("SIGNAL" if passed else "REJECT_SCREEN"),m
def collect(t):
    key=t["id"];ra=t["ra"];dec=t["dec"];meta=dict(id=key,fetched=now())
    par=dict(POS=f"CIRCLE {ra if ra<=180 else ra-360} {dec} {3/3600:.8f}",BANDNAME="g",COLLECTION=C["collection"],FORMAT="CSV")
    meta["request"]=dict(url=ZTF,params=par)
    try:
        b=request(ZTF,par);meta["sha256"]=save(b); rr=rows(b,["oid","hjd","mag","magerr","catflags","filtercode","ra","dec"]);groups={}
        for x in rr:
            try:
                if int(x["catflags"])!=0 or x["filtercode"].lower() not in ("zg","g"):continue
                d=sep(ra,dec,float(x["ra"]),float(x["dec"]))
                v=tuple(float(x[k]) for k in ("hjd","mag","magerr"))
                if d>2 or not all(np.isfinite(v)) or not 0<v[2]<=.15:continue
                groups.setdefault(x["oid"],[]).append((d,v))
            except (ValueError,TypeError):continue
        # Single curve selected by position and usable epochs, never by periodogram.
        ranking=sorted(groups,key=lambda k:(float(np.median([v[0] for v in groups[k]])),-len(groups[k]),k))
        if not ranking:meta.update(status="INSUFFICIENT",metrics={"n":0})
        else:
            oid=ranking[0];s,m=analyze([v[1] for v in groups[oid]])
            m.update(oid=oid,band="g",other_oids=ranking[1:],separation_arcsec=float(np.median([v[0] for v in groups[oid]])))
            meta.update(status=s,metrics=m)
    except Exception as e:meta.update(status="ERROR",metrics={},error=str(e))
    time.sleep(.5);return meta
def check(labels=False):
    c=read("commitment.json")
    if c["config"]!=config() or c["target_sha256"]!=h(R/"targets.json"):raise ValueError("Frozen protocol or cohort changed")
    if labels and (c["label_sha256"]!=h(R/"labels.json") or c["source_sha256"]!=h(R/"sources.json")):raise ValueError("Reference commitment changed")
    return c
def predict():
    check()
    if (R/"labels.json").exists():raise ValueError("Labels must not be available to prediction job")
    if (R/"predictions.json").exists():raise ValueError("Predictions already frozen")
    db=sqlite3.connect(R/"benchmark.sqlite");db.execute("CREATE TABLE IF NOT EXISTS predictions(id TEXT PRIMARY KEY,payload TEXT NOT NULL)")
    targets=read("targets.json")
    try:
        previous={k:json.loads(v) for k,v in db.execute("SELECT id,payload FROM predictions")}
        todo=[t for t in targets if t["id"] not in previous]
        with ThreadPoolExecutor(max_workers=3) as ex:
            for p in ex.map(collect,todo):
                db.execute("INSERT INTO predictions VALUES(?,?)",(p["id"],json.dumps(p,allow_nan=False)));db.commit();previous[p["id"]]=p
                dump("progress.json",dict(completed=len(previous),target=len(targets),discovery="LOCKED"))
        pred=[previous[t["id"]] for t in targets]
        dump("predictions.json",pred);dump("prediction_commitment.json",dict(sha256=h(R/"predictions.json"),created=now()))
    finally:db.close()
def rate(k,n):
    if not n:return None
    ci=binomtest(k,n).proportion_ci(.95,method="exact");return dict(k=k,n=n,value=k/n,ci95=[ci.low,ci.high])
def evaluate(pred,labels):
    if len(pred)!=len(labels) or {x["id"] for x in pred}!=set(labels):raise ValueError("Incomplete or duplicate predictions")
    count={str(c):dict.fromkeys(STATES,0) for c in (0,1)};good=det=0
    for p in pred:
        v=labels[p["id"]];count[str(v["label"])][p["status"]]+=1
        if v["label"] and p["status"]=="SIGNAL":
            det+=1;good+=abs(p["metrics"]["period_days"]/v["period"]-1)<=.01
    a,b=count["1"],count["0"];tp,fn,fp,tn=a["SIGNAL"],a["REJECT_SCREEN"],b["SIGNAL"],b["REJECT_SCREEN"]
    se,sp,rec=rate(tp,tp+fn),rate(tn,tn+fp),rate(good,det)
    met=tp+fn>=100 and tn+fp>=100 and se["value"]>=.8 and sp["value"]>=.95 and rec is not None and rec["value"]>=.8
    return dict(counts=count,confusion=dict(tp=tp,fn=fn,fp=fp,tn=tn),sensitivity=se,specificity=sp,period_recovery=rec,positive_coverage=rate(tp+fn,sum(a.values())),negative_coverage=rate(tn+fp,sum(b.values())),end_to_end_detection=rate(tp,sum(a.values())),thresholds_met=met,status="COMPLETE" if met else "NOT_PASSED",discovery="LOCKED_PENDING_INDEPENDENT_REVIEW")
def score():
    c=check(True);p=read("prediction_commitment.json")
    if p["sha256"]!=h(R/"predictions.json"):raise ValueError("Prediction hash mismatch")
    pred=read("predictions.json");labels=read("labels.json")
    for x in pred:
        if "sha256" in x and h(RAW/(x["sha256"]+".dat"))!=x["sha256"]:raise ValueError("Raw evidence mismatch")
    res=evaluate(pred,labels);res.update(config=c["config"],completed=len(pred),target=len(labels),prediction_sha256=p["sha256"],label_sha256=c["label_sha256"],finished=now())
    dump("status.json",res);return int(not res["thresholds_met"])
def selftest():
    rng=np.random.default_rng(42);t=np.sort(rng.uniform(0,360,240));e=np.full(len(t),.015)
    s,m=analyze(np.column_stack([t,15+.15*np.sin(2*np.pi*t/2.718)+rng.normal(0,e),e]));assert s=="SIGNAL" and abs(m["period_days"]/2.718-1)<.01
    s,_=analyze(np.column_stack([t,15+rng.normal(0,e),e]));assert s=="REJECT_SCREEN"
    assert analyze([(1,15,.01),(2,15,.01)])[0]=="INSUFFICIENT"
    assert evaluate([dict(id="x",status="ERROR")],{"x":{"label":0}})["specificity"] is None
    print("4 synthetic/logic tests passed")
if __name__=="__main__":
    cmd=sys.argv[1]
    try:
        if cmd=="test":selftest()
        elif cmd=="prepare":prepare()
        elif cmd=="predict":predict()
        elif cmd=="score":sys.exit(score())
        else:raise ValueError("Invalid command")
    except Exception as e:
        dump("status.json",dict(status="BLOCKED",stage=cmd,error=str(e),discovery="LOCKED",finished=now()));raise
