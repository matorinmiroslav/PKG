import math
import random
import time
import argparse
import functools
import json
import platform
import statistics
import subprocess
import timeit
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
import matplotlib.pyplot as plt


class VirtualGrid:
    """Хранит двумерную матрицу интенсивностей пикселей (от 0.0 до 1.0)."""

    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        self.grid = [[0.0] * width for _ in range(height)]

    def clear(self):
        for y in range(self.height):
            row = self.grid[y]
            for x in range(self.width):
                row[x] = 0.0

    def set_pixel(self, x: int, y: int, intensity: float = 1.0):
        """Реализация интерфейса IRasterTarget.SetPixel(x, y, intensity)."""
        if 0 <= x < self.width and 0 <= y < self.height:
            if intensity > self.grid[y][x]:
                self.grid[y][x] = min(1.0, max(0.0, intensity))


class RasterEngine:
    """Статические методы растеризации, работающие исключительно через target.set_pixel."""

    @staticmethod
    def step_by_step_line(x0: int, y0: int, x1: int, y1: int, target: VirtualGrid):
        """1. Пошаговый алгоритм (с плавающей точкой, все 8 октантов)."""
        dx = x1 - x0
        dy = y1 - y0

        if dx == 0 and dy == 0:
            target.set_pixel(x0, y0, 1.0)
            return

        if abs(dx) >= abs(dy):
            if x0 > x1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            k = (y1 - y0) / (x1 - x0)
            b = y0 - k * x0
            for x in range(x0, x1 + 1):
                y = round(k * x + b)
                target.set_pixel(x, y, 1.0)
        else:
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            k_inv = (x1 - x0) / (y1 - y0)
            b_inv = x0 - k_inv * y0
            for y in range(y0, y1 + 1):
                x = round(k_inv * y + b_inv)
                target.set_pixel(x, y, 1.0)

    @staticmethod
    def dda_line(x0: int, y0: int, x1: int, y1: int, target: VirtualGrid):
        """2. Алгоритм ЦДА (DDA - Digital Differential Analyzer, все 8 октантов)."""
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy))

        if steps == 0:
            target.set_pixel(x0, y0, 1.0)
            return

        x_inc = dx / steps
        y_inc = dy / steps
        x = float(x0)
        y = float(y0)

        for _ in range(steps + 1):
            target.set_pixel(round(x), round(y), 1.0)
            x += x_inc
            y += y_inc

    @staticmethod
    def bresenham_line(x0: int, y0: int, x1: int, y1: int, target: VirtualGrid):
        """3. Обобщенный целочисленный алгоритм Брезенхема (все 8 октантов)."""
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy

        while True:
            target.set_pixel(x0, y0, 1.0)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    @staticmethod
    def bresenham_circle(xc: int, yc: int, r: int, target: VirtualGrid):
        """4. Целочисленный алгоритм Брезенхема для окружности (8-симметрия)."""
        if r < 0:
            return
        x = 0
        y = r
        d = 3 - 2 * r

        while x <= y:
            target.set_pixel(xc + x, yc + y, 1.0)
            target.set_pixel(xc - x, yc + y, 1.0)
            target.set_pixel(xc + x, yc - y, 1.0)
            target.set_pixel(xc - x, yc - y, 1.0)
            target.set_pixel(xc + y, yc + x, 1.0)
            target.set_pixel(xc - y, yc + x, 1.0)
            target.set_pixel(xc + y, yc - x, 1.0)
            target.set_pixel(xc - y, yc - x, 1.0)

            if d < 0:
                d = d + 4 * x + 6
            else:
                d = d + 4 * (x - y) + 10
                y -= 1
            x += 1

    @staticmethod
    def wu_line(x0: int, y0: int, x1: int, y1: int, target: VirtualGrid):
        """5. Алгоритм сглаживания Ву (Wu's Anti-aliasing) для всех 8 октантов."""
        steep = abs(y1 - y0) > abs(x1 - x0)
        if steep:
            x0, y0 = y0, x0
            x1, y1 = y1, x1
        if x0 > x1:
            x0, x1 = x1, x0
            y0, y1 = y1, y0

        dx = x1 - x0
        dy = y1 - y0
        gradient = dy / dx if dx != 0 else 1.0

        x_end = round(x0)
        y_end = y0 + gradient * (x_end - x0)
        x_gap = 1.0 - ((x0 + 0.5) - math.floor(x0 + 0.5))
        x_pxl1 = x_end
        y_pxl1 = math.floor(y_end)
        f_part = y_end - math.floor(y_end)

        if steep:
            target.set_pixel(y_pxl1, x_pxl1, (1.0 - f_part) * x_gap)
            target.set_pixel(y_pxl1 + 1, x_pxl1, f_part * x_gap)
        else:
            target.set_pixel(x_pxl1, y_pxl1, (1.0 - f_part) * x_gap)
            target.set_pixel(x_pxl1, y_pxl1 + 1, f_part * x_gap)

        intery = y_end + gradient

        x_end = round(x1)
        y_end = y1 + gradient * (x_end - x1)
        x_gap = (x1 + 0.5) - math.floor(x1 + 0.5)
        x_pxl2 = x_end
        y_pxl2 = math.floor(y_end)
        f_part = y_end - math.floor(y_end)

        if steep:
            target.set_pixel(y_pxl2, x_pxl2, (1.0 - f_part) * x_gap)
            target.set_pixel(y_pxl2 + 1, x_pxl2, f_part * x_gap)
        else:
            target.set_pixel(x_pxl2, y_pxl2, (1.0 - f_part) * x_gap)
            target.set_pixel(x_pxl2, y_pxl2 + 1, f_part * x_gap)

        for x in range(x_pxl1 + 1, x_pxl2):
            ip = math.floor(intery)
            fp = intery - ip
            if steep:
                target.set_pixel(ip, x, 1.0 - fp)
                target.set_pixel(ip + 1, x, fp)
            else:
                target.set_pixel(x, ip, 1.0 - fp)
                target.set_pixel(x, ip + 1, fp)
            intery += gradient

    @staticmethod
    def castle_piteway_parabola(xc: int, yc: int, p: int, max_x: int, target: VirtualGrid):
        """
        6. Целочисленный алгоритм Кастла-Питвея для параболы (y^2 = 2*p*x).
        """
        if p <= 0:
            return
        x, y = 0, 0
        d = 1 - p
        while y < p and x <= max_x:
            target.set_pixel(xc + x, yc + y, 1.0)
            target.set_pixel(xc + x, yc - y, 1.0)
            if d >= 0:
                x += 1
                d -= 2 * p
            y += 1
            d += 2 * y + 1

        d = 4 * y * y + 4 * y + 1 - 8 * p * (x + 1)
        while x <= max_x:
            target.set_pixel(xc + x, yc + y, 1.0)
            target.set_pixel(xc + x, yc - y, 1.0)
            if d < 0:
                y += 1
                d += 8 * y
            x += 1
            d -= 8 * p


