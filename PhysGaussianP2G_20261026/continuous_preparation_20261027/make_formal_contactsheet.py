"""Actual saved render tensors only: all four formal variants, frames 1/65/125."""
from pathlib import Path
import argparse,json,hashlib
import numpy as np
from PIL import Image,ImageDraw

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 folder=a.root/'numerical-repair-20261027/formal-v1'
 if json.loads((folder/'status.json').read_text())['status']!='COMPLETED_FORMAL_FOLLOWUP':raise RuntimeError('formal work incomplete')
 global_folder=a.root/'numerical-repair-20261027/global-precision-v2'
 if json.loads((global_folder/'status.json').read_text())['status']!='COMPLETED_GLOBAL_PRECISION_FOLLOWUP':raise RuntimeError('global work incomplete')
 a.output.mkdir(parents=True,exist_ok=False);canvas=Image.new('RGB',(1100,1370),'white');draw=ImageDraw.Draw(canvas);records=[]
 names=[('B0','Original Warp'),('DIRECT','Direct scheduling'),('MATCHED','Matched grouping'),('GLOBAL64','FP64 global grid')]
 for col,frame in enumerate([0,64,124]):draw.text((160+col*320,12),f'Frame {frame+1}',fill='black')
 for row,(name,label) in enumerate(names):
  draw.text((10,52+row*332),label,fill='black')
  source_folder=global_folder if name=='GLOBAL64' else folder
  result=json.loads((source_folder/f'quality_{name}_00/result.json').read_text())
  for col,frame in enumerate([0,64,124]):
   stem=f'frame_{frame:04}';path=source_folder/f'quality_{name}_00'/(stem+'.npz')
   with np.load(path,allow_pickle=False) as z:image=z['image']
   if image.ndim!=3:raise RuntimeError('unexpected image shape')
   if image.shape[0]==3:image=np.moveaxis(image,0,-1)
   if image.shape[-1]!=3 or not np.isfinite(image).all():raise RuntimeError('invalid rendered image')
   tile=Image.fromarray(np.uint8(np.clip(image,0,1)*255)).resize((320,320),Image.Resampling.LANCZOS)
   canvas.paste(tile,(120+col*320,35+row*332))
   records.append(dict(variant=name,frame_one_based=frame+1,path=str(path.relative_to(a.root)),
    runtime_snapshot_sha256=result['snapshots'][stem]['file_sha256'],operation='display quantization to uint8, resize and contact-sheet labels only'))
 dest=a.output/'actual_frames_contactsheet.png';canvas.save(dest)
 (a.output/'contactsheet_sources.json').write_text(json.dumps(dict(status='COMPLETED_ACTUAL_RENDER_CONTACTSHEET',sources=records,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()),indent=2))
 print('ACTUAL_RENDER_CONTACTSHEET_COMPLETE',flush=True)

if __name__=='__main__':main()
