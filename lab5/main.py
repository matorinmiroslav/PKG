"""Лабораторная работа 5"""
import math
import random
import sys
import time
from pathlib import Path

EPS = 1e-7
BASE = Path(__file__).resolve().parent


def outcode(p, r, eps=EPS):
    x, y = p
    l, b, h, t = r
    return ((1 if x < l - eps else 0) | (2 if x > h + eps else 0) |
            (4 if y < b - eps else 0) | (8 if y > t + eps else 0))


def midpoint_clip(a, b, rect, margin=EPS * 0.001):
    """Двоичное деление: принятие/отбрасывание по кодам, иначе деление пополам."""
    stack = [(a, b, outcode(a, rect, margin), outcode(b, rect, margin))]
    first = last = None
    while stack:
        p, q, cp, cq = stack.pop()
        if cp & cq:
            continue
        if not (cp | cq):
            if first is None:
                first = p
            last = q
            continue
        if max(abs(p[0] - q[0]), abs(p[1] - q[1])) <= EPS:
            for v, c in ((p, cp), (q, cq)):
                if not c:
                    if first is None:
                        first = v
                    last = v
            continue
        m = (p[0] + (q[0] - p[0]) / 2, p[1] + (q[1] - p[1]) / 2)
        cm = outcode(m, rect, margin)
        if m == p or m == q:  # защита от исчерпания точности представления
            for v, c in ((p, cp), (q, cq)):
                if not c:
                    if first is None:
                        first = v
                    last = v
            continue
        # Стек LIFO: левая половина обрабатывается первой.
        stack.append((m, q, cm, cq))
        stack.append((p, m, cp, cm))
    if first is None:
        # Повтор с полной допустимой погрешностью для касаний.
        return midpoint_clip(a, b, rect, EPS) if margin < EPS else None
    l, d, r, u = rect
    def snap(p):
        x, y = p
        return (l if abs(x-l) <= 2*EPS else r if abs(x-r) <= 2*EPS else x,
                d if abs(y-d) <= 2*EPS else u if abs(y-u) <= 2*EPS else y)
    return snap(first), snap(last)


def polygon_normals(poly):
    """Проверка выпуклости и построение единичных внутренних нормалей."""
    if len(poly) < 3:
        raise ValueError('Нужно не менее трёх вершин многоугольника.')
    edges = list(zip(poly, poly[1:] + poly[:1]))
    # Для выпуклой фигуры все вершины лежат с одной стороны каждого ребра.
    sign = 0
    normals = []
    for p, q in edges:
        dx, dy = q[0]-p[0], q[1]-p[1]
        length = math.hypot(dx, dy)
        if length <= EPS:
            raise ValueError('Совпадающие соседние вершины.')
        nx, ny = -dy/length, dx/length
        distances = [nx*(v[0]-p[0]) + ny*(v[1]-p[1]) for v in poly]
        positive = any(s > EPS for s in distances)
        negative = any(s < -EPS for s in distances)
        if positive and negative or not (positive or negative):
            raise ValueError('Многоугольник должен быть выпуклым и невырожденным.')
        side = 1 if positive else -1
        if sign and side != sign:
            raise ValueError('Нарушен порядок обхода вершин.')
        sign = side
        normals.append((p, (side*nx, side*ny)))
    return normals


def cyrus_beck_clip(a, b, normals):
    """P(t)=a+t(b-a); пересечение интервалов всех внутренних полуплоскостей."""
    dx, dy = b[0]-a[0], b[1]-a[1]
    enter, leave = 0.0, 1.0
    tol_t = EPS / max(math.hypot(dx, dy), EPS)
    for (px, py), (nx, ny) in normals:
        w = nx*(a[0]-px) + ny*(a[1]-py)
        d = nx*dx + ny*dy
        if abs(d) <= EPS:
            if w < -EPS:
                return None
            continue
        t = -w/d
        if d > EPS:
            enter = max(enter, t)
        else:
            leave = min(leave, t)
        if enter > leave + tol_t:
            return None
    if enter > leave:
        enter = leave = min(1.0, max(0.0, (enter + leave)/2))
    return ((a[0]+enter*dx, a[1]+enter*dy), (a[0]+leave*dx, a[1]+leave*dy))


