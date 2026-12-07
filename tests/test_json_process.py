import sys
import json
from pathlib import Path
import numpy as np
import pytest

# Добавляем корень проекта в sys.path (для tests/test_json_process.py это .parent.parent)
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend import json_process as jp
from backend.img_process import RefImgContext
from backend.models.roi import SingleROI, MultiROI


# =====================================================================
# Фикстуры
# =====================================================================

@pytest.fixture
def built_ref_context():
    """Создаёт и инициализирует RefImgContext с синтетическим изображением."""
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    img[30:70, 30:70] = (255, 255, 255)
    ctx = RefImgContext(bgr_img=img, ref_low_threshold=128, min_ext_contour_length=40.0)
    ctx.build_ref_context()
    return ctx


@pytest.fixture
def populated_multi_roi(built_ref_context):
    """Создаёт MultiROI с двумя ROI разных типов (OCR и contour)."""
    multi = MultiROI(reference=built_ref_context)

    roi_ocr = SingleROI(
        name="serial_num",
        offset=(10.5, -20.0),
        width=80.0,
        height=25.0,
        rotation_angle=5.0,
        OCR_allowlist="0123456789",
        ocr_bin_threshold=140,
        cont_bin_threshold=99,  # не должно попасть в JSON при mode="ocr"
        min_ext_cont_len=12.0,
    )

    cnt = np.array([[[1, 2]], [[10, 2]], [[10, 15]], [[1, 15]]], dtype=np.int32)
    roi_cnt = SingleROI(
        name="logo_shape",
        offset=(-15.0, 30.0),
        width=50.0,
        height=50.0,
        rotation_angle=0.0,
        OCR_allowlist="IGNORED",  # не должно попасть в JSON при mode="contour"
        main_contour=cnt,
        ocr_bin_threshold=111,
        cont_bin_threshold=120,
        min_ext_cont_len=35.5,
    )

    multi.add(roi_ocr)
    multi.add(roi_cnt)
    return multi


# =====================================================================
# Вспомогательные функции
# =====================================================================

class TestHelpers:

    def test_ensure_ext(self):
        assert jp._ensure_ext("config", ".json") == "config.json"
        assert jp._ensure_ext("config.json", ".json") == "config.json"
        assert jp._ensure_ext("CONFIG.JSON", ".json") == "CONFIG.JSON"

    def test_check_version(self):
        jp._check_version({"version": 1}, expected_version=2, caller="test")
        jp._check_version({"version": 2}, expected_version=2, caller="test")

        with pytest.raises(ValueError, match="no 'version' field"):
            jp._check_version({}, expected_version=2, caller="test")

        with pytest.raises(ValueError, match="version mismatch"):
            jp._check_version({"version": 99}, expected_version=2, caller="test")

    def test_require_keys(self):
        data = {"a": 1, "params": {"x": 10}}
        jp._require_keys(data, ("a",), "test")
        jp._require_keys(data, ("x",), "test", section="params")

        with pytest.raises(ValueError, match="missing field: 'b'"):
            jp._require_keys(data, ("b",), "test")

        with pytest.raises(ValueError, match="missing field: 'missing_sec'"):
            jp._require_keys(data, ("x",), "test", section="missing_sec")

        with pytest.raises(ValueError, match="missing field: 'params.y'"):
            jp._require_keys(data, ("y",), "test", section="params")

    def test_parse_pair(self):
        assert jp._parse_pair([10, 20.5], "pt", "test") == (10.0, 20.5)

        with pytest.raises(ValueError, match="must be \\[a, b\\]"):
            jp._parse_pair([1], "pt", "test")

        with pytest.raises(ValueError, match="non-numeric"):
            jp._parse_pair(["abc", 2], "pt", "test")

    def test_contour_roundtrip(self):
        assert jp._contour_to_list(None) is None
        assert jp._contour_from_list(None) is None

        cnt = np.array([[[0, 0]], [[10, 5]], [[5, 10]]], dtype=np.int32)
        as_list = jp._contour_to_list(cnt)
        assert as_list == [[0.0, 0.0], [10.0, 5.0], [5.0, 10.0]]

        restored = jp._contour_from_list(as_list)
        assert restored.shape == (3, 1, 2)
        assert restored.dtype == np.int32
        np.testing.assert_array_equal(restored, cnt)


# =====================================================================
# Сериализация RefImgContext
# =====================================================================

