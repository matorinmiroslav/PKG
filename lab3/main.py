import sys
import time
import numpy as np
from PIL import Image
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QPushButton,
                               QComboBox, QSpinBox, QDoubleSpinBox, QLabel,
                               QFileDialog, QHBoxLayout, QVBoxLayout, QGroupBox)
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtCore import Qt

def pad_image(img_array, pad_size, mode='clamp'):
    if mode == 'clamp':
        return np.pad(img_array, pad_size, mode='edge')
    elif mode == 'reflect':
        return np.pad(img_array, pad_size, mode='reflect')
    return np.pad(img_array, pad_size, mode='constant', constant_values=0)

def box_filter_1d(img_array, radius, axis, edge_mode='clamp'):
    kernel_size = 2 * radius + 1
    pad_size = [(0, 0)] * img_array.ndim
    pad_size[axis] = (radius, radius)

    padded = pad_image(img_array, pad_size, mode=edge_mode)
    result = np.zeros_like(img_array, dtype=np.float32)

    for r in range(-radius, radius + 1):
        if axis == 0:
            result += padded[radius + r: padded.shape[0] - radius + r, :]
        else:
            result += padded[:, radius + r: padded.shape[1] - radius + r]

    return (result / kernel_size).astype(np.uint8)

def gaussian_filter_1d(img_array, radius, sigma, axis, edge_mode='clamp'):
    x = np.arange(-radius, radius + 1)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= np.sum(kernel)

    pad_size = [(0, 0)] * img_array.ndim
    pad_size[axis] = (radius, radius)

    padded = pad_image(img_array, pad_size, mode=edge_mode)
    result = np.zeros_like(img_array, dtype=np.float32)

    for i, w in enumerate(kernel):
        if axis == 0:
            result += padded[i: i + img_array.shape[0], :] * w
        else:
            result += padded[:, i: i + img_array.shape[1]] * w

    return np.clip(result, 0, 255).astype(np.uint8)

def apply_separable_filter(img_array, filter_type='box', radius=3, sigma=1.5, edge_mode='clamp'):
    is_color = len(img_array.shape) == 3

    def process_channel(chan):
        if filter_type == 'box':
            pass1 = box_filter_1d(chan, radius, axis=0, edge_mode=edge_mode)
            pass2 = box_filter_1d(pass1, radius, axis=1, edge_mode=edge_mode)
        else:
            pass1 = gaussian_filter_1d(chan, radius, sigma, axis=0, edge_mode=edge_mode)
            pass2 = gaussian_filter_1d(pass1, radius, sigma, axis=1, edge_mode=edge_mode)
        return pass2

    if is_color:
        out = np.zeros_like(img_array)
        for c in range(3):
            out[:, :, c] = process_channel(img_array[:, :, c])
        return out
    else:
        return process_channel(img_array)

def compute_integral_images(gray_arr):
    sat = np.cumsum(np.cumsum(gray_arr.astype(np.float64), axis=0), axis=1)
    sat_sq = np.cumsum(np.cumsum(gray_arr.astype(np.float64) ** 2, axis=0), axis=1)
    return sat, sat_sq

def get_box_sum(sat, r1, c1, r2, c2):
    H, W = sat.shape
    r1, c1 = max(0, r1), max(0, c1)
    r2, c2 = min(H - 1, r2), min(W - 1, c2)

    res = sat[r2, c2]
    if r1 > 0: res -= sat[r1 - 1, c2]
    if c1 > 0: res -= sat[r2, c1 - 1]
    if r1 > 0 and c1 > 0: res += sat[r1 - 1, c1 - 1]
    return res

