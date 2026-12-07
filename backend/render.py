import cv2
import numpy as np

from . import constants as c


_PREVIEW_MAX_WIDTH = 1000
_PREVIEW_MAX_HEIGHT_FACTOR = 2.0     # height limit = CAM_HEIGHT / factor

_OCR_TEXT_MAX_LEN_ON_IMG = 20
_OCR_FONT_SCALE = 1.3
_OCR_FONT_THICKNESS = 2


"""
renders image. Contour, rectangle and center are optional
"""
def render_img(
    image,
    contours=None,
    rectangle=False,
    center=False,
    contour_color=c.GREEN,
    contour_width=c.CONTOUR_LINE_WIDTH,
    rect_color=c.GREEN,
    rect_width=c.RECT_LINE_WIDTH,
    center_color=c.GREEN,
    center_size=None,
    center_width=c.CENTER_LINE_WIDTH,
):
    if contours is None:
        contours = []
    elif isinstance(contours, np.ndarray):
        contours = (
            [contours]
            if contours.ndim in (2, 3) and contours.shape[-1] == 2
            else list(contours)
        )
    else:
        contours = list(contours)

    if len(contours) == 0:
        contours = None

    if len(image.shape) == 2:
        canvas = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    else:
        canvas = image.copy()

    if contours is not None:
        cv2.drawContours(canvas, contours, -1, contour_color, contour_width)
    else:
        rectangle = False
        center = False

    if rectangle:
        rect = cv2.minAreaRect(max(contours, key=lambda cnt: cv2.arcLength(cnt, True)))
        box = cv2.boxPoints(rect)
        box = np.intp(box)
        cv2.drawContours(canvas, [box], 0, rect_color, rect_width)

    if center:
        if not rectangle:
            rect = cv2.minAreaRect(max(contours, key=lambda cnt: cv2.arcLength(cnt, True)))
        (cx, cy), (w, h), _ = rect
        cx, cy = int(cx), int(cy)
        if center_size is None:
            if rect is not None:
                center_size = int(min(w, h) / 20)
            else:
                center_size = 100
        cv2.line(
            canvas,
            (cx - center_size, cy),
            (cx + center_size, cy),
            center_color,
            center_width,
        )
        cv2.line(
            canvas,
            (cx, cy - center_size),
            (cx, cy + center_size),
            center_color,
            center_width,
        )
    return canvas


def _resize_for_preview(img, cam_height=None):
    """Display-only resize: fit width to _PREVIEW_MAX_WIDTH when possible,
    never exceed CAM_HEIGHT/2 in height. Aspect ratio preserved."""
    if cam_height is None:
        cam_height = c.CAM_HEIGHT
    h, w = img.shape[:2]
    s_w = _PREVIEW_MAX_WIDTH / float(w) if w else 1.0
    s_h = (cam_height / _PREVIEW_MAX_HEIGHT_FACTOR) / float(h) if h else 1.0
    s = min(s_w, s_h)
    if s <= 0:
        return img
    new_w = max(1, int(round(w * s)))
    new_h = max(1, int(round(h * s)))
    interp = cv2.INTER_AREA if s < 1.0 else cv2.INTER_CUBIC
    return cv2.resize(img, (new_w, new_h), interpolation=interp)


def _render_roi_contours(patch, contours, main_cnt, name, thr, min_len,  scale=5):
    vis = cv2.resize(
        patch, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST
    )
    if vis.ndim == 2:
        vis = cv2.cvtColor(vis, cv2.COLOR_GRAY2BGR)
    if contours:
        scaled = [(cnt * scale).astype(np.int32) for cnt in contours]
        cv2.drawContours(vis, scaled, -1, c.GREEN, c.CONTOUR_LINE_WIDTH)
    if main_cnt is not None:
        scaled_main = (main_cnt * scale).astype(np.int32)
        cv2.drawContours(vis, [scaled_main], -1, c.BLUE, c.RECT_LINE_WIDTH)
    return vis


def _render_ocr_preview(prep_img, text):
    vis = _resize_for_preview(prep_img)
    if vis.ndim == 2:
        vis = cv2.cvtColor(vis, cv2.COLOR_GRAY2BGR)
    label = text
    fits = len(label) <= _OCR_TEXT_MAX_LEN_ON_IMG
    if fits:
        (tw, _), _ = cv2.getTextSize(
            label,
            cv2.FONT_HERSHEY_SIMPLEX,
            _OCR_FONT_SCALE,
            _OCR_FONT_THICKNESS,
        )
        fits = (tw + 10) <= vis.shape[1]
    if not fits:
        label = "Text in cmd"
    cv2.putText(
        vis,
        f"OCR: {label}",
        (5, 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        _OCR_FONT_SCALE,
        c.GREEN,
        _OCR_FONT_THICKNESS,
        cv2.LINE_AA,
    )
    return vis
