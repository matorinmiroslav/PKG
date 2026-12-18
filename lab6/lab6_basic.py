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



ADVANCED = False

class LabApp:
    def __init__(self,root):
        self.root=root
        root.title('Лабораторная №6 — '+('вариант 10А' if ADVANCED else 'общий вариант'))
        root.geometry('1250x830'); root.minsize(850,600)
        self.model=identity(); self.yaw=-.95; self.pitch=.55; self.zoom=1.; self.drag=None
        self.job=None; self.photo=None
        self.seed=tk.StringVar(value='42'); self.wire=tk.BooleanVar(value=not ADVANCED)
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
        ttk.Button(panel,text='Сброс преобразований',command=self.reset).pack(fill='x',pady=3)
        ttk.Button(panel,text='Вписать модель / сброс камеры',command=self.fit_camera).pack(fill='x',pady=3)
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
        self.radius=max(1e-6,max(norm(sub(v,c)) for v in verts)); self.yaw=-.95; self.pitch=.55; self.zoom=1.; self.schedule()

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
        fov=48; distance=self.radius*3.5*self.zoom*max(1,h/w)
        eye=[c[0]+distance*math.cos(self.pitch)*math.cos(self.yaw),c[1]+distance*math.cos(self.pitch)*math.sin(self.yaw),c[2]+distance*math.sin(self.pitch)]
        radius=max(self.radius,max(norm(sub(v,c)) for v in verts)); near=max(1e-9,distance*.005); far=max(near*10,distance+radius*8+norm(c)*2)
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
            rgb,_=render_solid(verts,self.faces,pv,eye,light,det3(self.model)<0,w,h)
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