class BenchmarkRunner:
    @staticmethod
    def run_benchmark():
        grid = VirtualGrid(200, 200)
        counts = [10_000, 25_000, 50_000, 75_000, 100_000]

        random.seed(42)
        lines_100k = [
            (random.randint(0, 199), random.randint(0, 199),
             random.randint(0, 199), random.randint(0, 199))
            for _ in range(100_000)
        ]

        times_step, times_dda, times_bres, times_wu = [], [], [], []

        for n in counts:
            subset = lines_100k[:n]

            grid.clear()
            t0 = time.perf_counter()
            for x0, y0, x1, y1 in subset:
                RasterEngine.step_by_step_line(x0, y0, x1, y1, grid)
            times_step.append(time.perf_counter() - t0)

            grid.clear()
            t0 = time.perf_counter()
            for x0, y0, x1, y1 in subset:
                RasterEngine.dda_line(x0, y0, x1, y1, grid)
            times_dda.append(time.perf_counter() - t0)

            grid.clear()
            t0 = time.perf_counter()
            for x0, y0, x1, y1 in subset:
                RasterEngine.bresenham_line(x0, y0, x1, y1, grid)
            times_bres.append(time.perf_counter() - t0)

            grid.clear()
            t0 = time.perf_counter()
            for x0, y0, x1, y1 in subset:
                RasterEngine.wu_line(x0, y0, x1, y1, grid)
            times_wu.append(time.perf_counter() - t0)

        circles_50k = [
            (100, 100, random.randint(5, 90)) for _ in range(50_000)
        ]
        grid.clear()
        t0 = time.perf_counter()
        for xc, yc, r in circles_50k:
            RasterEngine.bresenham_circle(xc, yc, r, grid)
        time_circles = time.perf_counter() - t0

        lengths = [10, 30, 60, 100, 150]
        len_dda, len_bres = [], []
        for length in lengths:
            fixed_lines = []
            for i in range(20_000):
                angle = (i % 360) * math.pi / 180.0
                x1 = int(100 + length * math.cos(angle) * 0.6)
                y1 = int(100 + length * math.sin(angle) * 0.6)
                fixed_lines.append((100, 100, x1, y1))

            t0 = time.perf_counter()
            for x0, y0, x1, y1 in fixed_lines:
                RasterEngine.dda_line(x0, y0, x1, y1, grid)
            len_dda.append(time.perf_counter() - t0)

            t0 = time.perf_counter()
            for x0, y0, x1, y1 in fixed_lines:
                RasterEngine.bresenham_line(x0, y0, x1, y1, grid)
            len_bres.append(time.perf_counter() - t0)

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

        ax1.plot(counts, times_step, marker='o', label='Пошаговый')
        ax1.plot(counts, times_dda, marker='s', label='ЦДА (DDA)')
        ax1.plot(counts, times_bres, marker='^', label='Брезенхем (линия)')
        ax1.plot(counts, times_wu, marker='d', label='Алгоритм Ву (AA)')
        ax1.set_title('Время генерации от количества отрезков')
        ax1.set_xlabel('Количество отрезков (шт.)')
        ax1.set_ylabel('Время чистого растра (сек.)')
        ax1.grid(True)
        ax1.legend()

        ax2.plot(lengths, len_dda, marker='s', label='ЦДА (DDA)')
        ax2.plot(lengths, len_bres, marker='^', label='Брезенхем (линия)')
        ax2.set_title('Время от длины отрезка (20 000 шт.)')
        ax2.set_xlabel('Длина отрезка (пиксели)')
        ax2.set_ylabel('Время (сек.)')
        ax2.grid(True)
        ax2.legend()

        plt.tight_layout()
        plt.show()

        return (
            f"Результаты стресс-теста (чистый виртуальный растр):\n"
            f"• 100 000 отрезков (Пошаговый): {times_step[-1]:.4f} сек\n"
            f"• 100 000 отрезков (ЦДА): {times_dda[-1]:.4f} сек\n"
            f"• 100 000 отрезков (Брезенхем): {times_bres[-1]:.4f} сек\n"
            f"• 100 000 отрезков (Алгоритм Ву): {times_wu[-1]:.4f} сек\n"
            f"• 50 000 окружностей (Брезенхем): {time_circles:.4f} сек"
        )


