"""MediaPipe adapter. Coordinates are image pixels, not physical distances."""
import math

INDICES = {'shoulder':11,'hip':23,'knee':25,'ankle':27,'heel':29,'toe':31}

def extract_landmarks(landmarks, width, height, floor):
    result = {}
    for side, offset in [('left',0),('right',1)]:
        for name, index in INDICES.items():
            p = landmarks[index+offset] if landmarks is not None else None
            valid = p is not None and all(math.isfinite(v) for v in (p.x,p.y,p.visibility)) and 0 <= p.x < 1 and 0 <= p.y < 1 and floor <= p.visibility <= 1
            result[f'{side}_{name}'] = {'x':float(p.x*width) if valid else None,'y':float(p.y*height) if valid else None,'visibility':float(p.visibility) if p is not None and math.isfinite(p.visibility) else None,'provenance':'estimated' if valid else 'missing'}
    return result

class PoseTracker:
    def __init__(self, floor):
        try:
            import mediapipe as mp
        except ImportError as e:
            raise RuntimeError('MediaPipe unavailable. Run setup.bat with Python 3.12.') from e
        self.pose = mp.solutions.pose.Pose(static_image_mode=False, model_complexity=1, smooth_landmarks=True, min_detection_confidence=0.5, min_tracking_confidence=0.5)
        self.floor = floor
    def __enter__(self): return self
    def __exit__(self,*args): self.pose.close()
    def track(self, frame):
        import cv2
        h,w = frame.shape[:2]
        output = self.pose.process(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
        return extract_landmarks(output.pose_landmarks.landmark if output.pose_landmarks else None,w,h,self.floor)
