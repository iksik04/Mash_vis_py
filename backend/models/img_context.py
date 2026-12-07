from dataclasses import dataclass
import numpy as np

from .. import geometry
from ..img_process import extract_main_contour, get_angle


def _arr_info(a):
    return "None" if a is None else f"ndarray(shape={a.shape}, dtype={a.dtype})"


def _contour_info(c):
    return "None" if c is None else f"contour(points={len(c)}, shape={c.shape})"


"""
keeps info about reference image
"""
@dataclass
class RefImgContext:
    bgr_img: np.ndarray
    ref_low_threshold: int
    min_ext_contour_length: float

    bin_img: np.ndarray | None = None
    ext_contour: np.ndarray | None = None
    center: tuple | None = None
    ref_img_name: str | None = None
    ref_bin_img_name: str | None = None

    def build_ref_context(self):
        self.bin_img, self.ext_contour, self.center = extract_main_contour(
            self.bgr_img, self.ref_low_threshold, self.min_ext_contour_length
        )

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(\n"
            f"  bgr_img            = {_arr_info(self.bgr_img)},\n"
            f"  bin_img            = {_arr_info(self.bin_img)},\n"
            f"  ext_contour        = {_contour_info(self.ext_contour)},\n"
            f"  center             = {self.center},\n"
            f"  ref_low_threshold  = {self.ref_low_threshold},\n"
            f"  min_ext_contour_length = {self.min_ext_contour_length},\n"
            f")"
        )


"""
keeps info about current image
"""
@dataclass
class CurImgContext:
    bgr_img: np.ndarray

    ref_low_threshold: int
    min_ext_contour_length: float

    delta_angle: float | None = None

    reference: RefImgContext | None = None
    bin_img: np.ndarray | None = None
    ext_contour: np.ndarray | None = None
    center: tuple | None = None

    def build_cur_context(self):
        self.bin_img, self.ext_contour, self.center = extract_main_contour(
            self.bgr_img, self.ref_low_threshold, self.min_ext_contour_length
        )

        if self.reference is not None:
            self.delta_angle = geometry.normalize_angle_deg(
                get_angle(self.reference.bgr_img, self.bgr_img)
            )

    def __repr__(self) -> str:
        ref_info = "None" if self.reference is None else type(self.reference).__name__
        return (
            f"{type(self).__name__}(\n"
            f"  reference          = {ref_info},\n"
            f"  bgr_img            = {_arr_info(self.bgr_img)},\n"
            f"  bin_img            = {_arr_info(self.bin_img)},\n"
            f"  ext_contour        = {_contour_info(self.ext_contour)},\n"
            f"  center             = {self.center},\n"
            f"  ref_low_threshold  = {self.ref_low_threshold},\n"
            f"  min_ext_contour_length = {self.min_ext_contour_length},\n"
            f"  delta_angle        = {self.delta_angle},\n"
            f")"
        )
