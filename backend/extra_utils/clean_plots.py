"""Runs one of the matplotlib programs as it is and films it on black, with its name and equations beside it.

    python -m extra_utils.clean_plots NAME OUTPUT      (run it in the folder that holds the programs)

Modelling-Complex-System/ is the GitHub repository; nb/ holds its notebooks, one cell per .py file."""
import warnings; warnings.filterwarnings('ignore')
import sys,re,glob,subprocess,colorsys,types,builtins,os
import numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, matplotlib.animation as A, matplotlib.colors as mc
from matplotlib.lines import Line2D; from matplotlib.text import Text; from matplotlib.patches import Patch
from matplotlib.collections import Collection,LineCollection; from matplotlib.axis import Axis; from matplotlib.spines import Spine
from PIL import Image
from extra_utils import equations as Q
M='Modelling-Complex-System/'; N='nb/'
KUR=r"\dot{\theta}_{i} &= \omega_{i}+\frac{K}{N}\sum_{j=1}^{N}\sin(\theta_{j}-\theta_{i})"; ORD=r"r\,e^{\mathrm{i}\psi} &= \frac{1}{N}\sum_{j=1}^{N}e^{\mathrm{i}\theta_{j}}"
FLY=[r"\dot{\theta}_{i} &= \omega_{i}+\kappa\!\!\sum_{\substack{|\mathbf{r}_{j}-\mathbf{r}_{i}|\le R\\ j\ \text{flashing}}}\!\!\sin(\theta_{j}-\theta_{i})",r"&\quad\text{while } i \text{ is dark}",r"r &= \Bigl|\frac{1}{N}\sum_{j}e^{\mathrm{i}\theta_{j}}\Bigr|"]
CON=[r"\text{Conway: } a' &= \begin{cases}1 & n=3 \text{ or } (a=1,\,n=2)\\ 0 & \text{otherwise}\end{cases}",r"n &= \text{live neighbours}"]
def sq(*r): return [r"A &= \sum_{3\times 3}a",r"a' &= \begin{cases}0 & A\le 1\\[2pt] %s & 1<A\le 2\\[2pt] %s & 2<A\le 3\\[2pt] %s & 3<A\le 4\\[2pt] 0 & A>4\end{cases}"%r]
MOD=sq(r"\tfrac{\sqrt{3}}{2}",r"\tfrac{\sqrt{3}}{3}",r"1"); SEMI=sq(r"(A-1)\,a",r"\sqrt{2}\,a+(A-2)\sqrt{1-a^{2}}",r"\sqrt{2}\,(4-A)\bigl(a+\sqrt{1-a^{2}}\bigr)")
DEN=sq(r"\tfrac{\sqrt{2}+1}{2}(A-1)",r"\tfrac{\sqrt{2}+1}{3}(A-2)",r"\tfrac{\sqrt{2}+1}{4}(A-3)")
two=lambda s:[CON[0],CON[1]]+[r"\text{SQGOL: } "+s[0]]+s[1:]
J={ # file, frames, fps, every, layout, width, height, title, equations, options
'kuramoto-phase-locking':(N+'Kuramoto_MS21212_30.py',400,20,1,'top',1130,545,'Kuramoto Oscillators: Phase Locking',[r"\dot{\theta}_{i} &= \omega_{i}+K\,r\,\sin(\psi-\theta_{i})",ORD],''),
'kuramoto-correlation':(N+'Kuramoto_MS21212_34.py',400,25,1,'top',1230,500,'Kuramoto Synchronisation',[KUR+r",\quad K=1.5,\;N=50",ORD],'nosup'),
'kuramoto-network':(M+'CML.py',200,15,1,'top',1180,520,'Kuramoto Oscillators on an Adaptive Network',[r"\dot{\theta}_{i} &= \omega_{i}+K\sum_{j\sim i}w_{ij}\,\sin(\theta_{j}-\theta_{i})",r"\dot{w}_{ij} &= \varepsilon\,\bigl(1-|\sin(\theta_{j}-\theta_{i})|-w_{ij}\bigr)"],'nodes'),
'kuramoto-coupling':(N+'Kuramoto_MS21212_5.py',30,3,1,'side',800,640,'Kuramoto Phases',[KUR,r"N &= 100,\quad K = 0.05 \ldots 10.5"],''),
'fireflies':(M+'fireflies.py',500,25,4,'side',810,690,'Synchronising Fireflies',FLY,''),
'fireflies-network':('fireflies-network.py',550,25,2,'side',810,690,'Fireflies as a Network',FLY,''),
'network-diffusion':(N+'module4_2nd_part_3.py',100,8,1,'side',690,690,'Diffusion on a Random Network',[r"\dot{c}_{i} &= \alpha\sum_{j\sim i}(c_{j}-c_{i})",r"\alpha &= 1,\quad 30\text{ nodes}"],'grey'),
'cml-spacetime':(N+'CML_29.py',300,15,1,'top',1200,530,'Coupled Map Lattice',[r"x_{i}^{n+1} &= (1-\varepsilon)\,f(x_{i}^{n})+\tfrac{\varepsilon}{2}\bigl[f(x_{i-1}^{n})+f(x_{i+1}^{n})\bigr]",r"f(x) &= 1-a\,x^{2},\quad a=1.69,\;\varepsilon=0.5"],''),
'life-soup':(M+'Module1/2D_CGOL_Rand.py',400,20,1,'side',810,660,"Conway's Game of Life",[CON[0].replace(r"\text{Conway: } ",""),CON[1],r"f &= \text{fraction alive at the start}"],''),
'sqgol-density':(M+'Module1/Modified_SQGol_1.py',200,15,1,'side',810,620,'SQGOL: Mean Liveness',DEN+[r"f &= \text{fraction alive at the start}"],''),
'sqgol-liveliness':(M+'Module1/Liveliness_MSQGOL.py',200,15,1,'side',790,695,'Modified SQGOL: Mean Liveness',MOD+[r"f &= \text{fraction alive at the start}"],''),
'sqgol-glider':(M+'Module1/glider_SQGOL.py',400,25,1,'side',820,450,'Glider: Conway and SQGOL',two(SEMI),''),
'sqgol-glider-modified':(N+'Conways_Game_of_Life_2.py',400,25,1,'side',820,450,'Glider: Conway and Modified SQGOL',two(MOD),''),
'sqgol-beacon':(N+'Conways_Game_of_Life_3.py',300,25,1,'side',820,450,'Beacon: Conway and Modified SQGOL',two(MOD),''),
'sqgol-blinker':(N+'Conways_Game_of_Life_4.py',300,25,1,'side',820,450,'Blinker: Conway and Modified SQGOL',two(MOD),''),
'sqgol-pulsar':(N+'Conways_Game_of_Life_5.py',300,25,1,'side',820,450,'Pulsar: Conway and Modified SQGOL',two(MOD),''),
'sqgol-patterns':(M+'Module1/Patterns_MSQGOL.py',200,15,1,'side',560,700,'Conway and Modified SQGOL',two(MOD),''),
'sqgol-qutub':(N+'Conways_Game_of_Life_10.py',200,10,1,'side',680,690,'SQGOL: Qutub Pattern',SEMI,''),
'sqgol-qutub-live':(M+'Module1/osc.py',200,10,1,'side',680,690,'SQGOL: Qutub with Live Neighbours',SEMI,''),
}
name=sys.argv[1]; script,n,fps,every,layout,W,H,title,eqs,opt=J[name]
INK='#ECE6E2'; HUES=[(20,'#FC6255'),(45,'#F08C3A'),(72,'#FFE066'),(165,'#83C167'),(250,'#58C4DD'),(300,'#B08CF0'),(345,'#E0457B'),(361,'#FC6255')]
def ink(c,dark):
    r,g,b,a=mc.to_rgba(c); h,l,s=colorsys.rgb_to_hls(r,g,b)
    if a==0: return (r,g,b,a)
    if max(r,g,b)-min(r,g,b)<.12: return mc.to_rgba(dark if l<.35 else c,a)
    return mc.to_rgba(next(v for k,v in HUES if h*360<k),a)
