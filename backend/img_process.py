import cv2
import numpy as np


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

#------------------------------------------------------------------------------------
# Contours
#------------------------------------------------------------------------------------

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

#------------------------------------------------------------------------------------
# Filters
#------------------------------------------------------------------------------------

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
