import sys
from pathlib import Path
import numpy as np
import pytest

# Настройка пути к корню проекта (если файл в tests/test_geometry.py — используйте .parent.parent)
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.geometry import (
    rot_matrix,
    rot_matrix_deg,
    rect_corners,
    side_midpoints,
    corner_to_center,
    center_to_corner,
    normalize_angle_deg,
)


# =====================================================================
# Матрицы поворота
# =====================================================================

class TestRotationMatrices:

    def test_rot_matrix_zero(self):
        R = rot_matrix(0.0)
        assert R.dtype == np.float32
        assert R.shape == (2, 2)
        np.testing.assert_allclose(R, np.eye(2), atol=1e-6)

    def test_rot_matrix_90_deg_opencv_convention(self):
        # В OpenCV (X вправо, Y вниз) поворот на +90° переводит вектор (1, 0) в (0, 1)
        R = rot_matrix_deg(90.0)
        vec_x = np.array([1.0, 0.0], dtype=np.float32)
        rotated = R @ vec_x
        np.testing.assert_allclose(rotated, [0.0, 1.0], atol=1e-6)

    def test_rot_matrix_rad_vs_deg(self):
        R_rad = rot_matrix(np.pi / 4)
        R_deg = rot_matrix_deg(45.0)
        np.testing.assert_allclose(R_rad, R_deg, atol=1e-6)


# =====================================================================
# Углы и середины сторон прямоугольника
# =====================================================================

class TestRectangleGeometry:

    def test_rect_corners_axis_aligned(self):
        # Центр (100, 50), ширина 40, высота 20, без поворота
        corners = rect_corners(cx=100, cy=50, w=40, h=20, angle_rad=0.0)
        assert corners.dtype == np.float32
        assert corners.shape == (4, 2)

        # Порядок: TL, TR, BR, BL
        expected = np.array([
            [80.0, 40.0],   # TL
            [120.0, 40.0],  # TR
            [120.0, 60.0],  # BR
            [80.0, 60.0],   # BL
        ], dtype=np.float32)
        np.testing.assert_allclose(corners, expected, atol=1e-5)

    def test_rect_corners_rotated_90_deg(self):
        # Центр (0, 0), w=40, h=20, поворот +90° (по часовой стрелке)
        # Локальный TL (-20, -10) переходит в (10, -20)
        corners = rect_corners(cx=0, cy=0, w=40, h=20, angle_rad=np.pi / 2)
        expected = np.array([
            [10.0, -20.0],  # TL
            [10.0, 20.0],   # TR
            [-10.0, 20.0],  # BR
            [-10.0, -20.0], # BL
        ], dtype=np.float32)
        np.testing.assert_allclose(corners, expected, atol=1e-5)

    def test_side_midpoints(self):
        corners = rect_corners(cx=100, cy=50, w=40, h=20, angle_rad=0.0)
        mids = side_midpoints(corners)
        assert mids.dtype == np.float32
        assert mids.shape == (4, 2)

        # Порядок: top, right, bottom, left
        expected = np.array([
            [100.0, 40.0],  # top
            [120.0, 50.0],  # right
            [100.0, 60.0],  # bottom
            [80.0, 50.0],   # left
        ], dtype=np.float32)
        np.testing.assert_allclose(mids, expected, atol=1e-5)


# =====================================================================
# Преобразования Center <-> TL Corner
# =====================================================================

class TestCenterCornerConversions:

    @pytest.mark.parametrize("cx, cy, w, h, angle_deg", [
        (100.0, 200.0, 50.0, 30.0, 0.0),
        (0.0, 0.0, 40.0, 20.0, 90.0),
        (-50.5, 75.2, 120.0, 60.0, -35.0),
        (320.0, 240.0, 10.0, 80.0, 180.0),
    ])
    def test_center_corner_roundtrip(self, cx, cy, w, h, angle_deg):
        angle_rad = np.radians(angle_deg)
        
        # 1. Получаем TL угол из центра
        x0, y0 = center_to_corner(cx, cy, w, h, angle_rad)
        assert isinstance(x0, float) and isinstance(y0, float)

        # Проверяем, что результат совпадает с corners[0] из rect_corners
        corners = rect_corners(cx, cy, w, h, angle_rad)
        np.testing.assert_allclose([x0, y0], corners[0], atol=1e-5)

        # 2. Обратное преобразование из TL угла в центр
        rec_cx, rec_cy = corner_to_center(x0, y0, w, h, angle_rad)
        assert isinstance(rec_cx, float) and isinstance(rec_cy, float)
        np.testing.assert_allclose([rec_cx, rec_cy], [cx, cy], atol=1e-5)


# =====================================================================
# Нормализация углов
# =====================================================================

class TestNormalizeAngleDeg:

    @pytest.mark.parametrize("raw_angle, expected", [
        (0.0, 0.0),
        (180.0, 180.0),      # Верхняя граница включена: (-180, 180]
        (-180.0, 180.0),     # Нижняя граница исключена -> переходит в +180
        (360.0, 0.0),
        (-360.0, 0.0),
        (270.0, -90.0),
        (-270.0, 90.0),
        (540.0, 180.0),
        (-545.0, 175.0),
    ])
    def test_normalize_angle_values(self, raw_angle, expected):
        res = normalize_angle_deg(raw_angle)
        assert res == pytest.approx(expected)

    def test_normalize_angle_nan(self):
        res = normalize_angle_deg(np.nan)
        assert np.isnan(res)