def paper(c):
    r,g,b,a=mc.to_rgba(c); return (0,0,0,a) if min(r,g,b)>.85 else c
def restyle(fig):
    fig.patch.set_facecolor('black')
    if opt=='nosup' and fig._suptitle: fig._suptitle.set_visible(False)
    for ax in fig.axes:
        ax.patch.set_facecolor('black'); ticks=set()
        for s in ax.spines.values(): s.set_edgecolor('#777777')
        for axis in (ax.xaxis,ax.yaxis):
            for t in axis.get_ticklabels()+[axis.get_offset_text()]: t.set_color('#AAAAAA'); ticks.add(t)
            for t in axis.get_ticklines(): t.set_color('#777777'); ticks.add(t)
            for t in axis.get_gridlines(): t.set_color('#383838'); ticks.add(t)
        node=ax.get_legend(); 
        if node: node.get_frame().set(facecolor='black',edgecolor='#555555',alpha=1)
        for o in ax.findobj():
            if o in ticks or isinstance(o,(Spine,Axis)) or o is ax.patch: continue
            if isinstance(o,Text):
                o.set_color('#111111' if opt in('nodes','grey') and o in ax.texts else ink(o.get_color(),INK)); o.set_fontweight('normal')
                p=getattr(o,'arrow_patch',None)
                if p is not None: p.set_edgecolor(ink(p.get_edgecolor(),INK)); p.set_facecolor(ink(p.get_facecolor(),INK))
            elif isinstance(o,Line2D): c=ink(o.get_color(),INK); o.set_color(c); o.set_markerfacecolor(c); o.set_markeredgecolor(c)
            elif isinstance(o,LineCollection): o.set_color('#5A5A5A')
            elif isinstance(o,Collection):
                if o.get_array() is not None: o.set_cmap(BLUES)
                elif opt!='nodes': o.set_facecolor([ink(c,INK) for c in o.get_facecolor()]); 
                o.set_edgecolor('none')
            elif isinstance(o,Patch) and (node is None or o is not node.get_frame()): o.set_edgecolor(ink(o.get_edgecolor(),INK)); o.set_facecolor(ink(paper(o.get_facecolor()),INK))
