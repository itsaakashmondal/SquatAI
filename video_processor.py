"""Frame-synchronous pose annotations and JSON evidence; no squat verdicts."""
import argparse, json, math
from pathlib import Path
import cv2
from pose_tracker import PoseTracker
from skill_loader import load_assessment_skill

LINKS = [('shoulder','hip'),('hip','knee'),('knee','ankle'),('ankle','heel'),('heel','toe'),('ankle','toe')]

def annotate(frame, points):
    for side,color in [('left',(60,220,90)),('right',(240,170,40))]:
        def xy(name):
            p=points[f'{side}_{name}']; return None if p['x'] is None else (round(p['x']),round(p['y']))
        for a,b in LINKS:
            if xy(a) is not None and xy(b) is not None: cv2.line(frame,xy(a),xy(b),color,2)
        for name in ('shoulder','hip','knee','ankle','heel','toe'):
            if xy(name) is not None: cv2.circle(frame,xy(name),4,color,-1)
    count=sum(p['x'] is not None for p in points.values())
    cv2.putText(frame,f'Pose: {count}/12', (4,18),cv2.FONT_HERSHEY_SIMPLEX,min(.55,frame.shape[1]/400),(255,255,255),2)
    return frame

def process_video(source, output, tracker_factory=PoseTracker, progress=None):
    source=Path(source); output=Path(output)
    if not source.is_file(): raise ValueError('Input video not found')
    if source.stat().st_size > 100*1024*1024: raise ValueError('Video exceeds 100 MB prototype limit')
    if output.exists(): raise ValueError('Choose a new output folder')
    cap=cv2.VideoCapture(str(source)); writer=None; created=False; success=False
    try:
        if not cap.isOpened(): raise ValueError('Video cannot be decoded')
        fps=cap.get(cv2.CAP_PROP_FPS); w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not math.isfinite(fps) or fps<=0 or w<=0 or h<=0: raise ValueError('Invalid video metadata')
        if w*h>3840*2160: raise ValueError('Resolution exceeds prototype limit')
        floor=load_assessment_skill()['app_heuristics']['parameters']['landmark_visibility_floor']['value']
        output.mkdir(parents=True); created=True
        writer=cv2.VideoWriter(str(output/'annotated.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h))
        if not writer.isOpened(): raise RuntimeError('Cannot create annotated video')
        frames=[]
        with tracker_factory(floor) as tracker:
            while True:
                ok,frame=cap.read()
                if not ok: break
                i=len(frames)
                if i>=min(3600,math.ceil(60*fps)): raise ValueError('Video exceeds 60 seconds or 3600 frames')
                if frame.shape[:2]!=(h,w): raise ValueError('Changing frame dimensions unsupported')
                points=tracker.track(frame)
                frames.append({'frame':i,'timestamp_s':i/fps,'landmarks':points})
                writer.write(annotate(frame,points))
                if progress: progress(i+1)
        if not frames: raise ValueError('No readable frames')
        writer.release(); writer=None
        report={'fps':fps,'width':w,'height':h,'timestamp_basis':'nominal constant FPS; variable frame rate not verified','frame_count':len(frames),'visibility_floor':floor,'pose_frames':sum(any(p['x'] is not None for p in f['landmarks'].values()) for f in frames),'frames':frames,'limitations':['Pose points are model estimates, not anatomical ground truth','Camera suitability and barbell not assessed','No squat verdicts','Audio omitted; decode completeness not guaranteed']}
        (output/'landmarks.json').write_text(json.dumps(report,allow_nan=False),encoding='utf-8')
        success=True
        return report
    finally:
        cap.release()
        if writer is not None: writer.release()
        if created and not success:
            import shutil
            shutil.rmtree(output)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('video'); p.add_argument('output'); a=p.parse_args()
    try:
        r=process_video(a.video,a.output,progress=lambda n: print(f'Processed {n} frames') if n%30==0 else None)
        print(f"Processed {r['frame_count']} frames; {r['pose_frames']} with visible pose points. No verdicts generated.")
    except Exception as e: p.exit(1,f'Processing failed: {e}\n')
