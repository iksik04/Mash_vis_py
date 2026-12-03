import pytest
# Замените 'your_package' на реальное имя вашего пакета
from backend import constants as c
from backend.forms.ref_context_form import FormError, RefContextForm


def test_from_strings_valid():
    """Проверка успешного создания формы с валидными данными."""
    form = RefContextForm.from_strings(
        json_name=" custom.json ",
        ref_img_name=" img.png ",
        ref_bin_img_name=" bin.png ",
        bt_txt="128",
        ml_txt="50",
        default_bt=100,
        default_ml=10,
    )

    assert form.json_name == "custom.json"
    assert form.ref_img_name == "img.png"
    assert form.ref_bin_img_name == "bin.png"
    assert form.bin_threshold == 128
    assert form.min_contour_len == 50


@pytest.mark.parametrize("empty_val", ["", "   ", None])
def test_from_strings_defaults(empty_val):
    """Проверка подстановки значений по умолчанию при пустом вводе."""
    form = RefContextForm.from_strings(
        json_name=empty_val,
        ref_img_name=empty_val,
        ref_bin_img_name=empty_val,
        bt_txt=empty_val,
        ml_txt=empty_val,
        default_bt=c.BT_MIN,
        default_ml=c.ML_MIN,
    )

    assert form.json_name == c.REF_CONTEXT_JSON_NAME
    assert form.ref_img_name == c.REF_IMG_NAME
    assert form.ref_bin_img_name == c.REF_BIN_IMG_NAME
    assert form.bin_threshold == c.BT_MIN
    assert form.min_contour_len == c.ML_MIN


@pytest.mark.parametrize("bt_val", [c.BT_MIN, c.BT_MAX])
def test_bin_threshold_boundaries(bt_val):
    """Проверка граничных значений для bin_threshold."""
    form = RefContextForm.from_strings(
        json_name="a.json",
        ref_img_name="b.png",
        ref_bin_img_name="c.png",
        bt_txt=str(bt_val),
        ml_txt=str(c.ML_MIN),
        default_bt=100,
        default_ml=10,
    )
    assert form.bin_threshold == bt_val


@pytest.mark.parametrize("invalid_int", ["abc", "12.34", "10px"])
def test_invalid_int_parsing(invalid_int):
    """Проверка ошибки при передаче нечисловых строк."""
    with pytest.raises(FormError) as exc_info:
        RefContextForm.from_strings(
            json_name="a.json",
            ref_img_name="b.png",
            ref_bin_img_name="c.png",
            bt_txt=invalid_int,
            ml_txt="10",
            default_bt=100,
            default_ml=10,
        )
    assert exc_info.value.field == "bin_threshold"
    assert "cannot parse int" in exc_info.value.message


@pytest.mark.parametrize("out_of_bounds_bt", [c.BT_MIN - 1, c.BT_MAX + 1])
def test_bin_threshold_out_of_range(out_of_bounds_bt):
    """Проверка выхода bin_threshold за допустимые границы."""
    with pytest.raises(FormError) as exc_info:
        RefContextForm.from_strings(
            json_name="a.json",
            ref_img_name="b.png",
            ref_bin_img_name="c.png",
            bt_txt=str(out_of_bounds_bt),
            ml_txt=str(c.ML_MIN),
            default_bt=100,
            default_ml=10,
        )
    assert exc_info.value.field == "bin_threshold"
    assert "must be in" in exc_info.value.message


def test_min_contour_len_out_of_range():
    """Проверка выхода min_contour_len за минимальную границу."""
    with pytest.raises(FormError) as exc_info:
        RefContextForm.from_strings(
            json_name="a.json",
            ref_img_name="b.png",
            ref_bin_img_name="c.png",
            bt_txt=str(c.BT_MIN),
            ml_txt=str(c.ML_MIN - 1),
            default_bt=100,
            default_ml=10,
        )
    assert exc_info.value.field == "min_contour_len"
    assert "must be >=" in exc_info.value.message
