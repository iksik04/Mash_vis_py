import sys
from pathlib import Path
from unittest.mock import patch
import cv2
import numpy as np
import pytest

# Добавляем корень проекта в sys.path (для tests/test_img_process.py это .parent.parent)
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend import img_process as ip
from backend import constants as c


# =====================================================================
# Фикстуры
# =====================================================================

@pytest.fixture
def bgr_rect_image():
    """BGR-изображение 200x200 с белым прямоугольником 60x40 в центре."""
    img = np.zeros((200, 200, 3), dtype=np.uint8)
    img[80:120, 70:130] = (255, 255, 255)
    return img


@pytest.fixture
def textured_image():
    """Изображение с богатой текстурой для стабильной работы ORB-детектора."""
    rng = np.random.default_rng(42)
    img = np.zeros((250, 250, 3), dtype=np.uint8)
    for _ in range(40):
        x, y = rng.integers(30, 200, size=2)
        w, h = rng.integers(10, 30, size=2)
        color = tuple(int(v) for v in rng.integers(100, 255, size=3))
        cv2.rectangle(img, (x, y), (x + w, y + h), color, -1)
    return img


# =====================================================================
# Контексты изображений (RefImgContext и CurImgContext)
# =====================================================================

class TestImageContexts:

    def test_ref_img_context_build_and_repr(self, bgr_rect_image):
        ctx = ip.RefImgContext(
            bgr_img=bgr_rect_image,
            ref_low_threshold=128,
            min_ext_contour_length=50.0,
        )
        assert "bin_img            = None" in repr(ctx)

        ctx.build_ref_context()
        assert ctx.bin_img is not None
        assert ctx.ext_contour is not None
        assert ctx.center is not None
        np.testing.assert_allclose(ctx.center, (99.5, 99.5), atol=1.5)
        assert "ndarray" in repr(ctx)
        assert "contour(" in repr(ctx)

    def test_cur_img_context_with_and_without_reference(self, bgr_rect_image):
        # 1. Без reference -> delta_angle остается None
        cur_no_ref = ip.CurImgContext(
            bgr_img=bgr_rect_image,
            ref_low_threshold=128,
            min_ext_contour_length=50.0,
        )
        cur_no_ref.build_cur_context()
        assert cur_no_ref.delta_angle is None
        assert "reference          = None" in repr(cur_no_ref)

        # 2. С reference -> вызывается get_angle и вычисляется delta_angle
        ref_ctx = ip.RefImgContext(bgr_rect_image, 128, 50.0)
        cur_with_ref = ip.CurImgContext(
            bgr_img=bgr_rect_image,
            ref_low_threshold=128,
            min_ext_contour_length=50.0,
            reference=ref_ctx,
        )
        with patch("backend.img_process.get_angle", return_value=200.0):
            cur_with_ref.build_cur_context()

        # 200 градусов должны нормализоваться в -160
        assert cur_with_ref.delta_angle == pytest.approx(-160.0)
        assert "reference          = RefImgContext" in repr(cur_with_ref)


# =====================================================================
# Оценка угла поворота (get_angle)
# =====================================================================

