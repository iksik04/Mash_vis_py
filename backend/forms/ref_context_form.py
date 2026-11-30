from dataclasses import dataclass

from .. import constants as c


class FormError(ValueError):
    """form validation error. `field` — field name."""

    def __init__(self, field: str, message: str):
        super().__init__(f"{field}: {message}")
        self.field = field
        self.message = message


@dataclass
class RefContextForm:
    """Validated values of RefContext.
    """

    json_name: str
    ref_img_name: str
    ref_bin_img_name: str
    bin_threshold: int
    min_contour_len: int

    @classmethod
    def from_strings(
        cls,
        json_name: str,
        ref_img_name: str,
        ref_bin_img_name: str,
        bt_txt: str,
        ml_txt: str,
        default_bt: int,
        default_ml: int,
    ) -> "RefContextForm":
        json_name = (json_name or "").strip() or c.REF_CONTEXT_JSON_NAME
        ref_img_name = (ref_img_name or "").strip() or c.REF_IMG_NAME
        ref_bin_img_name = (ref_bin_img_name or "").strip() or c.REF_BIN_IMG_NAME

        bt = _parse_int(bt_txt, default_bt, "bin_threshold")
        if not (c.BT_MIN <= bt <= c.BT_MAX):
            raise FormError(
                "bin_threshold",
                f"must be in [{c.BT_MIN}, {c.BT_MAX}], got {bt}",
            )

        ml = _parse_int(ml_txt, default_ml, "min_contour_len")
        if ml < c.ML_MIN:
            raise FormError(
                "min_contour_len", f"must be >= {c.ML_MIN}, got {ml}"
            )

        return cls(
            json_name=json_name,
            ref_img_name=ref_img_name,
            ref_bin_img_name=ref_bin_img_name,
            bin_threshold=bt,
            min_contour_len=ml,
        )


def _parse_int(txt: str, default: int, field: str) -> int:
    txt = (txt or "").strip()
    if not txt:
        return int(default)
    try:
        return int(txt)
    except ValueError:
        raise FormError(field, f"cannot parse int from '{txt}'") from None