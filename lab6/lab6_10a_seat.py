# -*- coding: utf-8 -*-
"""Лабораторная №6. Вся матричная и векторная математика реализована вручную."""
import math
import random
from collections import Counter
import tkinter as tk
from tkinter import ttk, messagebox
from functools import lru_cache


def identity():
    return [[float(i == j) for j in range(4)] for i in range(4)]


def mm(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def mv(a, v):
    return [sum(a[i][k] * v[k] for k in range(4)) for i in range(4)]


def sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def norm(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = norm(a)
    if n < 1e-12:
        raise ValueError('Нулевой вектор: задайте разные точки оси.')
    return [x/n for x in a]


def translation(x, y, z):
    a = identity()
    for i, v in enumerate((x,y,z)):
        a[i][3] = v
    return a


def scaling(x, y, z):
    a = identity()
    for i, v in enumerate((x,y,z)):
        a[i][i] = v
    return a


def rotation(p1, p2, degrees):
    # Формула Родрига; ось проходит через P1, не обязательно через O.
    x,y,z = unit(sub(p2,p1))
    t = math.radians(degrees)
    c,s = math.cos(t),math.sin(t)
    k = 1-c
    r = [[c+x*x*k, x*y*k-z*s, x*z*k+y*s, 0],
         [y*x*k+z*s, c+y*y*k, y*z*k-x*s, 0],
         [z*x*k-y*s, z*y*k+x*s, c+z*z*k, 0],
         [0,0,0,1]]
    return mm(translation(*p1), mm(r, translation(*[-v for v in p1])))


def det3(a):
    return dot(a[0][:3], cross(a[1][:3], a[2][:3]))


def look_at(eye, target, up):
    f = unit(sub(target, eye))
    r = unit(cross(f, up))
    u = cross(r, f)
    return [r+[-dot(r,eye)], u+[-dot(u,eye)], [-v for v in f]+[dot(f,eye)], [0,0,0,1]]


def perspective(fov, aspect, near, far):
    f = 1/math.tan(math.radians(fov)/2)
    return [[f/aspect,0,0,0], [0,f,0,0], [0,0,(far+near)/(near-far),2*far*near/(near-far)], [0,0,-1,0]]


def center(vertices):
    return [sum(v[i] for v in vertices)/len(vertices) for i in range(3)]


def edges_from_faces(faces):
    return sorted({tuple(sorted((a,b))) for i,j,k in faces for a,b in ((i,j),(j,k),(k,i))})


def letter_mesh():
    # Контур кириллической М. Для другой буквы замените список точек.
    outline = [(-50,-50),(-50,50),(-30,50),(0,7),(30,50),(50,50),
               (50,-50),(30,-50),(30,15),(0,-26),(-30,15),(-30,-50)]
    n = len(outline)
    vertices = [[x,y,z,1] for z in (0,30) for x,y in outline]
    edges = [(i,(i+1)%n) for i in range(n)] + [(n+i,n+(i+1)%n) for i in range(n)] + [(i,n+i) for i in range(n)]
    return vertices, [], edges, 'Буква М • каркасная модель'


def orient(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def annulus_triangles(outer, inner):
    """Триангуляция кольца без дополнительных вершин.
    Разрезаем кольцо мостом и сшиваем два контура, выбирая только CCW-треугольники.
    Динамический поиск пути по индексам гарантирует согласованную сшивку.
    """
    n,m = len(outer),len(inner)
    # Перебираем мосты: оба контура ориентированы против часовой стрелки.
    for start_o,start_i in sorted(((i,j) for i in range(n) for j in range(m)), key=lambda ij: sum((outer[ij[0]][k]-inner[ij[1]][k])**2 for k in range(2))):
        @lru_cache(None)
        def path(a,b):
            if a == n and b == m:
                return ()
            i,j = (start_o+a)%n, (start_i+b)%m
            ni,nj = (i+1)%n,(j+1)%m
            if a < n and not (a+1 == n and b == 0) and orient(outer[i],outer[ni],inner[j]) > 1e-8:
                tail = path(a+1,b)
                if tail is not None:
                    return ((i,ni,n+j),)+tail
            if b < m and not (b+1 == m and a == 0) and orient(outer[i],inner[nj],inner[j]) > 1e-8:
                tail = path(a,b+1)
                if tail is not None:
                    return ((i,n+nj,n+j),)+tail
            return None
        result = path(0,0)
        if result is not None:
            # Каждое внутреннее ребро должно иметь ровно две грани.
            counts = Counter(tuple(sorted((a,b))) for i,j,k in result for a,b in ((i,j),(j,k),(k,i)))
            boundary = {tuple(sorted((i,(i+1)%n))) for i in range(n)} | {tuple(sorted((n+j,n+(j+1)%m))) for j in range(m)}
            if all(c == (1 if e in boundary else 2) for e,c in counts.items()) and all(counts[e]==1 for e in boundary):
                return list(result)
    raise ValueError('Не удалось триангулировать кольцо.')


def gear_mesh(seed):
    rng = random.Random(seed)
    n,m = rng.randint(5,8),rng.randint(3,6)
    ro,ri = 100.0,rng.uniform(55,75)
    # Консервативный размер отверстия и сдвиг: внутри ядра внешнего контура.
    rh = rng.uniform(.55,.59)*ri
    phi = rng.uniform(0,2*math.pi)
    shift = rng.uniform(.04,.06)*ri
    dx,dy = shift*math.cos(phi),shift*math.sin(phi)
    h,twist,taper = rng.uniform(40,80),rng.uniform(15,45),rng.uniform(.75,.95)
    outer = [( (ro if i%2==0 else ri)*math.cos(math.pi*i/n), (ro if i%2==0 else ri)*math.sin(math.pi*i/n)) for i in range(2*n)]
    phase = rng.uniform(0,2*math.pi)
    inner = [(dx+rh*math.cos(phase+2*math.pi*i/m),dy+rh*math.sin(phase+2*math.pi*i/m)) for i in range(m)]
    base = outer+inner
    k = len(base)
    # Две наружные кромки, без промежуточных наружных рёбер.
    c,s = math.cos(math.radians(twist)),math.sin(math.radians(twist))
    rear = [(taper*(c*x-s*y),taper*(s*x+c*y)) for x,y in base]
    rear_inner=rear[2*n:]
    vertices=[[x,y,0,1] for x,y in base]+[[x,y,h,1] for x,y in rear]

    # Посадочное отверстие — прямой призматический канал. Оба торцевых
    # контура по методичке по-прежнему связаны поворотом и масштабом.
    # Вписываем правильный M-угольник в общую область двух отверстий.
    center2=[sum(q[j] for q in inner+rear_inner)/(2*m) for j in (0,1)]
    halfplanes=[]
    for ring in (inner,rear_inner):
        for i in range(m):
            a,b=ring[i],ring[(i+1)%m]
            ex,ey=b[0]-a[0],b[1]-a[1]
            length=math.hypot(ex,ey)
            nx,ny=ey/length,-ex/length
            bound=nx*(a[0]-center2[0])+ny*(a[1]-center2[1])
            halfplanes.append((nx,ny,bound))
    best_radius,best_dirs=0.,None
    # Поиск ориентации посадочного профиля (без добавления рёбер).
    for step in range(120):
        angle=phase+2*math.pi*step/(m*120)
        directions=[(math.cos(angle+2*math.pi*j/m),math.sin(angle+2*math.pi*j/m)) for j in range(m)]
        limit=min(bound/max(nx*x+ny*y for x,y in directions) for nx,ny,bound in halfplanes)
        if limit>best_radius:
            best_radius,best_dirs=limit,directions
    if best_dirs is None:
        raise ValueError('Не удалось вписать посадочный профиль.')
    seat_radius=.98*best_radius
    seat=[(center2[0]+seat_radius*x,center2[1]+seat_radius*y) for x,y in best_dirs]
    # Короткие входные фаски, центральная часть строго прямая.
    z1,z2=.12*h,.88*h
    first,last=len(vertices),len(vertices)+m
    vertices.extend([[x,y,z,1] for z in (z1,z2) for x,y in seat])

    caps=annulus_triangles(outer,inner)
    faces=[(a,c,b) for a,b,c in caps]+[(a+k,b+k,c+k) for a,b,c in caps]
    for j in range(2*n):
        a,b=j,(j+1)%(2*n)
        faces.extend([(a,b,b+k),(a,b+k,a+k)])

    # Триангулируем входные кольца в проекции Oxy и поднимаем их
    # внутренние кромки по Z. Проекции фасок не заходят в канал.
    for entry,entry_start,seat_start,front in ((inner,2*n,first,True),(rear_inner,k+2*n,last,False)):
        ids=list(range(entry_start,entry_start+m))+list(range(seat_start,seat_start+m))
        for a,b,c in annulus_triangles(entry,seat):
            x,y,z=ids[a],ids[b],ids[c]
            faces.append((x,z,y) if front else (x,y,z))
    # Две копланарные треугольные грани на каждую ровную стенку паза.
    for j in range(m):
        a,b=first+j,first+(j+1)%m
        faces.extend([(a,b+m,b),(a,a+m,b+m)])
    pin_diameter=math.floor(2*seat_radius*math.cos(math.pi/m)*.98*100)/100
    description=f'Seed={seed} | N={n}, M={m} | Rout={ro:.0f}, Rin={ri:.1f}, r={rh:.1f}\nΔx={dx:.1f}, Δy={dy:.1f}, H={h:.1f}, α={twist:.1f}°, k={taper:.3f}\nПрямой паз: Ø впис. {pin_diameter:.2f} | длина {z2-z1:.2f}'
    return vertices,faces,edges_from_faces(faces),description


def matching_shaft(vertices):
    """Отдельная контрольная призма, проходящая через весь прямой паз."""
    h=max(v[2] for v in vertices)
    z1=min(v[2] for v in vertices if v[2]>0)
    ring=[p for p in vertices if p[2]==z1]
    m=len(ring)
    cx=sum(p[0] for p in ring)/m
    cy=sum(p[1] for p in ring)/m
    vs=[[cx+.98*(x-cx),cy+.98*(y-cy),z,1] for z in (-.40*h,1.40*h) for x,y,_,_ in ring]
    fs=[]
    for j in range(m):
        a,b=j,(j+1)%m
        fs.extend([(a,b,b+m),(a,b+m,a+m)])
    for j in range(1,m-1):
        fs.extend([(0,j+1,j),(m,m+j,m+j+1)])
    return vs,fs


def diagnostics(vertices,faces,edges):
    area = sum(norm(cross(sub(vertices[b],vertices[a]),sub(vertices[c],vertices[a])))/2 for a,b,c in faces)
    incidence = Counter(tuple(sorted((a,b))) for i,j,k in faces for a,b in ((i,j),(j,k),(k,i)))
    chi = len(vertices)-len(edges)+len(faces)
    return chi,area,bool(incidence) and all(v==2 for v in incidence.values())


# Отсечение в однородных координатах ДО деления на w: шесть плоскостей NDC.
PLANES = ((0,1),(0,-1),(1,1),(1,-1),(2,1),(2,-1))


def clip_polygon(poly):
    for axis,sign in PLANES:
        if not poly: break
        result = []
        prev = poly[-1]
        dp = prev[3]+sign*prev[axis]
        for cur in poly:
            dc = cur[3]+sign*cur[axis]
            if (dp>=0) != (dc>=0):
                t = dp/(dp-dc)
                result.append([prev[i]+t*(cur[i]-prev[i]) for i in range(4)])
            if dc>=0: result.append(cur)
            prev,dp = cur,dc
        poly = result
    return poly


def clip_line(a,b):
    lo,hi = 0.,1.
    for axis,sign in PLANES:
        da,db = a[3]+sign*a[axis],b[3]+sign*b[axis]
        if da<0 and db<0: return None
        if (da<0) != (db<0):
            t = da/(da-db)
            if da<0: lo=max(lo,t)
            else: hi=min(hi,t)
    if lo>hi: return None
    return [[a[i]+t*(b[i]-a[i]) for i in range(4)] for t in (lo,hi)]


def screen(v,w,h):
    # Честное перспективное деление на однородную координату.
    x,y,z = (v[i]/v[3] for i in range(3))
    return ((x+1)*w/2,(1-y)*h/2,z)


def raster_triangle(rgb,depth,a,b,c,color):
    # NumPy используется ТОЛЬКО для массивов пикселей и пакетного обхода пикселей.
    # Алгоритм растеризации, барицентрические координаты и Z-тест — собственные.
    h,w = depth.shape
    x0=max(0,math.floor(min(a[0],b[0],c[0]))); x1=min(w-1,math.ceil(max(a[0],b[0],c[0])))
    y0=max(0,math.floor(min(a[1],b[1],c[1]))); y1=min(h-1,math.ceil(max(a[1],b[1],c[1])))
    if x0>x1 or y0>y1: return
    den=orient(a,b,c)
    if abs(den)<1e-10: return
    x=np.arange(x0,x1+1)[None,:]+.5; y=np.arange(y0,y1+1)[:,None]+.5
    wa=((c[0]-b[0])*(y-b[1])-(c[1]-b[1])*(x-b[0]))/den
    wb=((a[0]-c[0])*(y-c[1])-(a[1]-c[1])*(x-c[0]))/den
    wc=1-wa-wb
    z=wa*a[2]+wb*b[2]+wc*c[2]
    region=depth[y0:y1+1,x0:x1+1]
    mask=(wa>=-1e-9)&(wb>=-1e-9)&(wc>=-1e-9)&(z<region)
    region[mask]=z[mask]
    rgb[y0:y1+1,x0:x1+1][mask]=color


def render_solid(vertices,faces,pv,eye,light,mirrored,w,h,shaft_start=None):
    rgb=np.empty((h,w,3),dtype=np.uint8); rgb[:]=(20,29,43)
    depth=np.full((h,w),np.inf)
    clip=[mv(pv,v) for v in vertices]
    for a,b,c in faces:
        if mirrored: b,c=c,b
        p,q,r=vertices[a],vertices[b],vertices[c]
        normal=cross(sub(q,p),sub(r,p))
        if norm(normal)<1e-10 or dot(normal,sub(eye,p))<=0: continue
        normal=unit(normal)
        mid=[(p[i]+q[i]+r[i])/3 for i in range(3)]
        direction=sub(light,mid)
        diffuse=max(0,dot(normal,unit(direction))) if norm(direction)>1e-12 else 0
        bright=.20+.80*diffuse
        base=(229,170,75) if shaft_start is not None and min(a,b,c)>=shaft_start else (85,189,239)
        color=tuple(round(v*bright) for v in base)
        polygon=clip_polygon([clip[a],clip[b],clip[c]])
        pixels=[screen(v,w,h) for v in polygon]
        for j in range(1,len(pixels)-1):
            raster_triangle(rgb,depth,pixels[0],pixels[j],pixels[j+1],color)
    return rgb,depth

ADVANCED = True
try:
    import numpy as np
except ImportError:
    raise SystemExit("Установите NumPy: python -m pip install numpy")

class LabApp:
    def __init__(self,root):
        self.root=root
        root.title('Лабораторная №6 — '+('вариант 10А' if ADVANCED else 'общий вариант'))
        root.geometry('1250x830'); root.minsize(850,600)
        self.model=identity(); self.yaw=-.95; self.pitch=.90; self.zoom=1.; self.drag=None
        self.job=None; self.photo=None
        self.seed=tk.StringVar(value='42'); self.wire=tk.BooleanVar(value=not ADVANCED)
        self.show_shaft=tk.BooleanVar(value=False)
        self.status=tk.StringVar(); self.description=tk.StringVar(); self.matrix_text=tk.StringVar()
        self.groups={}
        sidebar=ttk.Frame(root,padding=8); sidebar.pack(side='left',fill='y')
        # Прокручиваемая панель, чтобы все кнопки были доступны на малых экранах.
        fixed=ttk.Frame(sidebar,padding=(3,5,3,0)); fixed.pack(side='bottom',fill='x')
        scroll=tk.Canvas(sidebar,width=318,highlightthickness=0)
        bar=ttk.Scrollbar(sidebar,orient='vertical',command=scroll.yview)
        scroll.configure(yscrollcommand=bar.set); bar.pack(side='right',fill='y'); scroll.pack(side='left',fill='both',expand=True)
        panel=ttk.Frame(scroll,padding=(3,3,7,3)); win=scroll.create_window((0,0),window=panel,anchor='nw')
        panel.bind('<Configure>',lambda e:scroll.configure(scrollregion=scroll.bbox('all')))
        scroll.bind('<Configure>',lambda e:scroll.itemconfigure(win,width=e.width))
        ttk.Label(panel,text='ЛАБОРАТОРНАЯ №6',font=('Arial',15,'bold')).pack(anchor='w',pady=(0,5))
        if ADVANCED:
            row=ttk.Frame(panel); row.pack(fill='x',pady=3)
            ttk.Label(row,text='Seed').pack(side='left'); ttk.Entry(row,textvariable=self.seed,width=12).pack(side='left',padx=5)
            ttk.Button(row,text='Сгенерировать',command=self.generate).pack(side='left')
        ttk.Label(panel,textvariable=self.description,wraplength=300,justify='left').pack(anchor='w',pady=4)
        self.fields(panel,'Перенос Δx, Δy, Δz','move',('X','Y','Z'),(20,0,0),lambda v:translation(*v))
        self.fields(panel,'Масштабирование Sx, Sy, Sz','scale',('X','Y','Z'),(1.2,1.2,1.2),self.make_scale)
        self.fields(panel,'Поворот вокруг Ox, Oy, Oz (°)','euler',('X','Y','Z'),(15,25,0),self.make_euler)
        axis=ttk.LabelFrame(panel,text='Произвольная ось P1 → P2',padding=5); axis.pack(fill='x',pady=4)
        self.groups['p1']=self.entries(axis,('X₁','Y₁','Z₁'),(25,0,0))
        self.groups['p2']=self.entries(axis,('X₂','Y₂','Z₂'),(25,50,100))
        self.groups['angle']=self.entries(axis,('Угол °',),(30,))
        ttk.Button(axis,text='Вращать вокруг P1P2',command=lambda:self.apply(self.make_axis())).pack(fill='x',pady=3)
        ttk.Button(axis,text='Показать заданную ось',command=self.refresh_axis).pack(fill='x')
        for var in self.groups['p1']+self.groups['p2']:
            var.trace_add('write',lambda *_:self.schedule())
        if ADVANCED:
            light=ttk.LabelFrame(panel,text='Точечный источник света (мир)',padding=5); light.pack(fill='x',pady=4)
            self.groups['light']=self.entries(light,('X','Y','Z'),(260,-280,350))
            ttk.Button(light,text='Обновить освещение',command=self.refresh_light).pack(fill='x',pady=2)
            ttk.Checkbutton(panel,text='Каркас вместо заливки',variable=self.wire,command=self.schedule).pack(anchor='w')
            ttk.Checkbutton(panel,text='Показать посадочную деталь',variable=self.show_shaft,command=self.schedule).pack(anchor='w')
        ttk.Button(panel,text='Сброс преобразований',command=self.reset).pack(fill='x',pady=3)
        ttk.Button(panel,text='Вписать модель / сброс камеры',command=self.fit_camera).pack(fill='x',pady=3)
        ttk.Button(panel,text='Вид вдоль оси Z (отверстие)',command=self.axial_view).pack(fill='x',pady=3)
        ttk.Label(fixed,text='Итоговая матрица M (4×4)',font=('Arial',10,'bold')).pack(anchor='w',pady=(6,2))
        ttk.Label(fixed,textvariable=self.matrix_text,font=('Courier',10),justify='left').pack(anchor='w')
        ttk.Label(fixed,textvariable=self.status,wraplength=300,justify='left').pack(anchor='w',pady=6)
        ttk.Label(panel,text='ЛКМ: орбита • Колесо: приближение\nОсь P1P2 — жёлтый пунктир.\nПреобразования применяются последовательно.',wraplength=300).pack(anchor='w')
        views=ttk.Frame(root,padding=5); views.pack(side='right',fill='both',expand=True)
        for i in range(2): views.columnconfigure(i,weight=1,uniform='view'); views.rowconfigure(i,weight=1,uniform='view')
        self.canvases=[]
        for i,title in enumerate(('Перспектива • 3D','Oxy • вид спереди','Oxz • вид сверху','Oyz • вид сбоку')):
            frame=ttk.LabelFrame(views,text=title,padding=2); frame.grid(row=i//2,column=i%2,sticky='nsew',padx=3,pady=3)
            canvas=tk.Canvas(frame,background='#141d2b',highlightthickness=0); canvas.pack(fill='both',expand=True)
            canvas.bind('<Configure>',lambda e:self.schedule()); self.canvases.append(canvas)
        main=self.canvases[0]
        main.bind('<ButtonPress-1>',self.press); main.bind('<B1-Motion>',self.motion); main.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None))
        main.bind('<MouseWheel>',lambda e:self.wheel(1 if e.delta>0 else -1)); main.bind('<Button-4>',lambda e:self.wheel(1)); main.bind('<Button-5>',lambda e:self.wheel(-1))
        self.generate()

    def entries(self,parent,labels,defaults):
        row=ttk.Frame(parent); row.pack(fill='x',pady=2); vars=[]
        for label,value in zip(labels,defaults):
            ttk.Label(row,text=label).pack(side='left',padx=(1,2))
            v=tk.StringVar(value=str(value)); vars.append(v)
            ttk.Entry(row,textvariable=v,width=7).pack(side='left',padx=(0,4))
        return vars

    def fields(self,parent,title,key,labels,defaults,fn):
        group=ttk.LabelFrame(parent,text=title,padding=5); group.pack(fill='x',pady=3)
        self.groups[key]=self.entries(group,labels,defaults)
        ttk.Button(group,text='Применить',command=lambda:self.apply_fields(key,fn)).pack(fill='x')

    def values(self,key):
        v=[float(x.get().strip().replace(',','.')) for x in self.groups[key]]
        if not all(math.isfinite(x) and abs(x)<=1e7 for x in v): raise ValueError('Введите конечные числа (по модулю не более 10⁷).')
        return v

    def make_scale(self,v):
        if any(abs(x)<1e-8 for x in v): raise ValueError('Масштаб не может быть нулевым: поверхность вырождается.')
        return scaling(*v)

    def make_euler(self,v):
        axes=([1,0,0],[0,1,0],[0,0,1]); result=identity()
        for a,t in zip(axes,v): result=mm(rotation([0,0,0],a,t),result)
        return result

    def make_axis(self):
        try: return rotation(self.values('p1'),self.values('p2'),self.values('angle')[0])
        except ValueError as e: messagebox.showerror('Некорректная ось',str(e)); return None

    def apply_fields(self,key,fn):
        try: self.apply(fn(self.values(key)))
        except ValueError as e: messagebox.showerror('Ошибка ввода',str(e))

    def apply(self,a):
        if a is None: return
        new=mm(a,self.model)
        if any(not math.isfinite(x) or abs(x)>1e12 for row in new for x in row) or abs(det3(new))<1e-15:
            messagebox.showerror('Ошибка','Преобразование вырождено или слишком велико.'); return
        self.model=new; self.schedule()

    def refresh_axis(self):
        try: unit(sub(self.values('p2'),self.values('p1'))); self.schedule()
        except ValueError as e: messagebox.showerror('Ошибка оси',str(e))

    def refresh_light(self):
        try: self.values('light'); self.schedule()
        except ValueError as e: messagebox.showerror('Ошибка света',str(e))

    def generate(self):
        try:
            self.vertices,self.faces,self.edges,desc=gear_mesh(int(self.seed.get())) if ADVANCED else letter_mesh()
        except ValueError as e: messagebox.showerror('Ошибка генерации',str(e)); return
        self.description.set(desc); self.reset()

    def reset(self):
        self.model=identity(); self.fit_camera()

    def fit_camera(self):
        verts=[mv(self.model,v) for v in self.vertices]; c=center(verts)
        self.radius=max(1e-6,max(norm(sub(v,c)) for v in verts)); self.yaw=-.95; self.pitch=.90; self.zoom=1.; self.schedule()

    def axial_view(self):
        self.pitch=math.radians(89); self.zoom=0.85; self.schedule()

    def press(self,e): self.drag=(e.x,e.y)

    def motion(self,e):
        if self.drag is None: return
        x,y=self.drag; self.yaw-=(e.x-x)*.008; self.pitch=max(-1.5,min(1.5,self.pitch+(e.y-y)*.008)); self.drag=(e.x,e.y); self.schedule()

    def wheel(self,d): self.zoom=max(.08,min(30,self.zoom*(.88 if d>0 else 1/.88))); self.schedule()

    def schedule(self):
        if self.job is None: self.job=self.root.after(16,self.redraw)

    def redraw(self):
        self.job=None
        if not hasattr(self,'vertices'): return
        verts=[mv(self.model,v) for v in self.vertices]; c=center(verts)
        self.matrix_text.set('\n'.join(' '.join(f'{v:8.3g}' for v in row) for row in self.model))
        msg=f'V = {len(verts)}   E = {len(self.edges)}'
        if ADVANCED:
            chi,area,closed=diagnostics(verts,self.faces,self.edges)
            msg+=f'   F = {len(self.faces)}\nV − E + F = {chi}  '+('OK' if chi==0 and closed else 'ОШИБКА')+f'\nРёбра замкнуты: {"да" if closed else "нет"}\nПлощадь: {area:.3f}'
        msg+='\nСреднее вершин: '+', '.join(f'{v:.3f}' for v in c)
        self.status.set(msg)
        for canvas,axes in zip(self.canvases[1:],((0,1),(0,2),(1,2))): self.ortho(canvas,verts,axes)
        self.draw_perspective(self.canvases[0],verts,c)

    def ortho(self,canvas,verts,axes):
        canvas.delete('all'); w,h=canvas.winfo_width(),canvas.winfo_height()
        if w<10 or h<10: return
        a,b=axes; labels='XYZ'; ca=(min(v[a] for v in verts)+max(v[a] for v in verts))/2; cb=(min(v[b] for v in verts)+max(v[b] for v in verts))/2
        span_a=max(v[a] for v in verts)-min(v[a] for v in verts); span_b=max(v[b] for v in verts)-min(v[b] for v in verts)
        s=min((w-55)/max(span_a,1e-8),(h-55)/max(span_b,1e-8)); s=max(s,1e-12)
        def project(x,y): return w/2+(x-ca)*s,h/2-(y-cb)*s
        raw=48/s; exp=10**math.floor(math.log10(raw)); step=next(k*exp for k in (1,2,5,10) if k*exp>=raw)
        xmin,xmax=ca-w/(2*s),ca+w/(2*s); ymin,ymax=cb-h/(2*s),cb+h/(2*s)
        for i in range(math.ceil(xmin/step),math.floor(xmax/step)+1):
            x,_=project(i*step,0); canvas.create_line(x,0,x,h,fill='#29394b'); canvas.create_text(x+3,h-10,text=f'{i*step:g}',fill='#8b9bb1',anchor='w',font=('Arial',8))
        for i in range(math.ceil(ymin/step),math.floor(ymax/step)+1):
            _,y=project(0,i*step); canvas.create_line(0,y,w,y,fill='#29394b'); canvas.create_text(4,y-3,text=f'{i*step:g}',fill='#8b9bb1',anchor='sw',font=('Arial',8))
        ox,oy=project(0,0); colors=('#f27777','#78d89b','#79acff')
        if 0<=oy<=h: canvas.create_line(0,oy,w-8,oy,fill=colors[a],width=2,arrow='last')
        if 0<=ox<=w: canvas.create_line(ox,h,ox,8,fill=colors[b],width=2,arrow='last')
        canvas.create_text(w-12,min(h-20,max(12,oy-10)),text=labels[a]+(' (0 вне вида)' if not 0<=oy<=h else ''),fill=colors[a],anchor='e')
        canvas.create_text(min(w-12,max(12,ox+10)),12,text=labels[b],fill=colors[b])
        canvas.create_text(w-6,5,text=f'Шаг: {step:g}',fill='#b5c5d9',anchor='ne')
        p=[project(v[a],v[b]) for v in verts]
        for i,j in self.edges: canvas.create_line(*p[i],*p[j],fill='#79d0f8',width=1 if ADVANCED else 2)

    def draw_perspective(self,canvas,verts,c):
        canvas.delete('all'); w,h=canvas.winfo_width(),canvas.winfo_height()
        if w<10 or h<10: return
        # Орбитальная камера: координаты Eye рассчитываются в настоящем 3D.
        fov=48
        radius=max(1e-6,max(norm(sub(v,c)) for v in verts))
        distance=radius*max(1.15,3.5*self.zoom*max(1,h/w))
        eye=[c[0]+distance*math.cos(self.pitch)*math.cos(self.yaw),c[1]+distance*math.cos(self.pitch)*math.sin(self.yaw),c[2]+distance*math.sin(self.pitch)]
        near=max(1e-9,distance*.005); far=max(near*10,distance+radius*8+norm(c)*2)
        pv=mm(perspective(fov,w/h,near,far),look_at(eye,c,[0,0,1]))
        def line(a,b,color,width=1,dash=None):
            seg=clip_line(mv(pv,list(a[:3])+[1]),mv(pv,list(b[:3])+[1]))
            if seg:
                p,q=[screen(v,w,h) for v in seg]; canvas.create_line(*p[:2],*q[:2],fill=color,width=width,dash=dash)
        def label(p,text,color):
            v=mv(pv,list(p[:3])+[1]);
            if v[3]>0 and all(abs(v[i])<=v[3] for i in range(3)):
                x,y,_=screen(v,w,h); canvas.create_text(x+7,y-7,text=text,fill=color)
        if ADVANCED and not self.wire.get():
            try: light=self.values('light')
            except ValueError: light=[260,-280,350]
            render_verts=verts; render_faces=self.faces; shaft_start=None
            if self.show_shaft.get():
                sv,sf=matching_shaft(self.vertices); shaft_start=len(verts)
                render_verts=verts+[mv(self.model,v) for v in sv]
                render_faces=self.faces+[tuple(i+shaft_start for i in f) for f in sf]
            rgb,_=render_solid(render_verts,render_faces,pv,eye,light,det3(self.model)<0,w,h,shaft_start)
            self.photo=tk.PhotoImage(data=f'P6\n{w} {h}\n255\n'.encode()+rgb.tobytes(),format='PPM')
            canvas.create_image(0,0,image=self.photo,anchor='nw')
        else:
            for i,j in self.edges: line(verts[i],verts[j],'#79d0f8',2 if not ADVANCED else 1)
        # Оси и пунктир являются служебным оверлеем, чтобы были видны сквозь тело.
        length=max(radius*1.35,1); colors=('#f27777','#78d89b','#79acff')
        for i in range(3):
            a=[0.,0.,0.]; b=a.copy(); a[i]=-length*.35; b[i]=length
            line(a,b,colors[i],2); label(b,'XYZ'[i],colors[i])
        try:
            p1,p2=self.values('p1'),self.values('p2'); u=unit(sub(p2,p1)); ext=max(radius*1.7,norm(sub(p2,p1))*.25)
            a=[p1[i]-ext*u[i] for i in range(3)]; b=[p2[i]+ext*u[i] for i in range(3)]
            line(a,b,'#f8d66d',2,(6,5)); label(p1,'P1','#f8d66d'); label(p2,'P2','#f8d66d')
        except ValueError: pass
        canvas.create_text(8,8,anchor='nw',text='3D • '+('Z-буфер / Ламберт' if ADVANCED and not self.wire.get() else 'каркас'),fill='#c5d4e6')


def main():
    root=tk.Tk(); LabApp(root); root.mainloop()


if __name__=='__main__':
    main()