def aabb_reject(a, b, rect):
    # Общий бит двух концов означает, что весь AABB вне окна.
    return bool(outcode(a, rect) & outcode(b, rect))


def cohen_sutherland(a, b, rect, stats):
    l, d, r, u = rect
    for _ in range(16):
        ca, cb = outcode(a, rect), outcode(b, rect)
        if not (ca | cb):
            return a, b
        if ca & cb:
            return None
        c = ca or cb
        x, y = a
        dx, dy = b[0]-x, b[1]-y
        if c & 12:
            if abs(dy) <= EPS:
                return None
            boundary = u if c & 8 else d
            p = (x + dx*(boundary-y)/dy, boundary)
        else:
            if abs(dx) <= EPS:
                return None
            boundary = r if c & 2 else l
            p = (boundary, y + dy*(boundary-x)/dx)
        stats[0] += 1
        stats[1] += 1
        if ca:
            a = p
        else:
            b = p
    raise ArithmeticError('Не удалось завершить отсечение.')


def liang_barsky(a, b, rect, stats):
    l, d, r, u = rect
    x, y = a
    dx, dy = b[0]-x, b[1]-y
    enter, leave = 0.0, 1.0
    tol = EPS / max(math.hypot(dx, dy), EPS)
    stats[1] += 1
    for p, q in ((-dx, x-l), (dx, r-x), (-dy, y-d), (dy, u-y)):
        if abs(p) <= EPS:
            if q < -EPS:
                return None
            continue
        t = q/p
        stats[1] += 1
        if p < -EPS:
            enter = max(enter, t)
        else:
            leave = min(leave, t)
        if enter > leave + tol:
            return None
    if enter > leave:
        enter = leave = min(1.0, max(0.0, (enter+leave)/2))
        stats[1] += 1
    stats[0] += 4
    return ((x+enter*dx, y+enter*dy), (x+leave*dx, y+leave*dy))


def read_input(path):
    rows = [line.split('#', 1)[0].split() for line in Path(path).read_text(encoding='utf-8-sig').splitlines()]
    rows = [row for row in rows if row]
    if not rows or len(rows[0]) != 1:
        raise ValueError('Первая строка — количество отрезков.')
    n = int(rows[0][0])
    if n < 0 or len(rows) < n+2:
        raise ValueError('Неверное количество отрезков.')
    def numbers(row, size):
        if len(row) != size:
            raise ValueError(f'Ожидается {size} чисел в строке.')
        vals = tuple(map(float, row))
        if not all(map(math.isfinite, vals)) or any(abs(v) > 1e8 for v in vals):
            raise ValueError('Координаты должны быть конечными, в пределах ±10⁸.')
        return vals
    segments = []
    for row in rows[1:n+1]:
        x, y, X, Y = numbers(row, 4)
        segments.append(((x, y), (X, Y)))
    rect = numbers(rows[n+1], 4)
    if rect[2]-rect[0] <= EPS or rect[3]-rect[1] <= EPS:
        raise ValueError('Неверные границы прямоугольника.')
    tail = rows[n+2:]
    if tail:
        if len(tail[0]) != 1:
            raise ValueError('После окна ожидается число вершин.')
        m = int(tail[0][0])
        if m < 3 or len(tail) != m+1:
            raise ValueError('Неверное количество вершин.')
        poly = [numbers(row, 2) for row in tail[1:]]
    else:
        l, d, r, u = rect
        poly = [(l,d), (r,d), (r,u), (l,u)]
    polygon_normals(poly)
    return segments, rect, poly