class TestGetAngle:

    def test_get_angle_blank_image_returns_nan(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        angle = ip.get_angle(blank, blank)
        assert np.isnan(angle)

    def test_get_angle_known_rotation(self, textured_image):
        h, w = textured_image.shape[:2]
        # Поворачиваем изображение на +15 градусов (в OpenCV положительный угол — по часовой,
        # но getRotationMatrix2D использует математическую конвенцию против часовой)
        M = cv2.getRotationMatrix2D((w / 2, h / 2), angle=-15.0, scale=1.0)
        rotated = cv2.warpAffine(textured_image, M, (w, h))

        estimated = ip.get_angle(textured_image, rotated)
        assert not np.isnan(estimated)
        assert estimated == pytest.approx(15.0, abs=2.0)


# =====================================================================
# Контуры и бинаризация
# =====================================================================

class TestContours:

    def test_extract_main_contour_success_and_grayscale(self, bgr_rect_image):
        # BGR
        bin_img, cnt, center = ip.extract_main_contour(bgr_rect_image, 128, 50.0)
        assert bin_img.shape == (200, 200)
        assert len(cnt) >= 4
        np.testing.assert_allclose(center, (99.5, 99.5), atol=1.5)

        # Grayscale вход
        gray = cv2.cvtColor(bgr_rect_image, cv2.COLOR_BGR2GRAY)
        bin_g, cnt_g, _ = ip.extract_main_contour(gray, 128, 50.0)
        assert np.array_equal(bin_img, bin_g)
        assert len(cnt_g) == len(cnt)

    def test_extract_main_contour_returns_none_when_none_found(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        
        # Ожидаем, что функция вернет bin_img, но None для контура и центра
        bin_img, cnt, center = ip.extract_main_contour(blank, low_threshold=128, min_length=10.0)
        
        assert bin_img is not None
        assert cnt is None
        assert center is None

    def test_extract_contours_and_from_bgr(self, bgr_rect_image):
        contours, bin_img = ip.extract_contours_from_bgr(bgr_rect_image, 128, 50.0)
        assert len(contours) == 1
        assert bin_img.dtype == np.uint8

        # Слишком большой min_length возвращает пустой список
        empty = ip.extract_contours(bin_img, min_length=9999.0)
        assert empty == []

    def test_pick_main_contour_ignores_border_frame(self):
        assert ip.pick_main_contour([], 100, 100) is None

        # Контур 1: рамка по краям патча 100x100 (должен игнорироваться)
        border_cnt = np.array([[[0, 0]], [[99, 0]], [[99, 99]], [[0, 99]]], dtype=np.int32)
        # Контур 2: внутренний квадрат 20x20
        inner_cnt = np.array([[[40, 40]], [[60, 40]], [[60, 60]], [[40, 60]]], dtype=np.int32)

        # Если передана только рамка -> None
        assert ip.pick_main_contour([border_cnt], 100, 100) is None

        # Если переданы оба -> выбирается внутренний
        picked = ip.pick_main_contour([border_cnt, inner_cnt], 100, 100)
        assert np.array_equal(picked, inner_cnt)


# =====================================================================
# Фильтры и препроцессинг OCR
# =====================================================================

class TestProcessingAndOCR:

    def test_img_sharpen(self):
        # Полутоновое изображение: серый квадрат (150) на тёмно-сером фоне (100),
        # чтобы результат filter2D не упирался в насыщение uint8 (0 и 255)
        gray_rect = np.full((50, 50, 3), 100, dtype=np.uint8)
        gray_rect[15:35, 15:35] = 150

        # При k=0 ядро превращается в единичное, изображение не меняется
        unchanged = ip.img_sharpen(gray_rect, k=0.0)
        np.testing.assert_array_equal(unchanged, gray_rect)

        # При k>0 границы становятся контрастнее
        sharpened = ip.img_sharpen(gray_rect, k=1.0)
        assert sharpened.shape == gray_rect.shape
        assert not np.array_equal(sharpened, gray_rect)
        # На границе со стороны светлого квадрата значение должно вырасти (> 150)
        assert sharpened[15, 15, 0] > 150
        # На границе со стороны тёмного фона значение должно уменьшиться (< 100)
        assert sharpened[14, 15, 0] < 100

    def test_ocr_preprocess_validation_errors(self):
        valid_img = np.zeros((50, 50, 3), dtype=np.uint8)

        with pytest.raises(ValueError, match="img is empty"):
            ip.OCR_imgPreprocess(None, 128)
        with pytest.raises(ValueError, match="img is empty"):
            ip.OCR_imgPreprocess(np.array([]), 128)
        with pytest.raises(ValueError, match="must be int"):
            ip.OCR_imgPreprocess(valid_img, 128.5)
        with pytest.raises(ValueError, match="out of"):
            ip.OCR_imgPreprocess(valid_img, 300)
        with pytest.raises(ValueError, match="positive int"):
            ip.OCR_imgPreprocess(valid_img, 128, min_side=0)

    def test_ocr_preprocess_upscale_and_debug(self):
        # Маленькое изображение 20x40 при min_side=100 должно увеличиться в 5 раз -> 100x200
        small_img = np.full((20, 40, 3), 200, dtype=np.uint8)
        prep, debug_dict = ip.OCR_imgPreprocess(small_img, ocr_bin_threshold=150, min_side=100, debug=True)

        assert prep.shape == (100, 200)
        assert prep.ndim == 2
        assert np.all(prep == 255)
        assert set(debug_dict.keys()) == {"gray", "bin"}
        assert debug_dict["gray"].shape == (20, 40)

        # Проверка ограничения максимального масштаба (_OCR_MAX_SCALE = 10.0)
        tiny_img = np.zeros((5, 10), dtype=np.uint8)
        prep_tiny = ip.OCR_imgPreprocess(tiny_img, ocr_bin_threshold=128, min_side=200, debug=False)
        assert prep_tiny.shape == (50, 100)


# =====================================================================
# Отрисовка и ресайз превью
# =====================================================================

class TestRenderingHelpers:

    def test_render_img_modes(self, bgr_rect_image):
        gray = cv2.cvtColor(bgr_rect_image, cv2.COLOR_BGR2GRAY)
        contours, _ = ip.extract_contours_from_bgr(bgr_rect_image, 128, 50.0)

        # Grayscale без контуров конвертируется в BGR без мутации
        vis_empty = ip.render_img(gray, contours=None, rectangle=True, center=True)
        assert vis_empty.shape == (200, 200, 3)

        # С контуром, ограничивающим прямоугольником и центром
        vis_full = ip.render_img(bgr_rect_image, contours=contours[0], rectangle=True, center=True)
        assert vis_full.shape == bgr_rect_image.shape
        assert not np.array_equal(vis_full, bgr_rect_image)

    def test_render_roi_contours_and_ocr_preview(self):
        patch = np.zeros((20, 30), dtype=np.uint8)
        cnt = np.array([[[2, 2]], [[10, 2]], [[10, 10]], [[2, 10]]], dtype=np.int32)

        vis_roi = ip._render_roi_contours(patch, [cnt], cnt, name="ROI1", thr=120, min_len=15, scale=4)
        assert vis_roi.shape == (80, 120, 3)

        # Проверка _render_ocr_preview с коротким и слишком длинным текстом
        prep = np.zeros((100, 300), dtype=np.uint8)
        vis_short = ip._render_ocr_preview(prep, "ABC-123")
        vis_long = ip._render_ocr_preview(prep, "A" * 50)
        assert vis_short.ndim == 3
        assert vis_long.ndim == 3
