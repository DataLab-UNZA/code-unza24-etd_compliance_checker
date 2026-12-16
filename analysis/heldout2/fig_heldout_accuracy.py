import math, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
def w(k,n,z=1.96):
    p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return 100*p,100*(c-h),100*(c+h)
rows=[("Development set\n(8 theses, v0.8.4; tuned on it)",(423,424),(343,344)),
      ("First held-out set\n(8 theses, v0.8.3, reviewed labels)",(383,424),(313,344)),
      ("Second held-out set\n(8 theses, v0.8.4, frozen labels)",(366,424),(302,344)),
      ("Second held-out set\n(8 theses, v0.8.4, reviewed labels)",(374,424),(311,344))]
C={"Feb 2024 regulations":"#257de0","Mar 2015 regulations":"#f47230"}
fig,ax=plt.subplots(figsize=(8,4.2),dpi=200)
for i,(lab,a,b) in enumerate(rows):
    for j,(name,(k,n)) in enumerate(zip(C,(a,b))):
        y=len(rows)-1-i+(0.13 if j==0 else -0.13)
        p,lo,hi=w(k,n)
        ax.plot([lo,hi],[y,y],color=C[name],lw=2,solid_capstyle="round")
        ax.plot(p,y,"o",ms=7,color=C[name],mec="white",mew=1.5,label=name if i==0 else None)
        ax.text(hi+0.4,y,f"{p:.1f}%",va="center",fontsize=8,color="#333333")
ax.set_yticks(range(len(rows)));ax.set_yticklabels([r[0] for r in rows][::-1],fontsize=8)
ax.set_xlim(80,102);ax.set_xlabel("Agreement with the labels (%), 95% Wilson interval",fontsize=8)
ax.tick_params(axis="x",labelsize=8,colors="#555555");ax.grid(axis="x",color="#e6e6e6",lw=0.8);ax.set_axisbelow(True)
for s in ("top","right","left"): ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color("#bbbbbb")
ax.legend(frameon=False,fontsize=8,loc="lower left",ncol=2,bbox_to_anchor=(0,1.0))
plt.tight_layout();plt.savefig("docs/figures/fig-sdd-6-heldout_accuracy.png",facecolor="white")
