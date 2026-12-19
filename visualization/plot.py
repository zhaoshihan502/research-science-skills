"""One figure per plan. Use a fresh output directory."""
import sys, json, math, warnings, shutil, platform
from pathlib import Path
from datetime import date
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.text import Text
import numpy as np
from PIL import Image
from source import load,digest

styles=list(zip(['#165682','#B74A12','#007864','#813978','#725B00','#293240'],'os^DXP',['-','--',':','-.',(0,(5,2,1,2)),(0,(2,2))]))

def draw(plan,dest):
    c=json.loads(plan.read_text(encoding='utf-8-sig'))
    rows,a=load(c,plan.parent)
    mode=c.get('mode','scatter')
    if mode not in ('scatter','trend','interval'): raise ValueError('unsupported mode')
    if c.get('date') and c.get('xlog'): raise ValueError('date axis')
    if mode=='interval' and c.get('ylog'): raise ValueError('review intervals before log scale')
    groups=sorted(set(r['group'] for r in rows))
    if len(groups)>len(styles): raise ValueError('facet groups; do not discard categories')
    w,h=c.get('mm',[170,105]);dpi=int(c.get('dpi',360))
    if min(w,h)<50 or dpi<300: raise ValueError('size or resolution')
    if dest.exists(): raise ValueError('use fresh output path')
    dest.mkdir(parents=True)
    warnings.filterwarnings('error',message='Glyph .*missing.*')
    font=c.get('font','DejaVu Sans')
    fp=fm.findfont(font,fallback_to_default=False)
    mpl.rcParams.update({'font.family':font,'font.size':9,'pdf.fonttype':42,'svg.fonttype':'path',
        'svg.hashsalt':'audit','text.parse_math':False,'axes.spines.top':False,'axes.spines.right':False,
        'axes.edgecolor':'#647484','axes.labelcolor':'#142B3C','xtick.color':'#304655','ytick.color':'#304655'})
    fig,ax=plt.subplots(figsize=(w/25.4,h/25.4),dpi=150,layout='constrained')
    ax.set_title(c['title'],loc='left',pad=10,fontsize=11,weight='bold')
    ax.set(xlabel=c['xlabel'],ylabel=c['ylabel'])
    ax.grid(axis='y',lw=.55,color='#D7DFE6');ax.set_axisbelow(True)
    ax.margins(.06,.1)
    for k in 'xy':
        if c.get(k+'log'): getattr(ax,'set_'+k+'scale')('log')
    marks=[]; counts={}; issues=[]
    for idx,g in enumerate(groups):
        part=sorted((r for r in rows if r['group']==g),key=lambda r:r['x'])
        color,marker,ls=styles[idx]
        counts[g]=len(part)
        xs=[r['x'] for r in part];ys=[r['y'] for r in part]
        spec=dict(color=color,marker=marker,label=g)
        if len(part)<3: issues.append('small group '+g)
        if mode=='interval':
            from statistics import mean,stdev
            from scipy.stats import t
            if not c.get('independent_replicates'): raise ValueError('confirm independent replicates')
            bins={}
            for r in part: bins.setdefault(r['x'],[]).append(r)
            for j,(x,block) in enumerate(bins.items()):
                v=[r['y'] for r in block];n=len(v)
                if n<2: raise ValueError('CI needs replication')
                mid=mean(v);delta=float(t.ppf(.975,n-1))*stdev(v)/math.sqrt(n)
                line,_,bars=ax.errorbar(x,mid,yerr=delta,fmt=marker,color=color,capsize=3,
                                         label=g if j==0 else '_nolegend_',ms=5)
                np.testing.assert_allclose(bars[0].get_segments()[0],[[x,mid-delta],[x,mid+delta]])
                marks.append(dict(group=g,x=x,y=mid,lo=mid-delta,hi=mid+delta,n=n,records=[r['record'] for r in block]))
            continue
        if mode=='trend':
            if len(set(xs))!=len(xs) or len(xs)<2 or a['rejected'] or not c.get('connect_basis'):
                raise ValueError('check ties, missing visits and connection basis')
            art,=ax.plot(xs,ys,ls=ls,lw=1.25,ms=4,**spec)
            actual=art.get_xydata()
        else:
            art=ax.scatter(xs,ys,s=16 if len(rows)<350 else 9,alpha=.72,linewidths=.35,edgecolors='white',**spec)
            actual=art.get_offsets()
        np.testing.assert_array_equal(actual,np.column_stack([xs,ys]))
        for r in part: marks.append(dict(group=g,x=r['x'],y=r['y'],records=[r['record']]))
    if c.get('date'):
        import matplotlib.ticker as mt
        ax.xaxis.set_major_locator(mt.MaxNLocator(4,integer=True))
        ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda x,pos:date.fromordinal(round(x)).isoformat() if 1<=x<=3652059 else ''))
        ax.tick_params(axis='x',rotation=30)
    if c.get('group'): ax.legend(title=c['group'],loc='upper left',bbox_to_anchor=(1,1),frameon=False,fontsize=8)
    fig.canvas.draw()
    renderer=fig.canvas.get_renderer()
    for obj in fig.findobj(Text):
        if obj.get_visible() and obj.get_text():
            box=obj.get_window_extent(renderer)
            if box.width and (box.x0<0 or box.y0<0 or box.x1>fig.bbox.width or box.y1>fig.bbox.height):
                raise ValueError('clipped '+obj.get_text())
    for ticks in (ax.get_xticklabels(),ax.get_yticklabels()):
        boxes=[s.get_window_extent(renderer) for s in ticks if s.get_visible()]
        if any(b.overlaps(q) for i,b in enumerate(boxes) for q in boxes[:i]): raise ValueError('tick collision: enlarge mm')
    for mark in marks:
        for y in [mark.get('lo',mark['y']),mark.get('hi',mark['y'])]:
            if not ax.bbox.contains(*ax.transData.transform((mark['x'],y))): raise ValueError('mark clipped')
    if sorted(i for m in marks for i in m['records'])!=list(r['record'] for r in rows): raise ValueError('record coverage')
    for ext in ['png','pdf','svg']: fig.savefig(dest/('figure.'+ext),dpi=dpi)
    with Image.open(dest/'figure.png') as im:
        if any(abs(px-mm*dpi/25.4)>1 for px,mm in zip(im.size,[w,h])) or min(im.info['dpi'])<299.9: raise ValueError('PNG size')
        im.convert('L').save(dest/'gray.png')
    if b'/FontFile2' not in (dest/'figure.pdf').read_bytes(): issues.append('verify PDF font embedding')
    key={'scatter':'one mark per retained row; overlaps possible','trend':'ordered observations; '+c.get('connect_basis',''),
         'interval':'means and pointwise two-sided 95% Student t CIs by group and x; independent replicates assumed'}[mode]
    axes={k:dict(scale=getattr(ax,'get_'+k+'scale')(),limits=getattr(ax,'get_'+k+'lim')()) for k in 'xy'}
    cap=f"{c['title']}. {c['ylabel']} vs {c['xlabel']}; {key}. Source: {c['file']}, {c.get('table','')}. n={len(rows)}/{a['total']} rows, by series {counts}. Excluded {len(a['rejected'])}; exact repeats retained: {len(a['duplicates_retained'])}. Scales: x {axes['x']['scale']}, y {axes['y']['scale']}. Descriptive, no causal inference."
    (dest/'caption.txt').write_text(cap,encoding='utf8')
    for f in ['plot.py','source.py']: shutil.copyfile(Path(__file__).with_name(f),dest/f)
    audit=dict(case_id=c['case_id'],plan=c,source=a,rows=rows,marks=marks,axes=axes,series=dict(zip(groups,styles)),
               checks='coordinates, coverage, tick overlap, bounds, PNG dimensions',review=issues,
               versions=[platform.python_version(),mpl.__version__,np.__version__],font_sha256=digest(fp),
               files={p.name:digest(p) for p in dest.iterdir() if p.is_file()})
    (dest/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')
    plt.close(fig)
    return audit
if __name__=='__main__': draw(Path(sys.argv[1]),Path(sys.argv[2]))
