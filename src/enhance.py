import cv2
import numpy as np


class Enhance:
    def __init__(self, c):
        self.c = c
        self.reference = None
        self.gamma = np.uint8(255 * (np.arange(256) / 255) ** c.gamma)
        self.contrast = cv2.createCLAHE(clipLimit=c.contrast)

    def apply(self, frame):
        c = self.c
        if c.stabilize:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if self.reference is None:
                self.reference = gray
            else:
                try:
                    _, warp = cv2.findTransformECC(
                        self.reference,
                        gray,
                        np.eye(2, 3, dtype=np.float32),
                        cv2.MOTION_TRANSLATION,
                        (
                            cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS,
                            c.iterations,
                            c.epsilon,
                        ),
                    )
                    if np.max(np.abs(warp[:, 2])) <= c.max_shift:
                        frame = cv2.warpAffine(
                            frame,
                            warp,
                            gray.shape[::-1],
                            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                            borderMode=cv2.BORDER_REPLICATE,
                        )
                except cv2.error:
                    pass
        if c.mode == "night":
            return cv2.LUT(frame, self.gamma)
        if c.mode == "rain":
            return cv2.medianBlur(frame, c.rain_kernel)
        if c.mode == "fog":
            lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
            lab[:, :, 0] = self.contrast.apply(lab[:, :, 0])
            return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        return frame


def obscure(frame, tracks, c):
    if c.privacy == "private":
        return frame
    if c.privacy == "full":
        h, w = frame.shape[:2]
        d = c.blur_reduction
        small = cv2.resize(
            frame, (max(1, w // d), max(1, h // d)), interpolation=cv2.INTER_AREA
        )
        return cv2.resize(cv2.GaussianBlur(small, (0, 0), c.sigma / d), (w, h))
    for track in tracks:
        x, y, r, b = track.box
        roi = frame[y:b, x:r]
        if roi.size:
            roi[:] = cv2.GaussianBlur(roi, (0, 0), c.sigma)
    return frame