def local_threshold_bradley(gray_arr, radius=15, t=0.15):
    H, W = gray_arr.shape
    sat, _ = compute_integral_images(gray_arr)
    output = np.zeros_like(gray_arr)

    R, C = np.ogrid[:H, :W]
    r1, r2 = R - radius, R + radius
    c1, c2 = C - radius, C + radius

    actual_r1 = np.maximum(0, r1)
    actual_r2 = np.minimum(H - 1, r2)
    actual_c1 = np.maximum(0, c1)
    actual_c2 = np.minimum(W - 1, c2)
    count = (actual_r2 - actual_r1 + 1) * (actual_c2 - actual_c1 + 1)

    sums = np.zeros((H, W), dtype=np.float64)
    for r in range(H):
        for c in range(W):
            sums[r, c] = get_box_sum(sat, r1[r, 0], c1[0, c], r2[r, 0], c2[0, c])

    means = sums / count
    output[gray_arr >= (means * (1.0 - t))] = 255
    return output

def local_threshold_sauvola(gray_arr, radius=15, k=0.2, R_val=128):
    H, W = gray_arr.shape
    sat, sat_sq = compute_integral_images(gray_arr)
    output = np.zeros_like(gray_arr)

    for r in range(H):
        for c in range(W):
            r1, c1 = r - radius, c - radius
            r2, c2 = r + radius, c + radius

            area = (min(H - 1, r2) - max(0, r1) + 1) * (min(W - 1, c2) - max(0, c1) + 1)
            mean_sum = get_box_sum(sat, r1, c1, r2, c2)
            sq_sum = get_box_sum(sat_sq, r1, c1, r2, c2)

            mean = mean_sum / area
            variance = (sq_sum / area) - (mean ** 2)
            std_dev = np.sqrt(max(0, variance))

            threshold = mean * (1.0 + k * (std_dev / R_val - 1.0))
            if gray_arr[r, c] >= threshold:
                output[r, c] = 255

    return output

class ImageProcessingApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.initUI()
        self.np_img = None

    def initUI(self):
        self.setWindowTitle('Лабораторная работа 3')
        self.setGeometry(100, 100, 1100, 650)

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)

        control_panel = QVBoxLayout()
        main_layout.addLayout(control_panel, stretch=1)

        btn_load = QPushButton('Открыть изображение')
        btn_load.clicked.connect(self.load_image)
        control_panel.addWidget(btn_load)

        group_box = QGroupBox("Параметры фильтра")
        group_layout = QVBoxLayout(group_box)

        group_layout.addWidget(QLabel("Метод:"))
        self.cb_method = QComboBox()
        self.cb_method.addItems([
            "Размытие (Box Filter)",
            "Фильтр Гаусса (Gaussian)",
            "Порог Брэдли-Рота (SAT)",
            "Порог Сауволы (SAT)"
        ])
        self.cb_method.currentIndexChanged.connect(self.update_ui_states)
        group_layout.addWidget(self.cb_method)

        group_layout.addWidget(QLabel("Обработка краев:"))
        self.cb_edge = QComboBox()
        self.cb_edge.addItems(["clamp", "reflect"])
        group_layout.addWidget(self.cb_edge)

        self.lbl_radius = QLabel("Радиус (K):")
        group_layout.addWidget(self.lbl_radius)
        self.sb_radius = QSpinBox()
        self.sb_radius.setRange(1, 50)
        self.sb_radius.setValue(3)
        group_layout.addWidget(self.sb_radius)

        self.lbl_param = QLabel("Параметр:")
        group_layout.addWidget(self.lbl_param)
        self.sb_param = QDoubleSpinBox()
        self.sb_param.setRange(0.01, 10.0)
        self.sb_param.setSingleStep(0.05)
        self.sb_param.setValue(1.5)
        group_layout.addWidget(self.sb_param)

        control_panel.addWidget(group_box)

        btn_process = QPushButton('Применить фильтр')
        btn_process.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        btn_process.clicked.connect(self.process_image)
        control_panel.addWidget(btn_process)

        self.lbl_time = QLabel("Время выполнения: ---")
        self.lbl_time.setWordWrap(True)
        control_panel.addWidget(self.lbl_time)
        control_panel.addStretch()

        img_layout = QHBoxLayout()
        main_layout.addLayout(img_layout, stretch=4)

        self.lbl_view_orig = QLabel("Исходное фото появится здесь")
        self.lbl_view_orig.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_view_orig.setStyleSheet("border: 1px solid gray; background-color: #f0f0f0;")
        img_layout.addWidget(self.lbl_view_orig)

        self.lbl_view_res = QLabel("Результат обработки")
        self.lbl_view_res.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_view_res.setStyleSheet("border: 1px solid gray; background-color: #f0f0f0;")
        img_layout.addWidget(self.lbl_view_res)

        self.update_ui_states()

    def update_ui_states(self):
        idx = self.cb_method.currentIndex()
        if idx == 0:
            self.sb_param.setEnabled(False)
            self.cb_edge.setEnabled(True)
        elif idx == 1:
            self.sb_param.setEnabled(True)
            self.lbl_param.setText("Сигма (σ):")
            self.sb_param.setValue(1.5)
            self.cb_edge.setEnabled(True)
        elif idx == 2:
            self.sb_param.setEnabled(True)
            self.lbl_param.setText("Чувствительность (t):")
            self.sb_param.setValue(0.15)
            self.cb_edge.setEnabled(False)
        elif idx == 3:
            self.sb_param.setEnabled(True)
            self.lbl_param.setText("Множитель (k):")
            self.sb_param.setValue(0.20)
            self.cb_edge.setEnabled(False)

    def load_image(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Открыть картинку", "",
                                                   "Изображения (*.png *.jpg *.jpeg *.bmp)")
        if file_name:
            pil_img = Image.open(file_name)
            self.np_img = np.array(pil_img)

            qimg = QImage(file_name)
            pixmap = QPixmap.fromImage(qimg)
            self.lbl_view_orig.setPixmap(pixmap.scaled(self.lbl_view_orig.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                       Qt.TransformationMode.SmoothTransformation))
            self.lbl_view_res.clear()
            self.lbl_view_res.setText("Ожидание запуска...")

    def process_image(self):
        if self.np_img is None:
            self.lbl_time.setText("Ошибка: сначала загрузите файл!")
            return

        method_idx = self.cb_method.currentIndex()
        radius = self.sb_radius.value()
        edge = self.cb_edge.currentText()
        param = self.sb_param.value()

        start_time = time.time()

        if method_idx == 0:
            res_arr = apply_separable_filter(self.np_img, 'box', radius, edge_mode=edge)
        elif method_idx == 1:
            res_arr = apply_separable_filter(self.np_img, 'gaussian', radius, sigma=param, edge_mode=edge)
        else:
            if len(self.np_img.shape) == 3:
                gray = (0.299 * self.np_img[:, :, 0] + 0.587 * self.np_img[:, :, 1] + 0.114 * self.np_img[
                    :, :, 2]).astype(np.uint8)
            else:
                gray = self.np_img

            if method_idx == 2:
                res_arr = local_threshold_bradley(gray, radius, t=param)
            else:
                res_arr = local_threshold_sauvola(gray, radius, k=param)

        end_time = time.time() - start_time
        self.lbl_time.setText(f"Время выполнения: {end_time:.4f} сек")

        if len(res_arr.shape) == 3:
            h, w, ch = res_arr.shape
            bytes_per_line = ch * w
            q_img = QImage(res_arr.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        else:
            h, w = res_arr.shape
            q_img = QImage(res_arr.data, w, h, w, QImage.Format.Format_Grayscale8)

        pixmap = QPixmap.fromImage(q_img)
        self.lbl_view_res.setPixmap(pixmap.scaled(self.lbl_view_res.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                  Qt.TransformationMode.SmoothTransformation))

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = ImageProcessingApp()
    ex.show()
    sys.exit(app.exec())