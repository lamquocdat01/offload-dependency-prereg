"""Independent recount of P1 and P2 from conf_applications.csv, without the repo statistics module. Then two fragility checks (exploratory)."""
import csv, random, math
R=list(csv.DictReader(open("results/confirmation/conf_applications.csv"))); B=(10,50,100,500)
Y={r["app"]:[float(r[f"rM_{b}"])>=.05 for b in B] for r in R}; F={r["app"]:[float(r[f"ccrE_{b}"])>=.0195 for b in B] for r in R}; A=list(Y)
def ms(apps,Y=Y):
    c=[(Y[a][k],F[b][k]) for a,b in apps for k in range(4)]; P=sum(y for y,_ in c); N=len(c)-P; m=sum(y and not f for y,f in c); t=sum((not y) and (not f) for y,f in c); return m,P,t,N
k=sum(v[2] for v in Y.values()); print("P1",k,"/",len(A),"binom",sum(math.comb(17,i)*.1**i*.9**(17-i) for i in range(k,18)))
m,P,t,N=ms([(a,a) for a in A]); J=t/N-m/P; rng=random.Random(7); g=0
for _ in range(20000):
    s=A[:]; rng.shuffle(s); a,b,c,d=ms(list(zip(s,A))); g+= c/d-a/b>=J-1e-12
print("P2 miss",m,P,m/P,"spec",t,N,t/N,"perm p",(g+1)/20001)
print("exploratory: verdict without one application (fails):",[(x,round(q[0]/q[1],3),round(q[2]/q[3],3)) for x in A for q in [ms([(a,a) for a in A if a!=x])] if q[0]/q[1]>.2 or q[2]/q[3]<.5])
print("exploratory: by bandwidth",{b:dict(miss=f"{sum(Y[a][i] and not F[a][i] for a in A)}/{sum(Y[a][i] for a in A)}",spec=f"{sum(not Y[a][i] and not F[a][i] for a in A)}/{sum(not Y[a][i] for a in A)}") for i,b in enumerate(B)})
