from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/'results/RESULTS.json').read_text())
font=FontProperties(fname='C:/Windows/Fonts/msyh.ttc')
plt.rcParams.update({'font.family':font.get_name(),'axes.unicode_minus':False,'font.size':12})
fig,axes=plt.subplots(1,3,figsize=(14,4.7))
groups=[('独立累加压力测试',[15036,4910],'周期数越少越好'),('24粒子P2G计算与排空',[970815,970095],'周期数越少越好'),('布局布线后的逻辑单元LE',[d['builds']['serial']['logic_elements'],d['builds']['parallel']['logic_elements']],'资源成本')]
for ax,(title,values,sub) in zip(axes,groups):
    norm=[v/values[0]*100 for v in values]
    bars=ax.bar([0,1],norm,color=['#287e8e','#e69b40'],width=.58)
    ax.set_xticks([0,1],['1个累加器','4个累加器']);ax.set_ylim(0,145)
    ax.set_ylabel('相对1累加器的比例（%）');ax.set_title(title+'\n'+sub,pad=14)
    ax.axhline(100,color='#777777',lw=.8,ls='--');ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    ax.spines[['right','top']].set_visible(False)
    for bar,v,n in zip(bars,values,norm):ax.text(bar.get_x()+bar.get_width()/2,n+3,f'{v:,}\n{n:.2f}%',ha='center',va='bottom',fontsize=11)
fig.suptitle('同一频率下的周期对照：局部快了，整条链仍受上游限制',fontsize=17,y=.99)
fig.text(.5,.015,'周期来自RTL仿真；LE来自Quartus Fitter。这里没有GPU加速倍数，也没有外部网格/DDR控制器成本。',ha='center',fontsize=10)
fig.tight_layout(rect=[0,.07,1,.91]);fig.savefig(ROOT/'results/局部与整体收益.png',dpi=160);fig.savefig(ROOT/'results/局部与整体收益.svg');plt.close(fig)
