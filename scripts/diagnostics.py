try:
 from .warmup_analysis import summarize_warmup
except ImportError:
 from warmup_analysis import summarize_warmup

"""Pre-specified, block-aware diagnostics; blocks, not samples, are independent."""
from collections import defaultdict
import hashlib
from datetime import datetime
import itertools, math, random, statistics

MIN_BLOCKS = 8
PERMUTATIONS = 9999

def stable_seed(*parts):
 return int.from_bytes(hashlib.sha256('|'.join(map(str,parts)).encode('utf-8')).digest()[:4], 'big')
RESOURCE_KEYS = (
 "benchmark_cgroup_cpuset_cpu_count", "benchmark_cgroup_cpu_quota_cores",
 "benchmark_cgroup_cpu_usage_seconds", "benchmark_cgroup_cpu_throttled_seconds",
 "benchmark_cgroup_cpu_throttled_periods", "benchmark_cgroup_cpu_pressure_some_seconds",
 "benchmark_cgroup_cpu_pressure_full_seconds", "benchmark_cpu_cores_used",
 "benchmark_cpu_utilization_percent", "benchmark_process_cpu_seconds",
 "benchmark_process_voluntary_context_switches", "benchmark_process_nonvoluntary_context_switches",
 "benchmark_process_minor_page_faults", "benchmark_peak_rss_bytes",
 "benchmark_cgroup_memory_current_delta_bytes", "benchmark_cgroup_memory_high_events",
 "benchmark_cgroup_memory_max_events", "benchmark_cgroup_memory_oom_events",
 "benchmark_cgroup_memory_oom_kill_events", "benchmark_peak_thread_count",
)

def finite(x):
 return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

def tau(x,y):
 c=d=tx=ty=0
 for i in range(len(x)):
  for j in range(i+1,len(x)):
   a=(x[i]>x[j])-(x[i]<x[j]); b=(y[i]>y[j])-(y[i]<y[j])
   if a==0: tx+=1
   if b==0: ty+=1
   if a*b>0: c+=1
   elif a*b<0: d+=1
 den=math.sqrt((c+d+tx)*(c+d+ty))
 return (c-d)/den if den else None

def ranks(a):
 order=sorted(range(len(a)),key=lambda i:a[i]); out=[0.0]*len(a); i=0
 while i<len(a):
  j=i+1
  while j<len(a) and a[order[j]]==a[order[i]]: j+=1
  for k in order[i:j]: out[k]=(i+1+j)/2
  i=j
 return out

def rho(x,y):
 a,b=ranks(x),ranks(y); ma,mb=statistics.mean(a),statistics.mean(b)
 den=math.sqrt(sum((v-ma)**2 for v in a)*sum((v-mb)**2 for v in b))
 return sum((v-ma)*(w-mb) for v,w in zip(a,b))/den if den else None

def perm_p(obs, vals, fn, seed, n=PERMUTATIONS):
 if obs is None or len(vals)<2: return None
 if math.factorial(len(vals))<=40320:
  ps=set(itertools.permutations(vals))
  return sum(fn(list(v)) is not None and abs(fn(list(v)))>=abs(obs)-1e-12 for v in ps)/len(ps)
 rng=random.Random(seed); extreme=0
 for _ in range(n):
  v=list(vals); rng.shuffle(v); z=fn(v)
  extreme += z is not None and abs(z)>=abs(obs)-1e-12
 return (extreme+1)/(n+1)

def bh(tests):
 order=sorted([(i,t["p_value"]) for i,t in enumerate(tests) if finite(t.get("p_value"))],key=lambda z:z[1])
 q=[None]*len(tests); last=1.0; m=len(order)
 for rank in range(m-1,-1,-1):
  i,p=order[rank]; last=min(last,p*m/(rank+1)); q[i]=min(1.0,last)
 return q

def slope(x,y):
 vals=[(y[j]-y[i])/(x[j]-x[i]) for i in range(len(x)) for j in range(i+1,len(x)) if x[j]!=x[i]]
 return statistics.median(vals) if vals else None

def bootstrap_ci(x,y,seed,n=1200):
 if len(x)<4: return None
 rng=random.Random(seed); vals=[]
 for _ in range(n):
  ix=[rng.randrange(len(x)) for _ in x]; z=slope([x[i] for i in ix],[y[i] for i in ix])
  if finite(z): vals.append(z)
 if len(vals)<n*.8: return None
 vals.sort(); return [vals[int(.025*(len(vals)-1))],vals[int(.975*(len(vals)-1))]]

