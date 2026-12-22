import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from blur import process_frame

BG_FRAMES = 10  

FLIP_VERTICAL = True  
MIRROR = True 


class MainWindow(QWidget):
    def __init__(self, camera):
        super().__init__()
        self.camera = camera
        self.background = None
        self.bg_acc = None
        self.collecting = 0

        self.setWindowTitle("Background blur")

        self.preview = QLabel("Starting camera...")
        self.preview.setMinimumSize(640, 360)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.blur_button = QPushButton("Blur background")
        self.blur_button.setCheckable(True)

        self.bg_button = QPushButton("Capture background (step away, 3 sec)")
        self.bg_button.clicked.connect(self.start_bg_countdown)

        self.radius_slider = QSlider(Qt.Orientation.Horizontal)
        self.radius_slider.setRange(2, 30)
        self.radius_slider.setValue(10)

        self.threshold_slider = QSlider(Qt.Orientation.Horizontal)
        self.threshold_slider.setRange(5, 80)
        self.threshold_slider.setValue(25)

        self.status = QLabel("First capture the background, then enable blur")

        layout = QVBoxLayout(self)
        layout.addWidget(self.preview)
        layout.addWidget(self.blur_button)
        layout.addWidget(self.bg_button)
        layout.addWidget(QLabel("Blur strength"))
        layout.addWidget(self.radius_slider)
        layout.addWidget(QLabel("Mask sensitivity (higher = less counts as 'person')"))
        layout.addWidget(self.threshold_slider)
        layout.addWidget(self.status)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(10)

    def start_bg_countdown(self):
        self.status.setText("Step away from the camera...")
        QTimer.singleShot(3000, self.begin_bg_capture)

    def begin_bg_capture(self):
        self.bg_acc = None
        self.collecting = BG_FRAMES
        self.status.setText("Capturing background...")

    def tick(self):
        try:
            frame = self.camera.read()
        except RuntimeError as error:
            self.timer.stop()
            self.status.setText(str(error))
            return
        if frame is None:
            return

        # Downscale to ~640 px wide
        step = max(1, frame.shape[1] // 640)
        row_step = -step if FLIP_VERTICAL else step
        col_step = -step if MIRROR else step
        frame = np.ascontiguousarray(frame[::row_step, ::col_step])

        if self.collecting > 0:
            f = frame.astype(np.float32)
            self.bg_acc = f if self.bg_acc is None else self.bg_acc + f
            self.collecting -= 1
            if self.collecting == 0:
                self.background = self.bg_acc / BG_FRAMES
                self.status.setText("Background captured. Step back into the frame.")

        if (
            self.blur_button.isChecked()
            and self.background is not None
            and self.collecting == 0
        ):
            frame = process_frame(
                frame,
                self.background,
                self.radius_slider.value(),
                self.threshold_slider.value(),
            )

        self.show_frame(frame)

    def show_frame(self, frame):
        frame = np.ascontiguousarray(frame)
        height, width, _ = frame.shape
        image = QImage(
            frame.data, width, height, frame.strides[0], QImage.Format.Format_RGB888
        ).copy()
        self.preview.setPixmap(QPixmap.fromImage(image))

    def closeEvent(self, event):
        self.timer.stop()
        self.camera.close()
        super().closeEvent(event)