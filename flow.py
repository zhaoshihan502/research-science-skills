"""Run: python flow.py plan.json run-directory. Reuse a trusted directory to resume."""
import sys,json,hashlib,platform,math
from pathlib import Path
from xml.etree import ElementTree as ET
from html import escape as esc
from analysis_steps import ingest,prepare,summarize

def encode(obj):return json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,b):
    tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_bytes(b);tmp.replace(p)

def graph(s,c):
    gs=s['groups']
    if len(gs)>30:raise ValueError('facet to <=30 groups')
    labels=[c['measure']+' ('+c['unit']+')',*gs]
    if any(sum(2 if ord(i)>127 else 1 for i in l)>n or not l.isprintable() for l,n in zip(labels,[55]+[24]*len(gs))):
        raise ValueError('shorten labels and supply a legend')
    h=108+42*len(gs)
    root=ET.Element('svg',xmlns='http://www.w3.org/2000/svg',viewBox=f'0 0 900 {h}',width='180mm',height=f'{h/5}mm')
    def add(tag,**kw):return ET.SubElement(root,tag,{k.replace('_','-'):str(v) for k,v in kw.items()})
    def label(x,y,t,anchor='start'):
        add('text',x=x,y=y,font_size=15,font_family='sans-serif',fill='#173752',text_anchor=anchor).text=t
    add('rect',width=900,height=h,fill='white')
    label(16,24,labels[0]);label(876,24,'IQR  |  median','end')
    lo=min(z['min'] for z in gs.values());hi=max(z['max'] for z in gs.values())
    pad=(hi-lo)*.05 or max(1,abs(lo)*.05)
    lo-=pad;hi+=pad
    def X(v):return 300+560*(v-lo)/(hi-lo)
    ticks=[lo+(hi-lo)*i/4 for i in range(5)]
    if len(set(f'{t:.5g}' for t in ticks))<5:raise ValueError('rescale with documented offset')
    for t in ticks:
        x=X(t)
        add('line',x1=x,x2=x,y1=42,y2=h-42,stroke='#dae3e7')
        label(x,h-16,f'{t:.5g}','middle')
    for i,(g,z) in enumerate(gs.items()):
        y=62+i*42
        label(16,y+5,g);label(285,y+5,'n='+str(z['n']),'end')
        add('line',id='q'+str(i),x1=X(z['q1']),x2=X(z['q3']),y1=y,y2=y,stroke='#167777',stroke_width=6)
        add('circle',id='m'+str(i),cx=X(z['median']),cy=y,r=6,fill='#132941',stroke='white')
    return ET.tostring(root,encoding='utf-8'),lo,hi

def report(s,c,clean):
    lines=['# '+esc(c['measure'])+' ('+esc(c['unit'])+')',esc(c['basis']),
        'Record flow: '+str(clean['flow']), 'Flags (may overlap): '+str(clean['flags']),
        '![Median and interquartile range](figure.svg)',
        'Dots show group medians. Segments span Q1 to Q3, not confidence intervals. Linear axis. Small groups need caution.']
    for g,z in s['groups'].items():
        lines.append(f"**{esc(g)}** n={z['n']}, median {z['median']:.6g} [{z['q1']:.6g}, {z['q3']:.6g}], mean {z['mean']:.6g}, sample SD {z['sd']}.")
        if z['flagged_retained']:lines.append(f"IQR flags retained: {z['flagged_retained']}. Sensitivity mean without flags {z['mean_without_flags']:.6g}.")
    if s['test']:
        lines.extend([s['test']['method'],esc(c['assumptions'])])
        for z in s['test']['comparisons']:
            lines.append(f"{esc(z['first'])} minus {esc(z['second'])}: {z['difference']:.6g}, CI {z['family_ci']}, t={z['t']:.6g}, df={z['df']:.6g}, p={z['p']:.6g}, Holm p={z['holm_p']:.6g}.")
    else:lines.append('Descriptive only. Independence and distributional assumptions not established.')
    lines.append('No causal inference. See raw.json, clean.json, stats.json and plan.json for source records and rules.')
    return '\n\n'.join(lines).encode()

