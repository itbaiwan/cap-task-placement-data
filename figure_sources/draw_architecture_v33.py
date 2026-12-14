"""V33 vector artwork: three search stages and a distinct learned extension."""
import math
import json
import re
from pathlib import Path
import pymupdf
from reportlab.lib.colors import toColor
import drawing_primitives as primitives
from drawing_primitives import Drawing, STEM, W, H, SCALE

ROOT = Path(__file__).resolve().parents[1] / "evidence" / "figure_v33"
ROOT.mkdir(exist_ok=True)
primitives.ROOT = ROOT

INK="#111111"
MUTED=INK
EDGE="#87949E"
GROUP_EDGE="#52616D"
BLUE="#287FB5"
TEAL="#189F94"
ORANGE="#D69A36"
BG="#FFFFFF"
PALE_BLUE="#EAF4FC"
PALE_TEAL="#E9F7F3"
PALE_ORANGE="#FFF5E3"


class Art(Drawing):
    def __init__(self):
        super().__init__()
        self.routes=[]
        self.cards=[]
        self.groups=[]

    def section_frame(self,x,y,w,h,section,title=None):
        self.groups.append({"section":section,"title":title,"rect":[x,y,x+w,y+h]})
        self.line([(x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)],
                  GROUP_EDGE,2.0,dashed=True)
        if title:
            self.text(x+w/2,y+23,title,23,INK,True,"center",w-20)

    def optional_frame(self,x,y,w,h):
        self.groups.append({
            "section":"4.5","title":"Optional learned admission",
            "kind":"optional_extension","rect":[x,y,x+w,y+h]})
        self.line([(x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)],
                  BLUE,1.6,dashed=True)

    def flow(self,name,points,advisory=False):
        assert all(a[0]==b[0] or a[1]==b[1] for a,b in zip(points,points[1:])),name
        self.routes.append({"name":name,"points":points,"advisory":advisory})
        self.line(points,BLUE if advisory else INK,1.8,
                  dashed=advisory,arrow=True,corner_radius=0)

    def ellipse(self,x,y,w,h,fill="white",stroke=INK,lw=2):
        self.pdf.setFillColor(toColor(fill))
        self.pdf.setStrokeColor(toColor(stroke))
        self.pdf.setLineWidth(lw)
        self.pdf.ellipse(x,H-y-h,x+w,H-y,fill=1,stroke=1)
        self.svg.append(f'<ellipse cx="{x+w/2}" cy="{y+h/2}" rx="{w/2}" ry="{h/2}" fill="{fill}" stroke="{stroke}" stroke-width="{lw}"/>')

    def curve(self,points,color=BLUE,lw=2):
        p=self.pdf.beginPath()
        p.moveTo(points[0][0],H-points[0][1])
        p.curveTo(*[z for x,y in points[1:] for z in (x,H-y)])
        self.pdf.setStrokeColor(toColor(color));self.pdf.setLineWidth(lw)
        self.pdf.drawPath(p)
        self.svg.append(f'<path d="M {points[0][0]} {points[0][1]} C '
                        +' '.join(f'{x} {y}' for x,y in points[1:])
                        +f'" fill="none" stroke="{color}" stroke-width="{lw}"/>')

    def cloud(self,x,y,w=120,h=58):
        # Single outline avoids overlapping circles in print.
        coords=[(x+.12*w,y+.83*h),(x,y+.80*h),(x-.02*w,y+.28*h),(x+.23*w,y+.30*h),
                (x+.22*w,y-.01*h),(x+.68*w,y-.08*h),(x+.73*w,y+.27*h),
                (x+1.01*w,y+.15*h),(x+1.12*w,y+.83*h),(x+.86*w,y+.83*h)]
        p=self.pdf.beginPath();p.moveTo(coords[0][0],H-coords[0][1])
        for i in (1,4,7):
            p.curveTo(*[z for a,b in coords[i:i+3] for z in (a,H-b)])
        p.close()
        self.pdf.setFillColor(toColor(PALE_BLUE));self.pdf.setStrokeColor(toColor(BLUE));self.pdf.setLineWidth(2.5)
        self.pdf.drawPath(p,fill=1,stroke=1)
        s=f'M {coords[0][0]} {coords[0][1]} '
        for i in (1,4,7):s+='C '+' '.join(f'{a} {b}' for a,b in coords[i:i+3])+' '
        self.svg.append(f'<path d="{s}Z" fill="{PALE_BLUE}" stroke="{BLUE}" stroke-width="2.5"/>')

    def server(self,x,y,w=41,h=61):
        self.rect(x,y,w,h,"white",BLUE,4,2)
        scale=h/61
        for row in range(3):
            self.rect(x+6,y+(7+row*16)*scale,w-12,10*scale,PALE_BLUE,BLUE,1,1.2)
            self.ellipse(x+w-12,y+(10+row*16)*scale,3,3*scale,BLUE,BLUE,1)

    def device(self,x,y,kind):
        if kind=="phone":
            self.rect(x,y,25,45,"white",MUTED,4,2)
            self.rect(x+4,y+6,17,28,PALE_BLUE,None,1)
            self.ellipse(x+11,y+38,3,3,MUTED,MUTED,1)
        elif kind=="sensor":
            self.rect(x,y+13,38,27,"white",MUTED,5,2)
            self.ellipse(x+13,y+20,12,12,PALE_BLUE,BLUE,1.5)
            self.curve([(x+7,y+8),(x+13,y),(x+24,y),(x+31,y+8)],BLUE,2)
        else:
            self.rect(x,y+8,43,28,"white",MUTED,3,2)
            self.rect(x+5,y+13,33,17,PALE_BLUE,None,1)
            self.line([(x+21,y+36),(x+21,y+44)],MUTED,2)
            self.line([(x+9,y+44),(x+34,y+44)],MUTED,2)

    def genes(self,x,y,rows=3,cols=5,cell=18,gap=4):
        palette=[BLUE,TEAL,"#CEE3EF"]
        for r in range(rows):
            for c in range(cols):
                fill=palette[(r*2+c)%3]
                self.rect(x+c*(cell+gap),y+r*(cell+gap),cell,cell,fill,radius=0)

    def network(self,x,y):
        layers=[[(x,y+12),(x,y+40),(x,y+68)],
                [(x+48,y),(x+48,y+24),(x+48,y+49),(x+48,y+73)],
                [(x+96,y+18),(x+96,y+57)]]
        for l,r in zip(layers,layers[1:]):
            for a in l:
                for b in r:self.line([a,b],"#B5C7D8",1.3)
        for j,layer in enumerate(layers):
            for a,b in layer:self.ellipse(a-6,b-6,12,12,"white",BLUE if j!=1 else TEAL,2)

    def database(self,x,y,w=68,h=66):
        self.rect(x,y+9,w,h-18,PALE_TEAL,TEAL,0,2)
        self.ellipse(x,y+h-18,w,18,PALE_TEAL,TEAL,2)
        self.ellipse(x,y,w,18,PALE_TEAL,TEAL,2)
        self.curve([(x,y+29),(x+12,y+39),(x+w-12,y+39),(x+w,y+29)],TEAL,1.7)
        self.curve([(x,y+45),(x+12,y+55),(x+w-12,y+55),(x+w,y+45)],TEAL,1.7)

    def chip(self,x,y,s=50):
        self.rect(x,y,s,s,"white",TEAL,4,2.2)
        self.rect(x+11,y+11,s-22,s-22,PALE_TEAL,TEAL,2,1.6)
        for a in range(8,int(s),12):
            for pts in [[(x+a,y-6),(x+a,y)],[(x+a,y+s),(x+a,y+s+6)],
                        [(x-6,y+a),(x,y+a)],[(x+s,y+a),(x+s+6,y+a)]]:
                self.line(pts,TEAL,1.8)

    def pareto(self,x,y,w=100,h=63):
        self.line([(x,y),(x,y+h),(x+w,y+h)],MUTED,1.8)
        front=[(.08,.18),(.18,.39),(.35,.60),(.57,.77),(.86,.88)]
        dominated=[(.30,.15),(.50,.28),(.74,.37),(.91,.60),(.68,.12)]
        for a,b in dominated:self.ellipse(x+w*a-3,y+h*b-3,6,6,"#B7C4CD","#B7C4CD",1)
        self.line([(x+w*a,y+h*b) for a,b in front],TEAL,2.1)
        for a,b in front:self.ellipse(x+w*a-4,y+h*b-4,8,8,TEAL,TEAL,1)

    def rank_icon(self,x,y,color,scale=1):
        self.polygon([(x+a*scale,y+b*scale) for a,b in
                      [(0,0),(34,0),(23,15),(23,30),(12,35),(12,15)]],"white",color,1.7)
        for i,width in enumerate((37,27,16)):
            self.rect(x+46*scale,y+i*13*scale,width*scale,6*scale,color,radius=1)

    def relocate(self,x,y):
        for dx in (0,102):
            self.rect(x+dx,y,60,52,"white",ORANGE,4,1.8)
        for i in range(3):self.rect(x+8+i*15,y+32,11,11,ORANGE,radius=2)
        self.rect(x+110,y+32,11,11,"#E4C19F",radius=2)
        self.rect(x+15,y+10,13,13,ORANGE,radius=2)
        self.line([(x+29,y+16),(x+131,y+16),(x+131,y+29)],ORANGE,2.2,arrow=True)

    def port(self,x,y):
        self.rect(x,y,27,26,"white",TEAL,0,1.5)
        self.text(x+13.5,y+20,"R",20,TEAL,True,"center")

    def card(self,x,y,w,h,title,color,bg=BG,title_size=27):
        self.cards.append({"title":title,"rect":[x,y,x+w,y+h]})
        tint={BLUE:PALE_BLUE,TEAL:PALE_TEAL,ORANGE:PALE_ORANGE}.get(color,"#F4F6F8")
        self.rect(x,y,w,42,tint,radius=0)
        self.rect(x,y+42,w,h-42,"white",radius=0)
        self.line([(x,y+42),(x+w,y+42)],EDGE,1.1)
        self.line([(x,y),(x+w,y)],color,2)
        self.line([(x,y),(x,y+h),(x+w,y+h),(x+w,y)],INK,1.5)
        self.text(x+w/2,y+29,title,title_size,INK,True,"center",w-24)