BLUES=mc.LinearSegmentedColormap.from_list('b',['#1C4E63','#58C4DD','#FFE066'])
made=[]
class F:
    def __init__(s,fig,func,frames=None,init_func=None,fargs=None,**k):
        s.fig,s.func,s.init,s.args=fig,func,init_func,fargs or (); s.frames=list(range(frames)) if isinstance(frames,(int,np.integer)) else list(frames); made.append(s)
    def to_jshtml(s,*a,**k): return ''
    to_html5_video=to_jshtml
    def save(s,*a,**k): pass
A.FuncAnimation=F
old_set=Line2D.set_data; Line2D.set_data=lambda self,*a: old_set(self,*[np.atleast_1d(v) for v in a]) if len(a)==2 else old_set(self,*a)
old_y=Line2D.set_ydata; Line2D.set_ydata=lambda self,v: old_y(self,np.broadcast_to(v,np.shape(self.get_xdata())) if np.ndim(v)==0 else v)
from matplotlib import font_manager as FM; FM.fontManager.addfont('/usr/share/texmf/fonts/opentype/public/lm/lmroman10-regular.otf'); plt.rcParams.update({'font.family':FM.FontProperties(fname='/usr/share/texmf/fonts/opentype/public/lm/lmroman10-regular.otf').get_name(),'mathtext.fontset':'cm','font.size':12,'axes.titlesize':14,'axes.labelsize':13,'legend.fontsize':10})
np.random.seed(7); builtins.display=lambda *a:None
try: import IPython
except ImportError:
    m=types.ModuleType('IPython.display'); m.HTML=lambda *a:None; m.display=lambda *a:None; sys.modules['IPython']=types.ModuleType('IPython'); sys.modules['IPython.display']=m
src=open(script).read(); src=re.sub(r'^\s*%.*$','',src,flags=re.M).replace('Partial Phase Locking (K = 1.5)','Partial Phase Locking (K = 2.0)')
if name=='sqgol-glider': src=src.replace('frames = 200 ','frames = 400 ')
src=re.sub(r'fontsize=1[246]','fontsize=12',src)
plt.show=lambda *a,**k:None
exec(compile(src,script,'exec'),{'__name__':'__main__'})
fig=made[-1].fig; made=[m for m in made if m.fig is fig]
fig.set_size_inches(W/100,H/100); fig.set_dpi(100)
for m in made:
    if m.init: m.init()
if opt=='nosup' and fig._suptitle: fig._suptitle.set_visible(False)
try: fig.tight_layout(rect=(.005,.005,.995,.98))
except Exception: pass
T,=Q.pictures([Q.title(title)],68); B,=Q.pictures([r"$\begin{aligned}"+r"\\[7pt]".join(eqs)+r"\end{aligned}$"],46)
page=Image.new('RGB',(1280,720))
def put(p,x,y,wide,k=1):
    f=min(.5*k,wide/p.width); q=p.resize((round(p.width*f),round(p.height*f)),Image.LANCZOS); page.paste(q,(x,y),q); return y+q.height
if layout=='side': b=put(T,40,40,400); put(B,42,b+28,395); X,Y=450+(830-W)//2,(720-H)//2
else: put(T,40,40,520); h=min(.5,600/B.width,120/B.height); q=B.resize((round(B.width*h),round(B.height*h)),Image.LANCZOS); page.paste(q,(1240-q.width,26),q); X,Y=(1280-W)//2,160+(555-H)//2
import imageio_ffmpeg; ff=imageio_ffmpeg.get_ffmpeg_exe()
p=subprocess.Popen([ff,'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r',str(fps),'-i','-','-c:v','libx264','-threads','2','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',f'{sys.argv[2]}/{name}.mp4'],stdin=subprocess.PIPE)
if os.environ.get("QUICK"): n=int(os.environ["QUICK"])
count=min([n*every]+[len(m.frames) for m in made])
for i in range(count):
    for m in made: m.func(m.frames[i],*m.args)
    if i%every==0:
        restyle(fig); fig.canvas.draw(); w,h=fig.canvas.get_width_height()
        page.paste(Image.frombuffer('RGBA',(w,h),bytes(fig.canvas.buffer_rgba())).convert('RGB'),(X,Y)); p.stdin.write(page.tobytes())
p.stdin.close(); sys.exit(p.wait())
