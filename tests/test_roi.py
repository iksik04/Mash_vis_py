import sys
from pathlib import Path
from unittest.mock import MagicMock, patch
import numpy as np
import pytest

# Добавляем корень проекта в sys.path (для файла в корне это .parent, для папки tests/ это .parent.parent)
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.models.roi import SingleROI, MultiROI
from backend import constants as c


# =====================================================================
# Фикстуры
# =====================================================================

@pytest.fixture
def sample_frame():
    """Создаёт тестовое изображение 200x200 с белым квадратом в центре."""
    frame = np.zeros((200, 200, 3), dtype=np.uint8)
    frame[80:120, 80:120] = (255, 255, 255)
    return frame


@pytest.fixture
def basic_roi():
    """Базовый экземпляр SingleROI без поворота."""
    return SingleROI(name="test_roi", offset=(10.0, 20.0), width=40.0, height=20.0)


@pytest.fixture
def multi_roi():
    """Контейнер MultiROI с замоканным RefImgContext."""
    return MultiROI(reference=MagicMock())


# =====================================================================
# Тесты для SingleROI
# =====================================================================

class TestSingleROI:

    def test_roi_center_at_no_rotation(self, basic_roi):
        center = basic_roi.roi_center_at(ref_center=(100, 100), delta_angle=0.0)
        np.testing.assert_allclose(center, [110.0, 120.0], atol=1e-5)

    def test_roi_center_at_with_rotation(self, basic_roi):
        center = basic_roi.roi_center_at(ref_center=(100, 100), delta_angle=90.0)
        np.testing.assert_allclose(center, [80.0, 110.0], atol=1e-5)

    def test_corners_at(self, basic_roi):
        corners, center, R = basic_roi.corners_at(ref_center=(50, 50), delta_angle=0.0)
        assert corners.shape == (4, 2)
        assert np.issubdtype(corners.dtype, np.integer)
        np.testing.assert_allclose(center, [60.0, 70.0])
        np.testing.assert_allclose(R, np.eye(2), atol=1e-5)

    def test_extract_valid(self, sample_frame):
        roi = SingleROI(name="center", offset=(0, 0), width=40, height=40)
        patch = roi.extract(sample_frame, ref_center=(100, 100), delta_angle=0.0)
        assert patch is not None
        assert patch.shape == (40, 40, 3)
        assert np.all(patch == 255)

    def test_extract_invalid_inputs(self, sample_frame, basic_roi):
        assert basic_roi.extract(None, ref_center=(100, 100)) is None

        zero_w_roi = SingleROI(name="zero", offset=(0, 0), width=0, height=20)
        assert zero_w_roi.extract(sample_frame, ref_center=(100, 100)) is None

        neg_h_roi = SingleROI(name="neg", offset=(0, 0), width=20, height=-5)
        assert neg_h_roi.extract(sample_frame, ref_center=(100, 100)) is None

    def test_render(self, sample_frame, basic_roi):
        assert basic_roi.render(None, ref_center=(100, 100)) is None

        vis = basic_roi.render(sample_frame, ref_center=(100, 100))
        assert vis is not None
        assert vis.shape == sample_frame.shape
        assert not np.array_equal(vis, sample_frame)

    @patch("backend.img_process.extract_contours_from_bgr")
    def test_compute_contours_defaults_and_overrides(self, mock_extract):
        patch = np.zeros((20, 20, 3), dtype=np.uint8)
        
        # 1. Проверка значений по умолчанию (из arguments и constants)
        roi_default = SingleROI(name="def", offset=(0, 0), width=10, height=10)
        roi_default.compute_contours(patch, ref_low_threshold=128)
        mock_extract.assert_called_with(patch, 128, c.MIN_EXT_CONTOUR_LENGTH)

        # 2. Проверка переопределенных значений в самом ROI
        roi_custom = SingleROI(
            name="cust", offset=(0, 0), width=10, height=10,
            cont_bin_threshold=90, min_ext_cont_len=15.5
        )
        roi_custom.compute_contours(patch, ref_low_threshold=128)
        mock_extract.assert_called_with(patch, 90, 15.5)


# =====================================================================
# Тесты для MultiROI
# =====================================================================

class TestMultiROI:

    def test_add_get_remove(self, multi_roi, basic_roi):
        multi_roi.add(basic_roi)
        assert multi_roi.get("test_roi") is basic_roi
        assert multi_roi.get("non_existent") is None

        with pytest.raises(KeyError):
            multi_roi.add(basic_roi, replace=False)

        new_roi = SingleROI(name="test_roi", offset=(0, 0), width=10, height=10)
        multi_roi.add(new_roi, replace=True)
        assert multi_roi.get("test_roi") is new_roi

        multi_roi.remove("test_roi")
        assert multi_roi.get("test_roi") is None
        multi_roi.remove("non_existent")

    def test_render_all(self, multi_roi, sample_frame):
        assert multi_roi.render_all(None, ref_center=(100, 100)) is None

        multi_roi.add(SingleROI(name="r1", offset=(-20, -20), width=20, height=20))
        multi_roi.add(SingleROI(name="r2", offset=(20, 20), width=20, height=20))

        vis = multi_roi.render_all(sample_frame, ref_center=(100, 100))
        assert vis is not None
        assert vis.shape == sample_frame.shape
        assert not np.array_equal(vis, sample_frame)

    def test_extract_all_and_warnings(self, multi_roi, sample_frame, capsys):
        multi_roi.add(SingleROI(name="ok", offset=(0, 0), width=20, height=20))
        multi_roi.add(SingleROI(name="bad", offset=(0, 0), width=0, height=20))

        results = multi_roi.extract_all(sample_frame, ref_center=(100, 100))
        
        assert results["ok"] is not None
        assert results["ok"].shape == (20, 20, 3)
        assert results["bad"] is None

        captured = capsys.readouterr()
        assert "--WARN: MultiROI.extract_all failed to extract 'bad'" in captured.out

    def test_set_contour(self, multi_roi, basic_roi):
        multi_roi.add(basic_roi)

        raw_contour = [[0, 0], [10, 0], [10, 10]]
        multi_roi.set_contour("test_roi", raw_contour)
        
        saved = multi_roi.get("test_roi").main_contour
        assert saved is not None
        assert saved.shape == (3, 1, 2)
        assert saved.dtype == np.int32

        multi_roi.set_contour("test_roi", None)
        assert multi_roi.get("test_roi").main_contour is None

        with pytest.raises(KeyError):
            multi_roi.set_contour("unknown", raw_contour)