def self_test():
    rect = (0, 0, 10, 10)
    normals = polygon_normals([(0,0), (10,0), (10,10), (0,10)])
    cases = [
        ('inside', (2,2), (8,8), ((2,2),(8,8))),
        ('outside', (-3,1), (-1,8), None),
        ('horizontal', (-5,5), (15,5), ((0,5),(10,5))),
        ('vertical', (5,-5), (5,15), ((5,0),(5,10))),
        ('boundary', (-2,0), (12,0), ((0,0),(10,0))),
        ('point at corner', (0,0), (0,0), ((0,0),(0,0))),
        ('point outside', (-1,0), (-1,0), None),
        ('corner touch', (-5,5), (5,-5), ((0,0),(0,0))),
        ('diagonal', (-3,-3), (12,12), ((0,0),(10,10))),
        ('reverse', (15,5), (-5,5), ((10,5),(0,5))),
        ('parallel outside', (-3,-1), (12,-1), None),
    ]
    def same(got, expected):
        if expected is None:
            return got is None
        return got is not None and all(math.dist(p,q) <= 5*EPS for p,q in zip(got,expected))
    methods = [lambda a,b: midpoint_clip(a,b,rect), lambda a,b: cyrus_beck_clip(a,b,normals),
               lambda a,b: cohen_sutherland(a,b,rect,[0,0]), lambda a,b: liang_barsky(a,b,rect,[0,0])]
    for name,a,b,expected in cases:
        for f in methods:
            got = f(a,b)
            assert same(got,expected), (name,got,expected)
        print('OK:', name)
    triangle = [(0,0),(10,0),(5,10)]
    for poly in (triangle, triangle[::-1]):
        got = cyrus_beck_clip((-2,5),(12,5),polygon_normals(poly))
        assert same(got, ((2.5,5),(7.5,5))), got
    rng = random.Random(12)
    for _ in range(2000):
        a = (rng.uniform(-20,20),rng.uniform(-20,20))
        b = (rng.uniform(-20,20),rng.uniform(-20,20))
        ref = liang_barsky(a,b,rect,[0,0])
        assert same(midpoint_clip(a,b,rect),ref), (a,b,ref)
        assert same(cyrus_beck_clip(a,b,normals),ref), (a,b,ref)
    print('OK: triangle CW/CCW; 2000 random segments; all tests passed.')


def benchmark(n=500_000):
    rect = (-3,-2,3,2)
    for method in (cohen_sutherland, liang_barsky):
        rng = random.Random(12)
        stats = [0,0]
        accepted = rejected = 0
        start = time.perf_counter()
        for _ in range(n):
            x,y = rng.uniform(-20,20), rng.uniform(-20,20)
            a, b = (x,y), (x+rng.uniform(-6,6),y+rng.uniform(-6,6))
            if aabb_reject(a,b,rect):
                rejected += 1
                continue
            accepted += method(a,b,rect,stats) is not None
        print(f'{method.__name__}: n={n}, AABB={rejected}, visible={accepted}, '
              f'multiplications={stats[0]}, divisions={stats[1]}, time={time.perf_counter()-start:.3f}s')


