import cv2
import numpy as np
from dataclasses import dataclass, field

from .. import constants as c
from .. import img_process as ip
from ..ocr import getTextFromImg


@dataclass
class ValidationResult:
    ok: bool
    stage: str
    rois: dict = field(default_factory=dict)
    symbols_info: dict = field(default_factory=dict)
    message: str = ""

    # --- visualization data ---
    ext_contour_ok: bool | None = None
    cur_center: tuple | None = None
    delta_angle: float | None = None
    cur_ext_contour: np.ndarray | None = None
    roi_contours: dict = field(default_factory=dict)      # name -> contour | None
    roi_texts: dict = field(default_factory=dict)         # name -> str
    roi_contour_failed: dict = field(default_factory=dict)  # name -> bool
    roi_symbols_failed: dict = field(default_factory=dict)  # name -> bool


def checkExtContour(ref_contour, cur_contour):
    if ref_contour is None or cur_contour is None:
        return None
    match_value = cv2.matchShapes(ref_contour, cur_contour, cv2.CONTOURS_MATCH_I1, 0.0)
    return match_value <= c.EXT_COUNTUR_MATCH_THRESHOLD


def checkROIcontours(ref_rois, cur_rois, multi_roi):
    """Returns (results, contours): results — name->bool|None,
    contours — name->found contour in patch coordinates (or None)."""
    results = {}
    contours = {}
    for name, roi in multi_roi.rois.items():
        ref_patch = ref_rois.get(name)
        cur_patch = cur_rois.get(name)

        if ref_patch is None or cur_patch is None:
            results[name] = None          # SKIP
            contours[name] = None
            continue
        if roi.main_contour is None:
            results[name] = None          # SKIP
            contours[name] = None
            continue

        thr = roi.cont_bin_threshold if roi.cont_bin_threshold is not None \
              else multi_roi.reference.ref_low_threshold
        min_len = roi.min_ext_cont_len if roi.min_ext_cont_len is not None \
                  else c.MIN_ROI_CONTOUR_LENGTH

        roi_contours, _ = ip.extract_contours_from_bgr(cur_patch, thr, min_len)
        cur_contour = ip.pick_main_contour(roi_contours,
                                           cur_patch.shape[1],
                                           cur_patch.shape[0])
        if cur_contour is None:
            results[name] = None          # SKIP
            contours[name] = None
            continue

        match = cv2.matchShapes(roi.main_contour, cur_contour,
                                cv2.CONTOURS_MATCH_I1, 0.0)
        results[name] = match <= c.ROI_CONTOUR_MATCH_THRESHOLD
        contours[name] = cur_contour
    return results, contours


def checkROIsymbols(cur_rois, multi_roi, tess_allowlist=c.OCR_TEST_ALLOWLIST):
    """Returns (results, info, texts):
    results — name->bool|None, info — name->{"expected","recognized"},
    texts   — name->recognized text ("" if unrecognized or not used)."""
    if not isinstance(tess_allowlist, str) or tess_allowlist == "":
        raise ValueError("--ERR: checkROIsymbols tess_allowlist must be a non-empty str")

    results = {}
    info = {}
    texts = {}
    for name, roi in multi_roi.rois.items():
        if not roi.OCR_allowlist:
            results[name] = None
            texts[name] = ""
            continue

        cur_patch = cur_rois.get(name)
        if cur_patch is None:
            results[name] = None
            texts[name] = ""
            continue

        thr = roi.ocr_bin_threshold if roi.ocr_bin_threshold is not None \
              else multi_roi.reference.ref_low_threshold
        if roi.OCR_allowlist != "None":
            text = getTextFromImg(cur_patch,
                                ocr_bin_threshold=thr,
                                allowlist=tess_allowlist)

            results[name] = (text != "" and text == roi.OCR_allowlist)
            info[name] = {"expected": roi.OCR_allowlist, "recognized": text}
            texts[name] = text
    return results, info, texts