def primary_metric(scenario, rows):
 keys={k for r in rows for k,v in (r.get("metrics") or {}).items() if finite(v)}
 chunk=any(x in scenario.lower() for x in ("chunk","c2me","worldgen"))
 pref=(("chunks_completed_per_second","chunk_generation_chunks_per_second","newly_persisted_chunks_per_wall_second")
       if chunk else ()) + ("average_mspt","mspt","synthetic_ticks_per_wall_second","benchmark_wall_seconds")
 for k in pref:
  if k in keys:
   note=("persistence-rate proxy, not direct generation throughput" if k=="newly_persisted_chunks_per_wall_second" else
         "synthetic ticks per wall second, not direct physical-work count" if k=="synthetic_ticks_per_wall_second" else
         "duration; lower is better" if k=="benchmark_wall_seconds" else None)
   return k,note
 return None,"No predeclared primary metric found; inferential tests suppressed."

def log_cost(metric,v):
 if not finite(v) or v<=0: return None
 return math.log(v) if metric in ("average_mspt","mspt","benchmark_wall_seconds") else -math.log(v)

def work_equivalence(rows):
 counts={"equivalent":0,"failed":0,"unverified":0}; grouped=defaultdict(list)
 for r in rows:
  checks=r.get("work_checks"); params=r.get("workload_parameters")
  if not isinstance(checks,list) or not checks or not isinstance(params,dict):
   status="unverified"; signature=None
  else:
   ok=all(isinstance(c,dict) and c.get("passed") is True and c.get("actual")==c.get("expected") for c in checks)
   status="equivalent" if ok else "failed"
   signature=(str(params),str(sorted((c.get("metric"),c.get("expected"),c.get("actual")) for c in checks))) if ok else None
  counts[status]+=1
  if r.get("block") is not None: grouped[r["block"]].append((signature,status))
 blocks=[]
 for b, entries in sorted(grouped.items(),key=lambda z:str(z[0])):
  complete=bool(entries) and all(v=="equivalent" for _,v in entries)
  blocks.append({"block":b,"runs":len(entries),"all_checks_pass":complete,
                 "same_declared_work_across_arms":complete and len({s for s,v in entries})==1})
 return {"run_check_counts":counts,"blocks":blocks,
         "all_complete_blocks_equivalent":all(b["all_checks_pass"] and b["same_declared_work_across_arms"] for b in blocks) if blocks else None,
         "interpretation":"Only adapter-declared checks are verified; they do not prove uninstrumented physical work such as redstone pulses or AI decisions."}

def chi_square_sf(q,df):
 if q is None or q<0 or df<1: return None
 # Wilson-Hilferty normal approximation to the chi-square survival function.
 z=((q/df)**(1/3)-(1-2/(9*df)))/math.sqrt(2/(9*df))
 return .5*math.erfc(z/math.sqrt(2))

def acf(y,lag):
 m=statistics.mean(y); den=sum((v-m)**2 for v in y)
 return sum((y[i]-m)*(y[i-lag]-m) for i in range(lag,len(y)))/den if den else 0.0