class NullRaster:
    """Тот же интерфейс, но без записи в матрицу: изоляция вычислений."""

    def set_pixel(self, x, y, intensity=1.0):
        pass


class ArchitectureBenchmark:
    """Программные таймеры + взвешенная модель горячих циклов.

    Модель считает операции в исходном Python-коде, НЕ машинные инструкции.
    Подготовка отрезка, служебные операции циклов и запись в VirtualGrid
    не моделируются; вызов пустого set_pixel учитывается отдельно.
    """

    ALGORITHMS = {
        'Пошаговый': RasterEngine.step_by_step_line,
        'ЦДА': RasterEngine.dda_line,
        'Брезенхем': RasterEngine.bresenham_line,
        'Ву': RasterEngine.wu_line,
    }
    # (название, набор операндов, выражение, базовое выражение)
    OPERATIONS = {
        'int_add': ('int + int', 'ints', 'r = a + b', 'r = a'),
        'int_sub': ('int - int', 'ints', 'r = a - b', 'r = a'),
        'int_mul': ('int * int', 'int_mul', 'r = 2 * a', 'r = a'),
        'int_neg': ('-int', 'ints', 'r = -a', 'r = a'),
        'float_add': ('float + float', 'floats', 'r = a + b', 'r = a'),
        'float_mul_int': ('float * int', 'mixed', 'r = a * b', 'r = a'),
        'float_sub_int': ('float - int', 'mixed', 'r = a - b', 'r = a'),
        'float_sub': ('float - float', 'floats', 'r = a - b', 'r = a'),
        'int_div': ('int / int (вне циклов)', 'div', 'r = a / b', 'r = a'),
        'round': ('round(float)', 'floats', 'r = round(a)', 'r = a'),
        'floor': ('math.floor(float)', 'floats', 'r = math.floor(a)', 'r = a'),
        'branch_eq': ('if int == int', 'equal', 'if a == b: pass', 'pass'),
        'branch_gt': ('if int > int', 'ints', 'if a > b: pass', 'pass'),
        'branch_lt': ('if int < int', 'ints', 'if a < b: pass', 'pass'),
        'branch_bool': ('if bool', 'bools', 'if a: pass', 'pass'),
        'pixel': ('пустой set_pixel()', 'pixels', 'target.set_pixel(a, b, 1.0)', 'pass'),
    }

    @staticmethod
    def environment():
        cpu = platform.processor() or 'не определён'
        translated = None
        if platform.system() == 'Darwin':
            try:
                cpu = subprocess.check_output(['sysctl', '-n', 'machdep.cpu.brand_string'], text=True).strip()
            except (OSError, subprocess.SubprocessError):
                pass
            try:
                translated = subprocess.check_output(['sysctl', '-n', 'sysctl.proc_translated'], text=True, stderr=subprocess.DEVNULL).strip() == '1'
            except (OSError, subprocess.SubprocessError):
                pass
        elif platform.system() == 'Linux':
            try:
                for line in Path('/proc/cpuinfo').read_text().splitlines():
                    if line.split(':', 1)[0].strip() == 'model name':
                        cpu = line.split(':', 1)[1].strip()
                        break
            except OSError:
                pass
        return {'architecture': platform.machine(), 'cpu': cpu,
                'os': platform.platform(), 'python': platform.python_version(),
                'implementation': platform.python_implementation(), 'rosetta': translated}

    @classmethod
    def calibrate(cls, iterations=512, repeats=7):
        """Парные тесты с вычитанием базового цикла (нс/операцию)."""
        rng = random.Random(42)
        size = 512
        ints = [(rng.randint(-199, 199), rng.randint(-199, 199)) for _ in range(size)]
        floats = [(rng.uniform(-199, 199), rng.uniform(-199, 199)) for _ in range(size)]
        operands = {
            'ints': ints, 'int_mul': ints, 'floats': floats,
            'mixed': [(a, b) for (a, _), (_, b) in zip(floats, ints)],
            'div': [(a, b or 1) for a, b in ints],
            'equal': [(a, a if i % 2 == 0 else a + 1) for i, (a, _) in enumerate(ints)],
            'bools': [(bool(rng.getrandbits(1)), 0) for _ in range(size)],
            'pixels': [(abs(a), abs(b)) for a, b in ints],
        }
        results = {}
        for key, (label, dataset, expr, baseline) in cls.OPERATIONS.items():
            env = {'source': operands[dataset], 'sink': NullRaster(), 'math': math}
            setup = 'pairs = source; target = sink'
            def timer(body):
                return timeit.Timer('for a, b in pairs:\n    ' + body,
                                    setup=setup, timer=time.perf_counter_ns, globals=env)
            test, base = timer(expr), timer(baseline)
            test.timeit(number=8)
            base.timeit(number=8)
            raw, reference, differences = [], [], []
            for i in range(repeats):
                if i % 2 == 0:
                    b, t = base.timeit(number=iterations), test.timeit(number=iterations)
                else:
                    t, b = test.timeit(number=iterations), base.timeit(number=iterations)
                raw.append(t / (size * iterations))
                reference.append(b / (size * iterations))
                differences.append((t - b) / (size * iterations))
            delta = statistics.median(differences)
            results[key] = {'label': label, 'weight_ns': max(0.0, delta),
                            'net_ns': delta, 'raw_ns': statistics.median(raw),
                            'baseline_ns': statistics.median(reference),
                            'samples_ns': differences}
        return results

    @staticmethod
    @functools.lru_cache(maxsize=None)
    def bresenham_x_equal(dx, dy):
        """Сколько раз первая проверка x0 == x1 истинна (включая конец).

        Не зависит от направления движения. Повторяем только геометрию
        Брезенхема вне измеряемого участка для учёта short-circuit AND.
        """
        x = y = hits = 0
        err = dx - dy
        while True:
            if x == dx:
                hits += 1
                if y == dy:
                    return hits
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += 1
            if e2 < dx:
                err += dx
                y += 1

    @classmethod
    def operation_counts(cls, lines):
        """Точные количества выбранных операций в горячих циклах.

        Step/DDA: for; Bresenham: while; Wu: внутренний for без концов.
        Нулевые отрезки Step/DDA обработаны до цикла и не входят в модель.
        """
        totals = {name: dict.fromkeys(cls.OPERATIONS, 0) for name in cls.ALGORITHMS}
        def add(name, **counts):
            for op, count in counts.items():
                totals[name][op] += count
        steps_total = 0
        for x0, y0, x1, y1 in lines:
            dx, dy = abs(x1 - x0), abs(y1 - y0)
            length = max(dx, dy)
            steps = length + 1
            steps_total += steps
            if length:
                add('Пошаговый', float_mul_int=steps, float_add=steps,
                    round=steps, pixel=steps)
                add('ЦДА', float_add=2 * steps, round=2 * steps, pixel=steps)
            # dx, dy обновлений координат, по две операции на обновление.
            add('Брезенхем', int_mul=length, int_neg=length,
                int_sub=dx, int_add=dx + 2 * dy,
                branch_eq=steps + cls.bresenham_x_equal(dx, dy),
                branch_gt=length, branch_lt=length, pixel=steps)
            inner = max(0, length - 1)
            add('Ву', floor=inner, float_sub_int=inner,
                float_sub=inner, float_add=inner, int_add=inner,
                branch_bool=inner, pixel=2 * inner)
        return totals, steps_total

    @classmethod
    def measure(cls, lines, repeats):
        """Измеряем исходные методы, без инструментации внутри алгоритмов."""
        samples = {mode: {name: [] for name in cls.ALGORITHMS}
                   for mode in ('null', 'grid')}
        grid = VirtualGrid(200, 200)
        sink = NullRaster()
        for method in cls.ALGORITHMS.values():
            for line in lines[:min(200, len(lines))]:
                method(*line, sink)
                method(*line, grid)
        names = list(cls.ALGORITHMS)
        for repeat in range(repeats):
            order = names[repeat % len(names):] + names[:repeat % len(names)]
            modes = ('null', 'grid') if repeat % 2 == 0 else ('grid', 'null')
            for mode in modes:
                target = sink if mode == 'null' else grid
                for name in order:
                    if mode == 'grid':
                        grid.clear()  # Не включаем очистку в замер.
                    method = cls.ALGORITHMS[name]
                    start = time.perf_counter_ns()
                    for line in lines:
                        method(*line, target)
                    samples[mode][name].append(time.perf_counter_ns() - start)
        return samples

    @classmethod
    def run(cls, n=10_000, repeats=5, micro_iterations=512, output='architecture_results.json', show=True):
        if min(n, repeats, micro_iterations) <= 0:
            raise ValueError('Число отрезков, повторов и итераций должно быть положительным.')
        env = cls.environment()
        rng = random.Random(42)
        lines = [tuple(rng.randint(0, 199) for _ in range(4)) for _ in range(n)]
        weights = cls.calibrate(iterations=micro_iterations)
        counts, steps = cls.operation_counts(lines)
        samples = cls.measure(lines, repeats)
        rows = {}
        for name, ops in counts.items():
            model = sum(count * weights[op]['weight_ns'] for op, count in ops.items())
            actual_null = statistics.median(samples['null'][name])
            actual_grid = statistics.median(samples['grid'][name])
            rows[name] = {'counts': ops, 'model_ns': model, 'null_ns': actual_null,
                          'grid_ns': actual_grid, 'model_ns_per_step': model / steps,
                          'null_ns_per_step': actual_null / steps,
                          'grid_ns_per_step': actual_grid / steps,
                          'model_error_percent': (model / actual_null - 1) * 100,
                          'null_samples_ns': samples['null'][name],
                          'grid_samples_ns': samples['grid'][name]}
        base = rows['Пошаговый']
        for row in rows.values():
            for key in ('model_ns', 'null_ns', 'grid_ns'):
                row[key + '_relative'] = row[key] / base[key] if base[key] else None
        data = {'environment': env, 'line_count': n, 'repeats': repeats,
                'micro_iterations': micro_iterations, 'micro_repeats': 7,
                'seed': 42, 'grid_size': [200, 200], 'dominant_steps': steps,
                'scope': 'Selected hot-loop Python operations only; setup, loop overhead and real grid writes omitted. Null includes full algorithm and empty pixel method.',
                'operations': weights, 'algorithms': rows}
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        figure_path = output.with_suffix('.png')
        cls.plot(data, figure_path, show=show)
        report = cls.report(data) + f'\n\nJSON: {output.resolve()}\nГрафик: {figure_path.resolve()}'
        print(report, flush=True)
        return report

    @classmethod
    def report(cls, data):
        env, rows = data['environment'], data['algorithms']
        text = [f"CPU: {env['cpu']} | {env['architecture']} | {env['implementation']} {env['python']}",
                f"Отрезков: {data['line_count']:,}; повторов: {data['repeats']}; шагов: {data['dominant_steps']:,}",
                '\nКалибровка (нс/операцию, за вычетом базового цикла):']
        if env['rosetta']:
            text.append('ВНИМАНИЕ: Python запущен через Rosetta.')
        for op in data['operations'].values():
            flag = ' (ниже разрешения теста)' if op['net_ns'] <= 0 else ''
            text.append(f"{op['label']}: {op['weight_ns']:.2f}{flag}")
        text.append('\nМодель / пустой растр / VirtualGrid (мс):')
        for name, row in rows.items():
            text.append(f"{name}: {row['model_ns']/1e6:.2f} / {row['null_ns']/1e6:.2f} / {row['grid_ns']/1e6:.2f}; отклонение модели {row['model_error_percent']:+.1f}%")
        text.append('\nОтносительное время (пошаговый = 1):')
        for name, row in rows.items():
            ratio = row['model_ns_relative']
            model = f'{ratio:.3f}' if ratio is not None else 'н/д'
            text.append(f"{name}: {model} / {row['null_ns_relative']:.3f} / {row['grid_ns_relative']:.3f}")
        text.append('\nМодель частичная: не включает подготовку отрезка, служебные операции циклов и запись в матрицу. Веса измерены в Python, а не на уровне отдельных инструкций CPU.')
        return '\n'.join(text)

    @classmethod
    def plot(cls, data, path, show):
        rows, operations = data['algorithms'], data['operations']
        names = list(rows)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 7), gridspec_kw={'width_ratios': [1, 1.2]})
        labels = [op['label'] for op in operations.values()]
        vals = [op['weight_ns'] for op in operations.values()]
        ax1.barh(labels, vals)
        ax1.invert_yaxis()
        ax1.set_xlabel('нс / операция (оценка в Python)')
        ax1.set_title('Микробенчмарки')
        ax1.grid(axis='x', alpha=.3)
        x = list(range(len(names)))
        for offset, key, label in [(-.25, 'model_ns_per_step', 'Модель горячих циклов'),
                                    (0, 'null_ns_per_step', 'Факт: пустой растр'),
                                    (.25, 'grid_ns_per_step', 'Факт: VirtualGrid')]:
            ax2.bar([i + offset for i in x], [rows[name][key] for name in names], width=.24, label=label)
        ax2.set_xticks(x, names, rotation=15)
        ax2.set_ylabel('нс / шаг ведущей оси')
        ax2.set_title('Модель и фактическое время')
        ax2.grid(axis='y', alpha=.3)
        ax2.legend(fontsize=9)
        env = data['environment']
        fig.suptitle(f"{env['architecture']} | {env['cpu']} | Python {env['python']} | {data['line_count']:,} отрезков", fontsize=12)
        fig.tight_layout(rect=(0, 0, 1, .95))
        fig.savefig(path, dpi=150, bbox_inches='tight')
        if show:
            plt.show()
        else:
            plt.close(fig)


class RasterApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Базовые растровые алгоритмы (Изолированный растр)")

        self.half_size = 25
        self.grid_size = self.half_size * 2
        self.virtual_grid = VirtualGrid(self.grid_size, self.grid_size)
        self.cell_size = 14
        self.canvas = None

        self._build_ui()
        self.draw_grid()

    def _build_ui(self):
        control_frame = ttk.Frame(self.root, padding=10)
        control_frame.pack(side=tk.LEFT, fill=tk.Y)

        canvas_frame = ttk.Frame(self.root, padding=10)
        canvas_frame.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH)

        size_px = self.grid_size * self.cell_size + 40
        self.canvas = tk.Canvas(canvas_frame, width=size_px, height=size_px, bg="white")
        self.canvas.pack()

        ttk.Label(control_frame, text="Алгоритм:", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        self.algo_var = tk.StringVar(value="Брезенхем (отрезок)")
        algos = [
            "Пошаговый алгоритм",
            "Алгоритм ЦДА",
            "Брезенхем (отрезок)",
            "Брезенхем (окружность)",
            "Алгоритм Ву (сглаживание)",
            "Кастл-Питвей (парабола)"
        ]
        ttk.Combobox(control_frame, textvariable=self.algo_var, values=algos, state="readonly", width=26).pack(pady=5)

        coords_frame = ttk.LabelFrame(control_frame, text="Параметры (от -25 до 24)", padding=5)
        coords_frame.pack(fill=tk.X, pady=5)

        self.entries = {}
        fields = [("X0 / Xc:", "-12"), ("Y0 / Yc:", "-8"), ("X1 / R / P:", "18"), ("Y1 / MaxX:", "14")]
        for idx, (label, default) in enumerate(fields):
            ttk.Label(coords_frame, text=label).grid(row=idx, column=0, sticky=tk.W, pady=2)
            ent = ttk.Entry(coords_frame, width=10)
            ent.insert(0, default)
            ent.grid(row=idx, column=1, pady=2, padx=5)
            self.entries[idx] = ent

        ttk.Button(control_frame, text="Построить примитив", command=self.run_algorithm).pack(fill=tk.X, pady=4)
        ttk.Button(control_frame, text="Очистить растр", command=self.clear_all).pack(fill=tk.X, pady=4)

        ttk.Label(control_frame, text="Масштаб пикселя (px):", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(10, 0))
        self.scale_slider = ttk.Scale(control_frame, from_=8, to=24, orient=tk.HORIZONTAL)
        self.scale_slider.set(self.cell_size)
        self.scale_slider.configure(command=self.on_scale)
        self.scale_slider.pack(fill=tk.X, pady=5)

        ttk.Separator(control_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        ttk.Button(control_frame, text="Запустить Бенчмарк (100k+)", command=self.start_benchmark).pack(fill=tk.X, pady=4)

        ttk.Button(control_frame, text="Микробенчмарк архитектуры", command=self.start_architecture_benchmark).pack(fill=tk.X, pady=4)

        info_text = (
            #"Привязка координат:\n"
            #"Целочисленная координата (x, y)\n"
            #"соответствует ячейке сетки\n"
            #"[x, x+1] × [y, y+1] с центром\n"
            #"в точке (x + 0.5, y + 0.5).\n"
            #"Ось Y направлена вверх."
        )
        ttk.Label(control_frame, text=info_text, justify=tk.LEFT, foreground="#333333").pack(anchor=tk.W, pady=(15, 0))

    def to_grid_idx(self, x: int, y: int):
        """Перевод декартовых координат (-25..24) в индексы массива VirtualGrid (0..49)."""
        gx = x + self.half_size
        gy = self.half_size - 1 - y
        return gx, gy

    def run_algorithm(self):
        try:
            v0 = int(self.entries[0].get())
            v1 = int(self.entries[1].get())
            v2 = int(self.entries[2].get())
            v3 = int(self.entries[3].get())
        except ValueError:
            messagebox.showerror("Ошибка", "Введите целые числа!")
            return

        algo = self.algo_var.get()
        gx0, gy0 = self.to_grid_idx(v0, v1)
        gx1, gy1 = self.to_grid_idx(v2, v3)

        if algo == "Пошаговый алгоритм":
            RasterEngine.step_by_step_line(gx0, gy0, gx1, gy1, self.virtual_grid)
        elif algo == "Алгоритм ЦДА":
            RasterEngine.dda_line(gx0, gy0, gx1, gy1, self.virtual_grid)
        elif algo == "Брезенхем (отрезок)":
            RasterEngine.bresenham_line(gx0, gy0, gx1, gy1, self.virtual_grid)
        elif algo == "Алгоритм Ву (сглаживание)":
            RasterEngine.wu_line(gx0, gy0, gx1, gy1, self.virtual_grid)
        elif algo == "Брезенхем (окружность)":
            RasterEngine.bresenham_circle(gx0, gy0, abs(v2), self.virtual_grid)
        elif algo == "Кастл-Питвей (парабола)":
            RasterEngine.castle_piteway_parabola(gx0, gy0, max(1, v2), max(1, v3), self.virtual_grid)

        self.draw_grid()

    def clear_all(self):
        self.virtual_grid.clear()
        self.draw_grid()

    def on_scale(self, val):
        if self.canvas is None:
            return
        self.cell_size = int(float(val))
        size_px = self.grid_size * self.cell_size + 40
        self.canvas.config(width=size_px, height=size_px)
        self.draw_grid()

    def start_benchmark(self):
        report = BenchmarkRunner.run_benchmark()
        messagebox.showinfo("Результаты бенчмарка", report)

    def start_architecture_benchmark(self):
        try:
            self.root.config(cursor="watch")
            self.root.update_idletasks()
            report = ArchitectureBenchmark.run(output=Path(__file__).with_name("architecture_results.json"))
            messagebox.showinfo("Микробенчмарк архитектуры", report)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Ошибка микробенчмарка", str(exc))
        finally:
            self.root.config(cursor="")

    def draw_grid(self):
        """GridPainter: отрисовка только на основе данных из VirtualGrid."""
        self.canvas.delete("all")
        cs = self.cell_size
        offset = 25

        for gy in range(self.grid_size):
            for gx in range(self.grid_size):
                intensity = self.virtual_grid.grid[gy][gx]
                if intensity > 0.0:
                    shade = int(255 * (1.0 - intensity))
                    color = f"#{shade:02x}{shade:02x}ff" if intensity < 1.0 else "#1a5fb4"
                    x1 = offset + gx * cs
                    y1 = offset + gy * cs
                    self.canvas.create_rectangle(x1, y1, x1 + cs, y1 + cs, fill=color, outline="")

        total_px = self.grid_size * cs
        for i in range(self.grid_size + 1):
            pos = offset + i * cs
            self.canvas.create_line(pos, offset, pos, offset + total_px, fill="#e0e0e0")
            self.canvas.create_line(offset, pos, offset + total_px, pos, fill="#e0e0e0")

            if i < self.grid_size and (i - self.half_size) % 5 == 0:
                coord_x = i - self.half_size
                self.canvas.create_text(pos + cs / 2, offset - 10, text=str(coord_x), font=("Arial", 7))
                coord_y = self.half_size - 1 - i
                self.canvas.create_text(offset - 12, pos + cs / 2, text=str(coord_y), font=("Arial", 7))

        axis_x = offset + self.half_size * cs
        axis_y = offset + self.half_size * cs
        self.canvas.create_line(axis_x, offset, axis_x, offset + total_px, fill="red", width=2)
        self.canvas.create_line(offset, axis_y, offset + total_px, axis_y, fill="red", width=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Растровые алгоритмы и микробенчмарки")
    parser.add_argument("--architecture-benchmark", action="store_true", help="Запуск микробенчмарка без GUI")
    parser.add_argument("--lines", type=int, default=10_000)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--micro-iterations", type=int, default=512)
    parser.add_argument("--output", default="architecture_results.json")
    args = parser.parse_args()
    if args.architecture_benchmark:
        ArchitectureBenchmark.run(args.lines, args.repeats, args.micro_iterations, args.output, show=False)
    else:
        root = tk.Tk()
        app = RasterApp(root)
        root.mainloop()
