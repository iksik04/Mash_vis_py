import cv2

from .. import constants as c
"""
Grab a single frame from the camera at `cam_index` (default 0).

Requests 1920x1080 and releases the capture immediately.
Raises IOError if the frame cannot be read.
"""
def grab_frame(cam_index: int = c.CAM_INDEX):
    cap = cv2.VideoCapture(cam_index)
    try:
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, c.CAM_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, c.CAM_HEIGHT)

            ok, frame = cap.read()
            if ok and frame is not None:
                return frame
    finally:
        cap.release()
    raise IOError("--ERR: grab_frame can not get frame")



#if __name__ == "__main__":