def main():
    d=Art()
    d.rect(18,18,295,561,"white",EDGE,0,1.4)
    d.text(165.5,51,"Cloud–edge system",29,INK,True,"center",269)
    d.line([(34,71),(297,71)],EDGE,1.1)
    d.cloud(102,78,121,58)
    d.server(145,96,34,43)
    d.text(165,163,"Cloud",26,INK,align="center")
    d.line([(165,172),(165,205)],BLUE,2.2)
    d.text(180,197,"Backhaul",22,INK)
    d.server(87,219,h=47);d.server(207,219,h=47)
    d.line([(107,219),(107,205),(227,205),(227,219)],BLUE,1.8)
    d.text(165,294,"Edge nodes",26,INK,align="center")
    d.line([(100,305),(72,326)],BLUE,1.9)
    d.line([(157,305),(160,326)],BLUE,1.9)
    d.line([(223,305),(254,326)],BLUE,1.9)
    d.device(54,336,"phone");d.device(135,341,"sensor");d.device(229,336,"screen")
    d.text(165,398,"Task-generating devices",23,INK,align="center",limit=270)
    d.line([(42,419),(289,419)],EDGE,1.2)
    d.card(40,437,251,137,"Snapshot",BLUE)
    d.text(165,503,"Tasks, paths, resources",24,INK,align="center",limit=230)
    d.text(165,538,"<i>S</i><sup>(k)</sup>",30,INK,align="center")
    d.text(165,563,"Fixed during search",23,INK,align="center",limit=230)

    d.text(1558,20,"Limits: <i>B</i> evaluations; <i>T</i><sub>max</sub> = 100",22,INK,align="right")
    # Environmental selection uses both retained parent records and admissions.
    d.flow("parent-records",[(466.5,96),(466.5,55),(1550,55),(1550,96)])
    d.text(929.25,43,"Parent records",22,INK,align="center")

    d.section_frame(354,62,548,247,"4.2","I  Evaluation allocation")
    d.section_frame(913,62,657,247,"4.3","II  Record-based update")
    d.card(365,96,203,202,"Generation",BLUE)
    d.genes(406,151,3,5,18,3)
    d.text(466.5,234,"Variation",25,INK,align="center")
    d.text(466.5,257,"Occupancy prefilter",22,INK,align="center",limit=188)
    d.text(466.5,283,"<i>P</i><sub>t</sub> → <i>G</i><sub>t</sub>",28,INK,align="center")
    d.card(601,96,290,202,"Candidate admission",BLUE)
    d.rect(616,151,260,55,"white",EDGE,0,1.3)
    d.rank_icon(628,168,BLUE,.64)
    d.text(782,175,"Constraint order",23,INK,True,"center",182)
    d.text(786,198,"SP: all positions",22,INK,align="center",limit=180)
    d.rect(616,212,260,55,PALE_BLUE,EDGE,0,1.3)
    d.rank_icon(628,229,BLUE,.64)
    d.text(786,236,"FULL/MLP: optional",20,INK,align="center",limit=180)
    d.text(786,259,"ties + auxiliary",22,INK,align="center",limit=180)
    d.line([(876,184),(884,184),(884,243),(876,243)],INK,1.5)
    d.text(746,288,"Mode-based admission → <i>A</i><sub>t</sub>",23,INK,align="center",limit=275)

    d.card(924,96,268,202,"Record acquisition",TEAL)
    d.database(953,147,71,56);d.chip(1095,155,42)
    d.line([(1025,183),(1088,183)],TEAL,1.8,arrow=True)
    d.text(1056,168,"Miss",22,INK,align="center")
    d.text(988,224,"Cache",24,INK,align="center")
    d.text(1121,224,"Evaluate",24,INK,align="center")
    d.text(1058,247,"Complete records",25,INK,False,"center",240)
    d.text(1058,267,"Objectives + constraints",22,INK,align="center",limit=240)
    d.text(1058,288,"Hit: reuse   |   Miss: +1",22,INK,align="center",limit=240)
    d.port(1151,145)

    d.card(1225,96,334,202,"Environmental selection",TEAL)
    d.pareto(1260,151,115,62)
    d.genes(1420,149,3,4,17,4)
    d.line([(1387,183),(1410,183)],TEAL,1.8,arrow=True)
    d.text(1460,231,"<i>P</i><sub>t+1</sub>",24,INK,align="center")
    label_start=d.text_bounds[-1][0]
    d.line([(label_start+1,212),(label_start+15,212)],INK,1)
    d.text(1392,255,"Feasible first; infeasible by CV",23,INK,align="center",limit=310)
    d.text(1392,286,"Pareto rank + crowding",24,INK,align="center",limit=310)
    d.flow("variation-to-admission",[(568,209),(601,209)])
    d.line([(884,209),(891,209)],INK,1.8)
    d.flow("admission-to-records",[(891,209),(924,209)])
    d.flow("records-to-selection",[(1192,209),(1225,209)])

    d.optional_frame(354,357,362,184)
    d.card(365,390,340,140,"Optional learned admission",BLUE,title_size=24)
    d.network(392,445)
    d.text(603,448,"<i>M</i>: FULL / MLP",21,INK,align="center",limit=160)
    d.text(603,470,"300 offline",21,INK,align="center",limit=160)
    d.text(603,492,"Replay updates",21,INK,align="center",limit=160)
    d.text(603,514,"New records",21,INK,align="center",limit=160)
    d.flow("predictions",[(636,390),(636,298)],advisory=True)
    d.text(622,334,"Advisory predictions",22,INK,align="right")
    d.flow("replay",[(972,298),(972,346),(687,346),(687,390)],advisory=True)
    d.text(829.5,334,"New admission records",22,INK,align="center",limit=285)

    d.section_frame(727,357,476,184,"4.4","III  Feasibility restoration")
    d.card(738,390,454,140,"Feasibility recovery",ORANGE)
    d.relocate(771,440)
    d.text(1061,464,"Whole-placement check",22,INK,False,"center",240)
    d.text(1061,489,"Feasible or lower CV",22,INK,align="center",limit=240)
    d.text(965,514,"Occupancy first, then deadlines",23,INK,align="center",limit=430)
    d.port(1151,398)
    d.flow("recovery-records-to-replay",[(738,492),(705,492)],advisory=True)
    d.flow("selected-anchors",[(1290,298),(1290,346),(1180,346),(1180,390)])
    d.text(1154,334,"Infeasible anchors; <i>b</i> &lt; <i>B</i>",22,INK,align="center",limit=270)

    d.card(1225,390,334,140,"Updated population",INK)
    d.genes(1260,440,2,4,18,4)
    d.text(1438,463,"<i>P</i><sub>t+1</sub>",32,INK,align="center")
    d.text(1438,491,"<i>t</i> ← <i>t</i> + 1",22,INK,align="center")
    d.text(1392,514,"In-place replacement / bypass",23,INK,align="center",limit=310)
    d.flow("bypass",[(1488,298),(1488,390)])
    d.text(1474,334,"Skip",22,INK,align="right")
    d.flow("recovery-to-population",[(1192,460),(1225,460)])

    # Context and iteration feedback enter through separate ports.
    d.flow("snapshot",[(313,209),(365,209)])
    d.text(339,197,"<i>S</i><sup>(k)</sup>",22,INK,align="center")
    d.flow("iteration",[(1230,530),(1230,545),(346,545),(346,263),(365,263)])
    d.text(535,568,"Continue: <i>b</i> &lt; <i>B</i> and <i>t</i> &lt; <i>T</i><sub>max</sub>",23,INK,align="center",limit=340)
    d.flow("endpoint",[(1488,530),(1488,545)])
    d.rect(1240,545,319,35,PALE_TEAL,TEAL,0,1.4)
    d.text(1399.5,570,"Endpoint: feasible ND report",23,INK,False,"center",305)

    d.line([(368,12),(400,12)],INK,1.8,arrow=True)
    d.text(410,20,"Search",22,INK)
    d.line([(500,12),(532,12)],BLUE,1.8,dashed=True,arrow=True)
    d.text(542,20,"Optional learning",22,INK)
    d.port(765,0);d.text(804,20,"Shared record service",22,INK)
    (ROOT/"routing_geometry.json").write_text(
        json.dumps({"routes":d.routes,"cards":d.cards,"section_groups":d.groups},
                   indent=2),encoding="utf-8")
    d.save()
    from shutil import copyfile
    for extension in ("pdf", "svg"):
        copyfile(ROOT/f"{STEM}.{extension}", ROOT.parents[1]/"figures"/f"{STEM}.{extension}")
    with pymupdf.open(ROOT/f"{STEM}.pdf") as doc:
        page=doc[0]
        page.get_pixmap(matrix=pymupdf.Matrix(3.3,3.3),colorspace=pymupdf.csGRAY).save(ROOT/f"{STEM}_grayscale.png")
        tokens=len(re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)*",page.get_text()))
        used={s["font"] for b in page.get_text("dict")["blocks"] if "lines" in b for l in b["lines"] for s in l["spans"]}
        embedded={f[3].split("+")[-1] for f in page.get_fonts(full=True) if f[1]=="ttf"}
        assert used <= embedded
    data={"generation":"Local vector drawing; no external image generation",
          "english_tokens":tokens,"dimensions_pt":[W*SCALE,H*SCALE],
          "design":"V33: three gray dashed search-stage groups and a distinct blue dashed optional-learning panel. Learned tie-breakers and auxiliary admission are shown together. Admission and recovery records both feed replay. The updated population remains a separate merge/output node. No chapter-number labels are rendered; canvas dimensions and other module geometry are unchanged.",
          "palette":{"search":BLUE,"record_decisions":TEAL,"recovery":ORANGE,"text":INK,"group_border":GROUP_EDGE},
          "sources":[
              {"title":"Computation Offloading in Resource-Constrained Multi-Access Edge Computing","journal":"IEEE Transactions on Mobile Computing","year":2024,"figures":[1,2,3],"url":"https://dsg.tuwien.ac.at/team/sd/papers/Journal_paper_2024_SD_Computation.pdf"},
              {"title":"Future Edge Cloud and Edge Computing for Internet of Things Applications","journal":"IEEE Internet of Things Journal","year":2018,"figures":[1],"url":"https://mason.gmu.edu/~jpan22/papers/iotsurvey2018.pdf"},
              {"title":"Selfish Decentralized Computation Offloading for Mobile Cloud Computing in Dense Wireless Networks","journal":"IEEE Transactions on Mobile Computing","version":"2018 accepted manuscript","figures":[1],"doi":"10.1109/TMC.2018.2829874","url":"https://people.kth.se/~gyuri/Pub/JosiloD-OffloadingGameTMC2018.pdf"}],
          "skill":"https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/scientific-schematics/references/best_practices.md"}
    (ROOT/"design_provenance.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    print("English tokens:",tokens)


if __name__=="__main__":
    main()
