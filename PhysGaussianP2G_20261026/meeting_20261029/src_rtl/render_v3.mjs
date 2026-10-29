import fs from 'node:fs/promises';import path from 'node:path';
import {PresentationFile,FileBlob} from '@oai/artifact-tool';
const b=String.raw`D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\会议与计划\20261029_MPM组会实测汇报\.build_rtl`;
const p=await PresentationFile.importPptx(await FileBlob.load(path.join(b,'staged','PhysGaussian_P2G_组会汇报_20261029_RTL更新_v3.pptx')));
await fs.mkdir(path.join(b,'final_previews'),{recursive:true});
for(let i=0;i<p.slides.items.length;i++){
 await fs.writeFile(path.join(b,'final_previews',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await(await p.export({slide:p.slides.items[i],format:'png',scale:2})).arrayBuffer()));console.log('FINAL_RENDER',i+1);
}
const scan=await p.inspect({kind:'slide,textbox,table,chart',maxChars:200000});await fs.writeFile(path.join(b,'final_inspection.ndjson'),scan.ndjson);console.log('ROUNDTRIP_COMPLETE');