def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    root = tk.Tk()
    root.title('Лабораторная работа 5 — вариант 12')
    root.geometry('1050x720')
    root.minsize(720, 480)
    segments, rect, poly = read_input(BASE/'input.txt')
    mode = tk.StringVar(value='rect')
    show = tk.BooleanVar(value=True)
    status = tk.StringVar()
    scale = 40.0
    center = (0.,0.)
    drag = None
    toolbar = ttk.Frame(root, padding=8)
    toolbar.pack(fill='x')
    ttk.Radiobutton(toolbar,text='Средняя точка',variable=mode,value='rect',command=lambda: redraw()).pack(side='left')
    ttk.Radiobutton(toolbar,text='Сайрус — Бек',variable=mode,value='poly',command=lambda: redraw()).pack(side='left',padx=10)
    ttk.Checkbutton(toolbar,text='Показать результат',variable=show,command=lambda: redraw()).pack(side='left')
    ttk.Button(toolbar,text='Открыть файл',command=lambda: load()).pack(side='right')
    ttk.Button(toolbar,text='Сброс',command=lambda: reset()).pack(side='right',padx=6)
    #ttk.Label(root,text='Серый — исходные отрезки   |   Синий — окно   |   Зелёный — видимая часть',padding=(10,3)).pack(anchor='w')
    #ttk.Label(root,text='ЛКМ: перемещение окна или конца отрезка; ПКМ: панорама; колесо: масштаб.',padding=(10,3)).pack(anchor='w')
    canvas = tk.Canvas(root,bg='#ffffff',highlightthickness=0)
    canvas.pack(fill='both',expand=True,padx=10,pady=5)
    ttk.Label(root,textvariable=status,padding=10).pack(anchor='w')

    def xy(p):
        return (canvas.winfo_width()/2 + (p[0]-center[0])*scale,
                canvas.winfo_height()/2 - (p[1]-center[1])*scale)
    def world(x,y):
        return (center[0]+(x-canvas.winfo_width()/2)/scale,
                center[1]-(y-canvas.winfo_height()/2)/scale)
    def line(a,b,**kw):
        canvas.create_line(*xy(a),*xy(b),**kw)
    def point(p,color,r=3):
        x,y = xy(p)
        canvas.create_oval(x-r,y-r,x+r,y+r,fill=color,outline='')
    def redraw(event=None):
        canvas.delete('all')
        w,h = canvas.winfo_width(),canvas.winfo_height()
        l,t = world(0,0)
        r,b = world(w,h)
        target = 55/scale
        base = 10**math.floor(math.log10(target))
        step = next(v*base for v in (1,2,5,10) if v*base >= target)
        for i in range(math.ceil(l/step),math.floor(r/step)+1):
            x=i*step
            line((x,b),(x,t),fill='#e7eaf0')
            sx,sy=xy((x,0))
            if i:
                canvas.create_text(sx+3,max(10,min(h-10,sy+13)),text=f'{x:.6g}',anchor='w',fill='#586474')
        for i in range(math.ceil(b/step),math.floor(t/step)+1):
            y=i*step
            line((l,y),(r,y),fill='#e7eaf0')
            sx,sy=xy((0,y))
            if i:
                canvas.create_text(max(15,min(w-15,sx-5)),sy-3,text=f'{y:.6g}',anchor='e',fill='#586474')
        line((l,0),(r,0),fill='#586474',width=2,arrow='last')
        line((0,b),(0,t),fill='#586474',width=2,arrow='last')
        sx,sy=xy((0,0))
        canvas.create_text(sx+9,sy+12,text='0',fill='#586474')
        canvas.create_text(w-12,max(12,min(h-12,sy-12)),text='X')
        canvas.create_text(max(12,min(w-12,sx+12)),12,text='Y')
        is_rect = mode.get()=='rect'
        if is_rect:
            l0,b0,r0,t0=rect
            shape=[(l0,b0),(r0,b0),(r0,t0),(l0,t0)]
            clip=lambda a,b: midpoint_clip(a,b,rect)
        else:
            shape=poly
            normals=polygon_normals(poly)
            clip=lambda a,b: cyrus_beck_clip(a,b,normals)
        canvas.create_polygon(*[v for p in shape for v in xy(p)],fill='#edf5ff',outline='',stipple='gray25')
        for a,b in segments:
            line(a,b,fill='#939ba7',width=2,dash=(5,3))
            point(a,'#939ba7'); point(b,'#939ba7')
        canvas.create_polygon(*[v for p in shape for v in xy(p)],fill='',outline='#2463bd',width=3)
        visible=0
        if show.get():
            for a,b in segments:
                result=clip(a,b)
                if result is not None:
                    visible+=1
                    p,q=result
                    if math.dist(p,q)<=EPS:
                        point(p,'#128044',5)
                    else:
                        line(p,q,fill='#128044',width=4)
                        point(p,'#128044'); point(q,'#128044')
        status.set(f'Отрезков: {len(segments)}   |   Видимых: {visible if show.get() else "—"}   |   Масштаб: {scale:.1f} пикс./ед.   |   ε = 10⁻⁷')

    def fit():
        nonlocal scale,center
        pts=[p for seg in segments for p in seg]+poly+[(rect[0],rect[1]),(rect[2],rect[3])]
        xmin,xmax=min(p[0] for p in pts),max(p[0] for p in pts)
        ymin,ymax=min(p[1] for p in pts),max(p[1] for p in pts)
        center=((xmin+xmax)/2,(ymin+ymax)/2)
        scale=max(1e-7,min(1e7,0.8*min(max(100,canvas.winfo_width())/max(xmax-xmin,EPS),max(100,canvas.winfo_height())/max(ymax-ymin,EPS))))
    def load(path=None):
        nonlocal segments,rect,poly
        if path is None:
            path=filedialog.askopenfilename(filetypes=[('Текстовые файлы','*.txt'),('Все файлы','*')])
        if not path:
            return
        try:
            new_segments,new_rect,new_poly=read_input(path)
            if len(new_segments)>10000:
                raise ValueError('Для интерактивного просмотра — не более 10 000 отрезков. Для 500 000 используйте --benchmark.')
            segments,rect,poly=new_segments,new_rect,new_poly
            fit(); redraw()
        except (ValueError,OSError) as exc:
            messagebox.showerror('Ошибка чтения',str(exc))
    def reset():
        load(BASE/'input.txt')
    def down(event):
        nonlocal drag
        for i,seg in enumerate(segments):
            for j,p in enumerate(seg):
                if math.dist(xy(p),(event.x,event.y))<=8:
                    drag=('endpoint',i,j); return
        p=world(event.x,event.y)
        inside=not outcode(p,rect) if mode.get()=='rect' else all(nx*(p[0]-q[0])+ny*(p[1]-q[1])>=-EPS for q,(nx,ny) in polygon_normals(poly))
        if inside:
            drag=('window',p)
    def move(event):
        nonlocal drag,rect,poly
        if drag is None: return
        p=world(event.x,event.y)
        if drag[0]=='endpoint':
            _,i,j=drag
            a,b=segments[i]
            segments[i]=(p,b) if j==0 else (a,p)
        elif drag[0]=='window':
            old=drag[1]; dx,dy=p[0]-old[0],p[1]-old[1]
            if mode.get()=='rect':
                rect=(rect[0]+dx,rect[1]+dy,rect[2]+dx,rect[3]+dy)
            else:
                poly=[(x+dx,y+dy) for x,y in poly]
            drag=('window',p)
        redraw()
    def up(event):
        nonlocal drag
        drag=None
    def pan_down(event):
        nonlocal drag
        drag=('pan',event.x,event.y)
    def pan_move(event):
        nonlocal drag,center
        if drag and drag[0]=='pan':
            center=(center[0]-(event.x-drag[1])/scale,center[1]+(event.y-drag[2])/scale)
            drag=('pan',event.x,event.y); redraw()
    def zoom(event):
        nonlocal scale,center
        before=world(event.x,event.y)
        factor=1.15 if getattr(event,'num',0)==4 or getattr(event,'delta',0)>0 else 1/1.15
        scale=max(1e-7,min(1e7,scale*factor))
        after=world(event.x,event.y)
        center=(center[0]+before[0]-after[0],center[1]+before[1]-after[1]); redraw()
    for event,handler in [('<Configure>',redraw),('<Button-1>',down),('<B1-Motion>',move),('<ButtonRelease-1>',up),('<Button-3>',pan_down),('<B3-Motion>',pan_move),('<ButtonRelease-3>',up),('<MouseWheel>',zoom),('<Button-4>',zoom),('<Button-5>',zoom)]:
        canvas.bind(event,handler)
    root.update_idletasks(); fit(); redraw(); root.mainloop()


if __name__ == '__main__':
    if '--test' in sys.argv:
        self_test()
    elif '--benchmark' in sys.argv:
        benchmark()
    else:
        gui()
