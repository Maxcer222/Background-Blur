import sys

from PySide6.QtWidgets import QApplication

from camera import Camera
from UserInt import MainWindow


def main():

    app = QApplication(sys.argv)

    camera = Camera()
    camera.open()

    window = MainWindow(camera)
    window.show()


    sys.exit(app.exec())


if __name__ == "__main__":
    main()