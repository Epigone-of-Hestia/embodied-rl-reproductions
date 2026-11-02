import fs from 'node:fs/promises';import path from 'node:path';import {fileURLToPath} from 'node:url';import {PresentationFile,FileBlob} from '@oai/artifact-tool';
const H=path.dirname(fileURLToPath(import.meta.url)),O=path.resolve(H,'../../会议与计划/20261102_MPM双设计/展示文件'),D=path.join(O,'汇报渲染');await fs.mkdir(D,{recursive:true});
const p=await PresentationFile.importPptx(await FileBlob.load(path.join(O,'MPM双设计_组会汇报_20261102.pptx')));
for(let i=0;i<p.slides.items.length;i++){const blob=await p.export({slide:p.slides.items[i],format:'png',scale:1.5});await fs.writeFile(path.join(D,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));console.log('RENDER',i+1);}
console.log('RENDERED_ALL_FINAL_15');
