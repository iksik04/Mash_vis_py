import sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pytest

# Добавляем корень проекта в sys.path (для tests/test_ocr.py это .parent.parent)
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend import ocr
from backend import constants as c


# =====================================================================
# Фикстуры
# =====================================================================

@pytest.fixture
def sample_patch():
    """Небольшое синтетическое изображение для проверки препроцессинга и OCR."""
    img = np.full((30, 80, 3), 255, dtype=np.uint8)
    img[10:20, 20:60] = (0, 0, 0)
    return img


# =====================================================================
# Тесты для getTextFromImg
# =====================================================================

class TestGetTextFromImg:

    @patch("backend.ocr.pytesseract.image_to_string", return_value="  ABC-123 \n\t ")
    def test_basic_recognition_and_strip(self, mock_tesseract, sample_patch):
        result = ocr.getTextFromImg(sample_patch, ocr_bin_threshold=128)

        # Проверяем, что пробелы и переносы строк по краям удалены
        assert result == "ABC-123"
        assert isinstance(result, str)

        # Проверяем вызов Tesseract с параметрами по умолчанию
        mock_tesseract.assert_called_once()
        args, kwargs = mock_tesseract.call_args
        prep_img = args[0]
        assert prep_img.ndim == 2
        assert kwargs["lang"] == "eng"
        assert "--oem 3" in kwargs["config"]
        assert "--psm 6" in kwargs["config"]
        if c.OCR_TEST_ALLOWLIST:
            assert f"-c tessedit_char_whitelist={c.OCR_TEST_ALLOWLIST}" in kwargs["config"]

    @patch("backend.ocr.pytesseract.image_to_string", return_value="98765")
    def test_allowlist_and_custom_params(self, mock_tesseract, sample_patch):
        text = ocr.getTextFromImg(
            sample_patch,
            ocr_bin_threshold=150,
            allowlist="0123456789",
            lang="rus",
            psm=7,
            oem=1,
            min_side=120,
        )

        assert text == "98765"
        args, kwargs = mock_tesseract.call_args
        prep_img = args[0]

        # Короткая сторона 30 при min_side=120 должна увеличиться в 4 раза -> (120, 320)
        assert prep_img.shape == (120, 320)
        assert kwargs["lang"] == "rus"
        assert kwargs["config"] == "--oem 1 --psm 7 -c tessedit_char_whitelist=0123456789"

    @patch("backend.ocr.pytesseract.image_to_string", return_value="NO_FILTER")
    def test_empty_allowlist_omits_whitelist_flag(self, mock_tesseract, sample_patch):
        ocr.getTextFromImg(sample_patch, ocr_bin_threshold=128, allowlist="")

        _, kwargs = mock_tesseract.call_args
        assert "tessedit_char_whitelist" not in kwargs["config"]
        assert kwargs["config"] == "--oem 3 --psm 6"

    @patch("backend.ocr.pytesseract.image_to_string", return_value="DEBUG_OK")
    def test_debug_mode_returns_tuple(self, mock_tesseract, sample_patch):
        res = ocr.getTextFromImg(
            sample_patch,
            ocr_bin_threshold=128,
            min_side=100,
            debug=True,
        )

        assert isinstance(res, tuple)
        assert len(res) == 2
        text, prep_img = res
        assert text == "DEBUG_OK"
        assert isinstance(prep_img, np.ndarray)
        assert prep_img.ndim == 2
        assert prep_img.shape == (100, 267)

    def test_invalid_image_propagates_preprocess_error(self):
        # Ошибки валидации из OCR_imgPreprocess должны пробрасываться до вызова Tesseract
        with pytest.raises(ValueError, match="img is empty"):
            ocr.getTextFromImg(None, ocr_bin_threshold=128)