def diagnose(rows, host_info=None):
 valid=[r for r in rows if r.get("valid",True) is True and isinstance(r.get("metrics"),dict)]
 result={"method":"Randomized block is the independent unit; ticks, repeated samples and JFR events are not independent observations.",
         "minimum_inferential_blocks":MIN_BLOCKS,
         "fdr":"BH q-values are shown within workload and across the full campaign for each predeclared diagnostic family; campaign-wide q is the primary multiplicity control.",
         "host_fingerprint":host_info or {},"workloads":{}}
 global_families=defaultdict(list)
 for scenario in sorted({str(r.get("scenario_id") or "unspecified") for r in rows}):
  all_rs=[r for r in rows if str(r.get("scenario_id") or "unspecified")==scenario]
  rs=[r for r in valid if str(r.get("scenario_id") or "unspecified")==scenario]
  metric,note=primary_metric(scenario,rs)
  cfg=defaultdict(dict); positions=defaultdict(list); resources=defaultdict(lambda:defaultdict(list)); timestamps=defaultdict(list)
  for r in rs:
   b=r.get("block")
   if b is None: continue
   c=str(r.get("config_id") or "unknown"); m=r.get("metrics") or {}; v=log_cost(metric,m.get(metric)) if metric else None
   if v is not None: cfg[c][b]=v
   if v is not None and finite(r.get("position_in_block")): positions[b].append((int(r["position_in_block"]),c,v))
   stamp=r.get("started_at")
   if isinstance(stamp,str):
    try: timestamps[b].append(datetime.fromisoformat(stamp.replace("Z","+00:00")).timestamp())
    except ValueError: pass
   for k in RESOURCE_KEYS:
    if finite(m.get(k)): resources[b][k].append(float(m[k]))
  centers={c:statistics.median(v.values()) for c,v in cfg.items() if v}
  residual=defaultdict(list)
  for c,bs in cfg.items():
   for b,v in bs.items(): residual[b].append(v-centers[c])
  all_blocks=sorted(residual,key=lambda b:(float(b) if str(b).replace(".","",1).isdigit() else str(b)))
  expected_configs={str(r.get("config_id") or "unknown") for r in all_rs}
  blocks=[b for b in all_blocks if len(residual[b])==len(expected_configs)]
  incomplete_blocks_excluded=len(all_blocks)-len(blocks)
  complete_set=set(blocks)
  y=[statistics.mean(residual[b]) for b in blocks]; x=list(range(1,len(y)+1)); enough=len(blocks)>=MIN_BLOCKS
  trend={"blocks":len(blocks),"status":"tested" if enough else f"descriptive only; require at least {MIN_BLOCKS} blocks",
         "kendall_tau_b":tau(x,y),"theil_sen_log_cost_per_block":slope(x,y),
         "percent_cost_change_per_block":100*(math.exp(slope(x,y))-1) if slope(x,y) is not None and abs(slope(x,y))<20 else None,
         "bootstrap_95_ci_log_slope":bootstrap_ci(x,y,stable_seed(scenario,"block"))}
  if enough: trend["p_value"]=perm_p(trend["kendall_tau_b"],y,lambda v:tau(x,v),stable_seed(scenario,"trend"))
  timed=[b for b in blocks if timestamps.get(b)]
  et=[statistics.mean(timestamps[b]) for b in timed]
  em=[(v-min(et))/60 for v in et] if et else []
  ey=[statistics.mean(residual[b]) for b in timed]
  ts=slope(em,ey) if len(em)>=3 else None
  trend["elapsed_time_slope"]={"blocks_with_timestamps":len(em),"elapsed_minutes":em,
    "theil_sen_log_cost_per_hour":ts*60 if ts is not None else None,
    "percent_cost_change_per_hour":100*(math.exp(ts*60)-1) if ts is not None and abs(ts*60)<20 else None,
    "bootstrap_95_ci_log_cost_per_hour":[60*z for z in bootstrap_ci(em,ey,stable_seed(scenario,"time"))] if len(em)>=4 else None}
  cfg_tests=[]
  for c,bs in sorted(cfg.items()):
   pairs=sorted(((b,v) for b,v in bs.items() if b in complete_set),key=lambda z:str(z[0])); xx=list(range(1,len(pairs)+1)); yy=[z[1] for z in pairs]
   t={"configuration":c,"blocks":len(yy),"kendall_tau_b":tau(xx,yy),"status":"tested" if len(yy)>=MIN_BLOCKS else "insufficient blocks"}
   if len(yy)>=MIN_BLOCKS: t["p_value"]=perm_p(t["kendall_tau_b"],yy,lambda v:tau(xx,v),stable_seed(scenario,c))
   cfg_tests.append(t)
  pos=[]
  for b,entries in positions.items():
   if b in complete_set and len(entries)>=3:
    entries=sorted(entries); vals=[v-centers.get(c,0) for _,c,v in entries]
    pos.append(([p for p,_,_ in entries],vals,rho([p for p,_,_ in entries],vals)))
  pos_obs=statistics.mean(z[2] for z in pos) if pos else None
  pt={"blocks":len(pos),"mean_within_block_spearman_rho":pos_obs,
      "status":"tested" if len(pos)>=MIN_BLOCKS else f"descriptive only; require at least {MIN_BLOCKS} blocks"}
  if len(pos)>=MIN_BLOCKS:
   rng=random.Random(stable_seed(scenario,"position")); extreme=0
   for _ in range(PERMUTATIONS):
    vals=[]
    for px,vy,_ in pos:
     p=px[:]; rng.shuffle(p); q=rho(p,vy)
     if q is not None: vals.append(q)
    extreme += bool(vals) and abs(statistics.mean(vals))>=abs(pos_obs)-1e-12
   pt["p_value"]=(extreme+1)/(PERMUTATIONS+1)
  av=[acf(y,l) for l in range(1,min(3,len(y)-1)+1)] if len(y)>=4 else []
  at={"blocks":len(y),"acf_lags_1_to_3":av,
      "status":"tested" if len(y)>=MIN_BLOCKS else f"descriptive only; require at least {MIN_BLOCKS} blocks"}
  if len(y)>=MIN_BLOCKS and av:
   q=len(y)*(len(y)+2)*sum(v*v/(len(y)-l) for l,v in enumerate(av,1))
   at.update({"ljung_box_q":q,"degrees_of_freedom":len(av),"p_value":chi_square_sf(q,len(av))})
  summary={}; resource_trends=[]; associations=[]
  for k in RESOURCE_KEYS:
   vals=[float((r.get("metrics") or {})[k]) for r in rs if finite((r.get("metrics") or {}).get(k))]
   if not vals: continue
   summary[k]={"n_runs":len(vals),"min":min(vals),"median":statistics.median(vals),"max":max(vals),
               "nonzero_runs":sum(v!=0 for v in vals),"distinct_values":len(set(vals))}
   pairs=[(b,statistics.mean(resources[b][k])) for b in blocks if resources[b].get(k)]
   if len(pairs)>=MIN_BLOCKS:
    xx=list(range(1,len(pairs)+1)); yy=[z[1] for z in pairs]; t=tau(xx,yy)
    resource_trends.append({"metric":k,"blocks":len(yy),"kendall_tau_b":t,
        "p_value":perm_p(t,yy,lambda v:tau(xx,v),stable_seed(scenario,k,"resource"))})
   pairs=[(statistics.mean(residual[b]),statistics.mean(resources[b][k])) for b in blocks if residual.get(b) and resources[b].get(k)]
   if len(pairs)>=MIN_BLOCKS:
    xx=[z[0] for z in pairs]; yy=[z[1] for z in pairs]; t=tau(xx,yy)
    associations.append({"resource_metric":k,"blocks":len(yy),"kendall_tau_b":t,
        "p_value":perm_p(t,yy,lambda v:tau(xx,v),stable_seed(scenario,k,"assoc"))})
  families={"block_order":[trend] if "p_value" in trend else [],
   "configuration_trends":[t for t in cfg_tests if "p_value" in t],
   "block_position":[pt] if "p_value" in pt else [],
   "autocorrelation":[at] if "p_value" in at else [],
   "host_resource_trends":resource_trends,"resource_performance_associations":associations}
  for family,tests in families.items():
   for t,q in zip(tests,bh(tests)): t["q_value_bh_within_workload_family"]=q
   global_families[family].extend(tests)
  result["workloads"][scenario]={"primary_metric":metric,"primary_metric_note":note,
   "complete_blocks_used":len(blocks),"incomplete_blocks_excluded":incomplete_blocks_excluded,
   "work_equivalence":work_equivalence(all_rs),"warmup":summarize_warmup(all_rs),
   "block_order_drift":trend,"configuration_trends":cfg_tests,
   "block_position_effect":pt,"autocorrelation":at,"host_resource_summary":summary,
   "host_resource_trends":resource_trends,"resource_performance_associations":associations,
   "false_discovery_families":{k:len(v) for k,v in families.items()},
   "caveats":["Resource correlations are exploratory and non-causal.","BH q-values are also corrected campaign-wide within each diagnostic family; no correction covers future unplanned analyses.",
              "Missing physical-work counters remain unverified; command acknowledgements are not proof of game-level effects."]}
 for family,tests in global_families.items():
  for t,q in zip(tests,bh(tests)): t["q_value_bh_across_campaign_family"]=q
 result["fdr_family_test_counts"]={k:len(v) for k,v in global_families.items()}
 return result
