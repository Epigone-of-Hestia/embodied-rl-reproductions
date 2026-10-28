import fs from 'node:fs/promises';
import path from 'node:path';
import {PresentationFile,FileBlob} from '@oai/artifact-tool';
const root=String.raw`D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\会议与计划\20261029_MPM组会实测汇报`;
const p=await PresentationFile.importPptx(await FileBlob.load(path.join(root,'交付','PhysGaussian_P2G_组会汇报_20261029.pptx')));
const out=path.join(root,'.build','final_previews');await fs.mkdir(out,{recursive:true});
for(let i=0;i<p.slides.items.length;i++){
 const png=await p.export({slide:p.slides.items[i],format:'png',scale:2});
 await fs.writeFile(path.join(out,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
 console.log('FINAL_RENDER',i+1);
}
const result=await p.inspect({kind:'slide,chart,table',maxChars:60000});await fs.writeFile(path.join(root,'.build','final_inspection.ndjson'),result.ndjson);