class TestRefImgContextIO:

    def test_save_unbuilt_context_raises(self):
        img = np.zeros((50, 50, 3), dtype=np.uint8)
        unbuilt = RefImgContext(bgr_img=img, ref_low_threshold=128, min_ext_contour_length=10.0)

        with pytest.raises(ValueError, match="not built"):
            jp.save_ref_context(unbuilt)

    def test_save_and_read_ref_context_roundtrip(self, tmp_path, built_ref_context):
        out_dir = str(tmp_path / "ref_ctx")
        saved_path = jp.save_ref_context(
            built_ref_context,
            output_dir=out_dir,
            json_name="my_ref",          # без расширения -> должно добавиться .json
            ref_img_name="ref_bgr",      # должно добавиться расширение из константы
            ref_bin_img_name="ref_bin",
            version=1,
        )

        assert Path(saved_path).is_file()

        loaded = jp.read_ref_context(saved_path, expected_version=1)
        assert loaded.ref_low_threshold == built_ref_context.ref_low_threshold
        assert loaded.min_ext_contour_length == pytest.approx(built_ref_context.min_ext_contour_length)
        np.testing.assert_allclose(loaded.center, built_ref_context.center, atol=1e-5)
        np.testing.assert_array_equal(loaded.ext_contour, built_ref_context.ext_contour)
        assert loaded.bgr_img.shape == built_ref_context.bgr_img.shape
        assert loaded.bin_img.shape == built_ref_context.bin_img.shape

    def test_read_ref_context_missing_files(self, tmp_path):
        # Несуществующий JSON
        with pytest.raises(FileNotFoundError):
            jp.read_ref_context(str(tmp_path / "does_not_exist.json"))

        # Битый JSON
        bad_json = tmp_path / "bad.json"
        bad_json.write_text("{not valid json", encoding="utf-8")
        with pytest.raises(ValueError, match="invalid JSON"):
            jp.read_ref_context(str(bad_json))

        # Валидный JSON, но отсутствует файл изображения
        orphan_json = tmp_path / "orphan.json"
        orphan_json.write_text(json.dumps({
            "version": 1,
            "reference_image": "missing.png",
            "reference_bin_image": "missing_bin.png",
            "reference_center": [50.0, 50.0],
            "reference_contour": [[0, 0], [10, 10]],
            "params": {"reference_low_threshold": 128, "min_ext_contour_length": 20.0},
        }), encoding="utf-8")
        with pytest.raises(IOError, match="failed to read image"):
            jp.read_ref_context(str(orphan_json))


# =====================================================================
# Сериализация MultiROI
# =====================================================================

class TestMultiROIIO:

    def test_save_multi_roi_validation_errors(self, tmp_path, populated_multi_roi):
        with pytest.raises(ValueError, match="multi_roi is None"):
            jp.save_MultiROI(None, "some_path.json")

        with pytest.raises(ValueError, match="must be a str"):
            jp.save_MultiROI(populated_multi_roi, None)

        with pytest.raises(FileNotFoundError, match="reference context file not found"):
            jp.save_MultiROI(populated_multi_roi, str(tmp_path / "missing_ref.json"))

    def test_save_and_read_multi_roi_roundtrip(self, tmp_path, built_ref_context, populated_multi_roi):
        # 1. Сохраняем RefImgContext в подпапку ctx/
        ref_json_path = jp.save_ref_context(
            built_ref_context,
            output_dir=str(tmp_path / "ctx"),
            json_name="ref.json",
        )

        # 2. Сохраняем MultiROI в соседнюю подпапку rois/ (проверим относительный путь)
        rois_dir = str(tmp_path / "rois")
        modes = {
            "serial_num": "ocr",
            "logo_shape": "contour",
        }
        multi_json_path = jp.save_MultiROI(
            populated_multi_roi,
            reference_context_path=ref_json_path,
            output_dir=rois_dir,
            json_name="rois.json",
            version=2,
            validation_modes=modes,
        )

        # Проверяем, что в JSON сохранился относительный путь к ref.json
        raw_saved = json.loads(Path(multi_json_path).read_text(encoding="utf-8"))
        assert not Path(raw_saved["reference_context_file"]).is_absolute()

        # 3. Загружаем обратно и сверяем поля
        loaded_multi = jp.read_MultiROI(multi_json_path, expected_version=2)
        assert loaded_multi.reference is not None
        assert set(loaded_multi.rois.keys()) == {"serial_num", "logo_shape"}

        # Проверка OCR ROI: параметры контура не должны были сохраниться
        ocr_roi = loaded_multi.get("serial_num")
        assert ocr_roi.offset == (10.5, -20.0)
        assert ocr_roi.width == 80.0
        assert ocr_roi.height == 25.0
        assert ocr_roi.rotation_angle == 5.0
        assert ocr_roi.OCR_allowlist == "0123456789"
        assert ocr_roi.ocr_bin_threshold == 140
        assert ocr_roi.cont_bin_threshold is None
        assert ocr_roi.main_contour is None
        assert ocr_roi.min_ext_cont_len == 12.0

        # Проверка Contour ROI: параметры OCR не должны были сохраниться
        cnt_roi = loaded_multi.get("logo_shape")
        assert cnt_roi.OCR_allowlist == ""
        assert cnt_roi.ocr_bin_threshold is None
        assert cnt_roi.cont_bin_threshold == 120
        assert cnt_roi.min_ext_cont_len == 35.5
        np.testing.assert_array_equal(
            cnt_roi.main_contour,
            populated_multi_roi.get("logo_shape").main_contour,
        )
