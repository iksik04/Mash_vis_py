import cv2
import numpy as np

from . import constants as c


def get_angle(img1, img2):
    orb = cv2.ORB_create()
    kp1, des1 = orb.detectAndCompute(img1, None)
    kp2, des2 = orb.detectAndCompute(img2, None)

    if des1 is None or des2 is None:
        print("--ERR: get_angle des1 or des2 is None")
        return float('nan')

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = bf.match(des1, des2)
    matches = sorted(matches, key=lambda x: x.distance)
    matches = matches[:50]
    if not matches:
        print("--ERR: get_angle matches is False")
        return float('nan')

    src_pts = np.float32([kp1[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)

    M, _ = cv2.estimateAffinePartial2D(src_pts, dst_pts)
    if M is None:
        print("--ERR: get_angle M is None")
        return float('nan')

    return float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))


"""
Binarize the image, find external contours, filter by arc length,
and return (bin_img, ext_contour, center) of the longest contour.
"""
def extract_main_contour(bgr_img, low_threshold, min_length):
    if bgr_img.ndim == 2:
        gray_img = bgr_img
    else: 
        gray_img = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2GRAY)

    _, bin_img = cv2.threshold(gray_img, low_threshold, 255, cv2.THRESH_BINARY)

    '''# DEBAG
    cv2.namedWindow("DEBAG1")
    cv2.namedWindow("DEBAG2")
    cv2.imshow("DEBAG1", gray_img)
    cv2.imshow("DEBAG2", bin_img)'''

    contours, _ = cv2.findContours(bin_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filtered_contours = [
        cnt for cnt in contours
        if cv2.arcLength(cnt, True) >= min_length
    ]
    if not filtered_contours:
        return bin_img, None, None

    ext_contour = max(filtered_contours, key=lambda c: cv2.arcLength(c, True))
    center = cv2.minAreaRect(ext_contour)[0]
    return bin_img, ext_contour, center

"""
Find contours, filter by arc length,
and return list contours.
"""
def extract_contours(bin_img, min_length):
    contours, _ = cv2.findContours(bin_img, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    filtered_contours = [
        cnt for cnt in contours
        if cv2.arcLength(cnt, True) >= min_length
    ]
    if not filtered_contours:
        print("--ERR: extract_main_contour no contours found")

    return filtered_contours

def extract_contours_from_bgr(bgr_img, low_threshold, min_length):
    if bgr_img.ndim == 2:
        gray = bgr_img
    else:
        gray = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2GRAY)
    _, bin_img = cv2.threshold(gray, low_threshold, 255, cv2.THRESH_BINARY)
    return extract_contours(bin_img, min_length), bin_img

"""
Pick the main (longest) contour from `contours`, ignoring contours whose
bounding box covers the whole patch (border frame).

Returns the selected contour, or None if nothing suitable is found.
"""
def pick_main_contour(contours, patch_w, patch_h):
    if not contours:
        return None
    filtered = []
    for cnt in contours:
        # контур считается «рамкой», если его bbox совпадает с bbox патча
        x, y, w, h = cv2.boundingRect(cnt)
        if w >= patch_w - 1 and h >= patch_h - 1:
            continue
        filtered.append(cnt)
    if not filtered:
        return None
    return max(filtered, key=lambda c: cv2.arcLength(c, True))

"""
Sharpen `frame` via detail enhancement and an optional unsharp kernel.

`k` scales the laplacian-style sharpening kernel.
"""
def img_sharpen(frame, k):

    #sharpened = cv2.detailEnhance(frame, sigma_s=10, sigma_r=0.15)

    
    kernel = np.array([[ 0, -k,  0],
                   [-k,  1+4*k, -k],
                   [ 0, -k,  0]], np.float32)

    
    '''
    kernel = np.array([[-k, -k, -k],
                           [-k,  1+9*k, -k],
                           [-k, -k, -k]])
                           '''
    sharpened = cv2.filter2D(frame, -1, kernel)

    return sharpened

"""
Preprocess a BGR image for Tesseract OCR.

Steps:
  1. BGR -> grayscale (if needed).
  2. Hard binarization with `ocr_bin_threshold` (cv2.THRESH_BINARY).
     The threshold must be chosen so that no inversion is required:
     the text should end up BLACK on WHITE background.
  3. Auto-upscale small images so the shorter side reaches at least
     `min_side` px (capped at `_OCR_MAX_SCALE`), preserving aspect ratio.
     Larger images are left untouched.

Parameters
----------
img : np.ndarray
    Input image (BGR or already grayscale).
ocr_bin_threshold : int
    Threshold used for cv2.threshold(..., THRESH_BINARY).
min_side : int
    Target minimum side (px) for auto-upscale. Default 100.
debug : bool
    If True, returns (prep_img, debug_imgs) where debug_imgs is a dict
    with intermediate results: {"gray": ..., "bin": ...}. If False,
    returns prep_img only.

Returns
-------
prep_img : np.ndarray
    uint8 single-channel image ready for pytesseract.
debug_imgs : dict  (only when debug=True)
"""
_OCR_MAX_SCALE = 10.0

def OCR_imgPreprocess(img, ocr_bin_threshold, min_side=100, debug=False):
    if img is None or img.size == 0:
        raise ValueError("--ERR: OCR_imgPreprocess img is empty")
    if not isinstance(ocr_bin_threshold, (int, np.integer)):
        raise ValueError("--ERR: OCR_imgPreprocess ocr_bin_threshold must be int")
    ocr_bin_threshold = int(ocr_bin_threshold)
    if not (0 <= ocr_bin_threshold <= 255):
        raise ValueError("--ERR: OCR_imgPreprocess ocr_bin_threshold out of [0,255]")
    if not isinstance(min_side, (int, np.integer)) or int(min_side) <= 0:
        raise ValueError("--ERR: OCR_imgPreprocess min_side must be positive int")
    min_side = int(min_side)

    # 1) grayscale
    if img.ndim == 2:
        gray = img
    else:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 2) resize
    h, w = gray.shape[:2]
    short = min(h, w)
    if short < min_side:
        scale = min(min_side / float(short), _OCR_MAX_SCALE)
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))
        resized = cv2.resize(gray, (new_w, new_h),
                                interpolation=cv2.INTER_CUBIC)
    else:
        resized = gray

    h, w = resized.shape[:2]
    # 2) hard binarization (no inversion)
    _, bin_img = cv2.threshold(resized, ocr_bin_threshold, 255, cv2.THRESH_BINARY)

    if debug:
        return bin_img, {"gray": gray, "bin": bin_img}
    return bin_img