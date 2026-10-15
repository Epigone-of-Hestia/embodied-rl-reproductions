"""Static scientific figures from exported, verified measurements."""
import argparse
import json
from pathlib import Path
import statistics


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);a=p.parse_args()
    summary=json.loads((a.evidence/'summary.json').read_text())
    prior=next(a.evidence.glob('raw/*/first_two_analysis.json'))
    first=json.loads(prior.read_text())
    out=a.evidence/'figures';out.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(1,2,figsize=(11,4),constrained_layout=True)
    overhead=first['overhead']
    for mode,color in [('bare','#777777'),('full','#2563eb')]:
        fit=overhead['external_process_fits'][mode]
        for n,data in fit['frame_count_external_s'].items():
            axes[0].scatter([int(n)]*5,data['values'],color=color,alpha=.6,s=20)
        x=np.array([25,65,125]);axes[0].plot(x,fit['intercept_s']+fit['slope_ms_per_frame']*x/1000,color=color,label=mode)
    axes[0].set(xlabel='Frames per fresh process',ylabel='External process wall time (s)',title='Official statements vs full wrapper')
    axes[0].legend()
    pairs=overhead['safe_frame_pairs']
    values=[r['full_ms']-r['minimal_ms'] for r in pairs]
    axes[1].axhline(0,color='#777777',lw=1)
    axes[1].scatter(range(1,6),values,s=45,color='#2563eb')
    axes[1].set(xlabel='Independent paired repeat',ylabel='Full minus minimal frame window (ms)',title='Same safe synchronization and snapshots',xticks=range(1,6))
    fig.savefig(out/'overhead.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(13,4),constrained_layout=True)
    colors={'within_original':'#64748b','within_diagnostics-off':'#0d9488','cross':'#dc2626'}
    times=[s['physical_time_s'] for s in first['quality']['snapshots']]
    for ax,key,metric in [(axes[0],'particle_stress','relative_l2'),(axes[1],'particle_C','relative_l2'),(axes[2],'image','psnr_db')]:
        for group,color in colors.items():
            data=[s['aggregate'][group][key][metric] for s in first['quality']['snapshots']]
            median=[d['median'] if d['median'] is not None else np.nan for d in data]
            low=[d['min'] if d['min'] is not None else np.nan for d in data]
            high=[d['max'] if d['max'] is not None else np.nan for d in data]
            factor=100 if metric=='relative_l2' else 1
            ax.plot(times,np.array(median)*factor,'o-',color=color,label=group)
            ax.fill_between(times,np.array(low)*factor,np.array(high)*factor,color=color,alpha=.12)
        ax.set(xlabel='Simulated time (s)',ylabel='Relative L2 (%)' if metric=='relative_l2' else 'Float-image PSNR (dB)',title=key)
        if metric=='psnr_db':ax.axhline(40,ls='--',color='#999999',label='Engineering gate')
    axes[0].legend(fontsize=8)
    fig.savefig(out/'quality.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,4,figsize=(15,4),constrained_layout=True)
    for ax,key,title in [(axes[0],'device_ms','P2G device event interval'),(axes[1],'synchronized_host_ms','Synchronized host call'),(axes[2],'restore_ms','Restore outside timing'),(axes[3],'hash_and_host_copy_ms','Input copy/hash outside timing')]:
        for frame,rows in sorted(summary['micro'].items(),key=lambda kv:int(kv[0])):
            values=[r[key]['median'] for r in rows]
            ax.scatter([int(frame)+1]*len(values),values,s=25,color='#2563eb')
            ax.errorbar([int(frame)+1],[statistics.median(values)],yerr=[[statistics.median(values)-min(values)],[max(values)-statistics.median(values)]],color='#111827',capsize=4)
        ax.set(xlabel='Captured frame (one based)',ylabel='Median latency per process (ms)',title=title,xticks=[1,65,125])
    fig.savefig(out/'micro.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(13,4.5),constrained_layout=True)
    factors=[(['particles25','particles50','baseline'],['25%','50%','100%'],'Particle load'),
             (['grid32','baseline','grid64'],['32^3','50^3','64^3'],'Grid allocation'),
             (['image400','baseline','image1200'],['400^2','800^2','1200^2'],'Raster/output pixels')]
    for ax,(configs,labels,title) in zip(axes,factors):
        bottom=np.zeros(len(configs))
        for group,color in [('MPM + dependency wait','#2563eb'),('Geometry + render submission','#0d9488'),('Image output','#f59e0b'),('Other + residual','#94a3b8')]:
            heights=[]
            for config in configs:
                values=[]
                for run in summary['scaling'].get(config,[]):
                    stages=run['stages_ms']
                    mpm=sum(stages.get(k,0) for k in ['mpm','mpm_dependency_wait'])
                    render=sum(stages.get(k,0) for k in ['derived_state_export','derived_dependency_wait','geometry_transform','sh_colors','rasterizer'])
                    io=sum(stages.get(k,0) for k in ['image_d2h','image_cpu_format','png_write'])
                    mapping={'MPM + dependency wait':mpm,'Geometry + render submission':render,'Image output':io,'Other + residual':run['frame_ms']-mpm-render-io}
                    values.append(mapping[group])
                heights.append(statistics.mean(values) if values else 0)
            ax.bar(labels,heights,bottom=bottom,label=group,color=color);bottom+=heights
        ax.set(title=title,ylabel='Mean safe full-pipeline frame wall time (ms)')
        for i,config in enumerate(configs):
            if not summary['scaling'].get(config):
                label='Failed pilot' if config in summary.get('failed_scaling_branches',{}) else 'Unmeasured'
                ax.text(i,.05,label,ha='center',transform=ax.get_xaxis_transform(),rotation=90)
    handles,labels=axes[-1].get_legend_handles_labels()
    fig.legend(handles,labels,fontsize=9,loc='upper center',bbox_to_anchor=(.5,1.08),ncol=4,frameon=False)
    fig.savefig(out/'scaling.png',dpi=170,bbox_inches='tight');plt.close(fig)
    print('Wrote',len(list(out.glob('*.png'))),'figures',out)


if __name__=='__main__':main()
