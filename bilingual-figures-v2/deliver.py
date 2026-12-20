"""Stage checked PNG and a review draft. Apply any additional requirements of task.md."""
from proof import proof
from labels import *
import shutil

def deliver(case,plan,work,out):
    spec=read(case);cfg=read(plan)
    require(spec['case_id']==cfg['case_id'],'case mismatch')
    contract=spec['output_contract']
    require(set(contract)=={'figure','labels_check'},'adapt to new contract')
    files={k:v['value'] for k,v in contract.items()}
    require(files=={'figure':'figure.png','labels_check':'labels_check.json'},'check output names')
    proof(plan,work)
    audit=read(work/'labels.json')
    for z in audit['labels']:
        z.setdefault('action','replace')
        z['visual_status']='pending'
    out.mkdir(parents=True,exist_ok=True)
    require(not any((out/f).exists() for f in [*files.values(),'result.json']),'stage in empty folder')
    shutil.copyfile(work/'figure.png',out/'figure.png')
    write(out/'labels_check.json',audit)
    write(out/'result.json',dict(case_id=spec['case_id'],**files,status='partial',limitations=['Pending visual verification and task-specific review']))
    require(sha((out/'figure.png').read_bytes())==read(out/'labels_check.json')['png_sha256'],'wrong image')
    print('Staged draft: verify task.md and visually review before finalizing')
if __name__=='__main__':deliver(*map(Path,sys.argv[1:5]))