def validate(frame, multi_roi):

    cur = ip.CurImgContext(
        bgr_img=frame,
        ref_low_threshold=multi_roi.reference.ref_low_threshold,
        min_ext_contour_length=multi_roi.reference.min_ext_contour_length,
    )
    cur.reference = multi_roi.reference
    cur.build_cur_context()

    # --- Stage 1: external contour --------------------------------------
    ext_val = checkExtContour(cur.reference.ext_contour, cur.ext_contour)
    if ext_val is not True:                     # NG or SKIP
        result = ValidationResult(
            ok=False, stage="ext_contour",
            message="external contour mismatch" if ext_val is False
                    else "external contour unavailable",
            ext_contour_ok=ext_val,
            cur_center=cur.center,
            delta_angle=cur.delta_angle,
            cur_ext_contour=cur.ext_contour,
        )
        return result

    # --- Stage 2: ROI contours ------------------------------------------
    ref_rois = multi_roi.extract_all(frame=cur.reference.bgr_img,
                                     ref_center=cur.reference.center,
                                     delta_angle=0.0)
    cur_rois = multi_roi.extract_all(frame=cur.bgr_img,
                                     ref_center=cur.center,
                                     delta_angle=cur.delta_angle)
    roi_vals, roi_contours = checkROIcontours(ref_rois, cur_rois, multi_roi)

    # --- Stage 3: ROI symbols -------------------------------------------
    sym_vals, sym_info, roi_texts = checkROIsymbols(cur_rois, multi_roi)

    failed_cont = [n for n, v in roi_vals.items() if v is False]
    failed_sym  = [n for n, v in sym_vals.items() if v is False]
    ok = not failed_cont and not failed_sym

    if ok:
        stage = "ok"
    elif failed_cont and not failed_sym:
        stage = "roi_contours"
    elif failed_sym and not failed_cont:
        stage = "roi_symbols"
    else:
        stage = "roi_contours"

    if stage == "ok":
        message = ""
    elif stage == "roi_contours":
        message = f"failed ROIs (contours): {', '.join(failed_cont)}"
    else:  # roi_symbols
        message = f"failed ROIs (symbols): {', '.join(failed_sym)}"

    rois_combined = {}
    for name in multi_roi.rois:
        vals = [d.get(name) for d in (roi_vals, sym_vals)]
        if any(v is False for v in vals):
            rois_combined[name] = False
        elif any(v is True for v in vals):
            rois_combined[name] = True
        else:
            rois_combined[name] = None

    roi_contour_failed = {n: (v is False) for n, v in roi_vals.items()}
    roi_symbols_failed = {n: (v is False) for n, v in sym_vals.items()}

    result = ValidationResult(
        ok=ok, stage=stage,
        rois=rois_combined,
        symbols_info=sym_info,
        message=message,
        ext_contour_ok=ext_val,
        cur_center=cur.center,
        delta_angle=cur.delta_angle,
        cur_ext_contour=cur.ext_contour,
        roi_contours=roi_contours,
        roi_texts=roi_texts,
        roi_contour_failed = roi_contour_failed,
        roi_symbols_failed = roi_symbols_failed
    )
    return result


def format_result(r: ValidationResult) -> str:
    """Return the validation report as a string suitable for
    `ui.text_log.appendPlainText(...)`."""
    lines = ["=" * 60]
    if r.ok:
        lines.append("--VAL OVERALL --OK")
        lines.append("=" * 60)
        return "\n".join(lines)

    lines.append(f"--VAL OVERALL --NG  (stage: {r.stage})")
    if r.stage == "ext_contour":
        lines.append(f"       {r.message}")
        lines.append("=" * 60)
        return "\n".join(lines)

    for name, v in r.rois.items():
        if v is False and name in r.symbols_info:
            exp = r.symbols_info[name]["expected"]
            rec = r.symbols_info[name]["recognized"]
            lines.append(f"       ROI '{name}' --NG expected '{exp}', recognized '{rec}'")
        else:
            tag = "--OK" if v is True else "--NG" if v is False else "--SKIP"
            lines.append(f"       ROI '{name}' {tag}")
    if r.message:
        lines.append(f"       {r.message}")
    lines.append("=" * 60)
    return "\n".join(lines)