def verify(s,clean,img,l,u):
    nodes={e.get('id'):e for e in ET.fromstring(img).iter() if e.get('id')}
    included={r['record']:r for r in clean['rows'] if not r['reason']}
    ids=[]
    for i,(g,z) in enumerate(s['groups'].items()):
        ids.extend(z['records'])
        v=sorted(included[j]['value'] for j in z['records'])
        if any(included[j]['group']!=g for j in z['records']) or len(v)!=z['n'] or not math.isclose(math.fsum(v)/len(v),z['mean'],abs_tol=1e-12):raise ValueError('summary mismatch')
        for k,q,node,key in [('q1',.25,'q','x1'),('median',.5,'m','cx'),('q3',.75,'q','x2')]:
            p=q*(len(v)-1);j=int(p)
            val=v[j]+(p-j)*(v[math.ceil(p)]-v[j])
            x=float(nodes[node+str(i)].get(key))
            if not math.isclose(val,z[k],abs_tol=1e-10) or abs((x-300)/560-(val-l)/(u-l))>1e-8:raise ValueError('SVG mismatch')
    if sorted(ids)!=sorted(included) or sum(clean['flow'].values())!=len(clean['rows']):raise ValueError('coverage mismatch')

def run(plan,d):
    if d.resolve() in plan.resolve().parents:raise ValueError('keep plan outside output')
    if d.exists() and any(d.iterdir()) and not (d/'status.json').is_file():raise ValueError('choose dedicated run directory')
    d.mkdir(parents=True,exist_ok=True)
    log=[];stage='plan'
    def status(state,error=None):
        write(d/'status.json',encode(dict(state=state,stage=stage,error=error,log=log,python=platform.python_version())))
    status('running')
    try:
        c=json.loads(plan.read_text(encoding='utf-8-sig'))
        root=plan.parent
        if not c.get('case_id') or not c.get('measure'):raise ValueError('case_id and measure required')
        for src in [c]+([c['mirror']] if 'mirror' in c else []):
            if d.resolve() in (root/src['file']).resolve().parents:raise ValueError('input within output')
        write(d/'plan.json',encode(c))
        code={}
        for f in ['analysis_steps.py','flow.py']:
            b=Path(__file__).with_name(f).read_bytes();code[f]=sha(b);write(d/f,b)
        sources={'primary':c}
        if 'mirror' in c:sources['mirror']=c['mirror']
        stage='fingerprint'
        def fingerprints():return {k:sha((root/v['file']).read_bytes()) for k,v in sources.items()}
        hashes=fingerprints()
        env=[platform.python_version(),code]
        def step(name,key,fn):
            nonlocal stage
            stage=name;status('running')
            p=d/(name+'.json');meta=d/(name+'.cache')
            h=sha(encode([env,key]))
            reuse=p.exists() and meta.exists() and meta.read_bytes()==encode([h,sha(p.read_bytes())])
            if not reuse:
                b=encode(fn());write(p,b);write(meta,encode([h,sha(b)]))
            log.append(dict(step=name,reused=reuse,sha256=sha(p.read_bytes())))
            return json.loads(p.read_bytes())
        raw=step('raw',[hashes,[{k:v.get(k) for k in ('file','table','delimiter')} for v in sources.values()]],
                 lambda:{k:ingest(root,v) for k,v in sources.items()})
        if hashes!=fingerprints():raise ValueError('source changed during read')
        clean=step('clean',[log[-1]['sha256'],{k:v for k,v in c.items() if k not in ('levels','measure','method','independent','assumptions')}],lambda:prepare(raw,c))
        stage='statistics'
        version=None
        if c.get('method')=='welch':
            import scipy,numpy
            version=[scipy.__version__,numpy.__version__]
        s=step('stats',[log[-1]['sha256'],version,{k:c.get(k) for k in ('method','levels','independent','assumptions')}],lambda:summarize(clean,c))
        stage='render'
        img,l,u=graph(s,c)
        verify(s,clean,img,l,u)
        write(d/'figure.svg',img);write(d/'report.md',report(s,c,clean))
        stage='verify'
        verify(s,clean,(d/'figure.svg').read_bytes(),l,u)
        if (d/'report.md').read_bytes()!=report(s,c,clean):raise ValueError('report differs')
        files={f:sha((d/f).read_bytes()) for f in ['plan.json','figure.svg','report.md','raw.json','clean.json','stats.json',*code]}
        write(d/'manifest.json',encode(dict(case_id=c['case_id'],sources=hashes,files=files,axis=[l,u],versions=version)))
        status('verified')
        return s
    except Exception as exc:
        status('failed',str(exc));raise
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
