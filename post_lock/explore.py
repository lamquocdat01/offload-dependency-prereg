"""Exploratory, after opening: (1) where false alarms come from; (2) paired bootstrap of J for the three rules; (3) sign of dE by power setting; (4) development intervals with 10,000 resamples."""
import sys,json,numpy as np,pandas as pd; from concurrent.futures import ProcessPoolExecutor; from pathlib import Path
sys.path.insert(0,"."); import n03sim as X; from analysis import stats as S, runs as Q; import run_development as RD
O=Path("post_lock"); C=Path(sys.argv[1]) if len(sys.argv)>1 else Path("results/confirmation"); L=list(Q.MB)
def ci(a):
    k,part=a
    if part=="map": d=pd.read_csv("results/development/dev_grid.csv"); g=d[(d.plat==k[0])&(d.mbps==k[1])]; y=f"{k[2]}_{k[3]}"; A=[h[y].to_numpy() for _,h in g.groupby("app")]; lo,hi=S.boot_apps(A,lambda v:float(np.mean([(x>=.05).mean() for x in v])),10000); return dict(zip(("plat","mbps","compare","family"),k),share_lo=lo,share_hi=hi)
if __name__=="__main__":
    conf=json.load(open("convert/apps.json"))["confirmation"]; T=[]
    for a in conf:
        I=X.load(C/f"instances/{a}.json")
        for m in L:
            P=X.platform("3T",m*X.MBPS); q={l:[] for l in ("L0","L1")}; z={l:X.simulate(I,P,l,1.0,"F1",trace=q[l]) for l in q}; p={l:{i:P[1][v] for i,v,_,_ in q[l]} for l in q}
            T.append(dict(app=a,mbps=m,rM=z["L0"][0]/z["L1"][0]-1,ccrE=X.ccr_e(I,m*X.MBPS),local_L0=z["L0"][2],local_L1=z["L1"][2],same_tier=float(np.mean([p["L0"][i]==p["L1"][i] for i in p["L0"]]))))
    T=pd.DataFrame(T); T["positive"]=T.rM>=.05; T["flag"]=T.ccrE>=.0195; T["kind"]=np.select([T.positive&T.flag,T.positive&~T.flag,~T.positive&T.flag],["hit","miss","false alarm"],"correct ignore"); T.to_csv(O/"case_placement.csv",index=False)
    print(T.groupby("kind")[["local_L0","local_L1","same_tier"]].median().round(3)); print(pd.crosstab(T.kind,T.mbps)); print(T[T.kind.isin(["false alarm","miss"])].round(3).to_string())
    D=pd.read_csv(C/"conf_time.csv"); D=D[D.app.isin(conf)&(D.plat=="3T")]; V=lambda c:D.pivot(index="app",columns="mbps",values=c)[L].to_numpy(); y=V("rM_L0_F1")>=.05; F={"ccrE":V("ccrE")>=.0195,"ccrEff":V("ccrEff")>=.0098,"idxM":V("idxM")>=.0562}
    M=np.random.default_rng(5).multinomial(17,[1/17]*17,10000); J={k:(M@(~y&~f).sum(1))/(M@(~y).sum(1))-(M@(y&~f).sum(1))/(M@y.sum(1)) for k,f in F.items()}
    for k in ("ccrEff","idxM"): p,c=S.boot_diff(J["ccrE"],J[k]); print("J ccrE -",k,round(S.rates(y,F["ccrE"])[1]-S.rates(y,F["ccrE"])[0]-S.rates(y,F[k])[1]+S.rates(y,F[k])[0],3),np.round(c,3),round(p,4))
    e=pd.read_csv("results/development/dev_energy_table.csv"); r=pd.DataFrame([x for x in json.load(open(C/"conf_results.json"))["energy"]]); 
    for n,t in (("dev",e),("conf",r)):
        for c in ("dE_L0","dE_L0star"):
            w=t[t["compare"]==c].pivot_table(index=["plat","mbps"],columns="power",values="mean").round(4); w.to_csv(O/f"energy_{n}_{c}.csv"); print(n,c); print(w.to_string())
    ks=[((p,m,c,f),"map") for p in ("3T","2T") for m in L for c in ("rM_L0","rM_L0star") for f in Q.FAMS]
    with ProcessPoolExecutor(7) as ex: N=pd.DataFrame(ex.map(ci,ks))
    old=pd.read_csv("results/development/dev_map.csv"); Z=N.merge(old,on=["plat","mbps","compare","family"],suffixes=("_10k","_2k")); Z.to_csv(O/"dev_map_ci10k.csv",index=False); print("share CI 10k vs 2k max diff",(Z.share_lo_10k-Z.share_lo_2k).abs().max(),(Z.share_hi_10k-Z.share_hi_2k).abs().max())
