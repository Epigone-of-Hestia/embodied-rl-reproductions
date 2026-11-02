from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import subprocess
H=Path(__file__).resolve().parent;O=H.parents[1]/'会议与计划/20261102_MPM双设计/展示文件'
frames=sorted((O/'汇报渲染').glob('slide-*.png'));assert len(frames)==15
c=canvas.Canvas(str(O/'MPM双设计_组会汇报_20261102.pdf'),pagesize=(960,540))
for p in frames:c.drawImage(ImageReader(str(p)),0,0,width=960,height=540);c.showPage()
c.save()
for name in ['MPM双设计_实验与评审报告_20261102','MPM双设计_硬件SPEC_20261102']:
 d=O/(name+'_渲染');d.mkdir(exist_ok=True)
 subprocess.run(['C:/Users/Aroma/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe','-r','120','-png',str(O/(name+'.pdf')),str(d/'page')],check=True,capture_output=True)
print('RENDERED_REPORTS_AND_SLIDES_PDF')
