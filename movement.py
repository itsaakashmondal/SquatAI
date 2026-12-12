"""Prototype measurements, not verdicts. Pixel coordinates and nominal FPS."""
import argparse,json,math
from pathlib import Path
import cv2
import numpy as np
from skill_loader import load_assessment_skill
from video_processor import annotate

NAMES=('shoulder','hip','knee','ankle','heel','toe')
def point(f,s,n,floor=.5):
    p=f['landmarks'].get(s+'_'+n,{})
    if p.get('provenance')!='estimated' or any(not isinstance(p.get(k),(int,float)) or not math.isfinite(p[k]) for k in ('x','y','visibility')) or not floor<=p['visibility']<=1: return None
    return np.array([p['x'],p['y']])
def angle(a,b): return math.degrees(math.atan2(abs(a[1]-b[1]),abs(a[0]-b[0])))
def knee_angle(h,k,a):
    u=h-k; v=a-k; den=np.linalg.norm(u)*np.linalg.norm(v)
    return float(np.degrees(np.arccos(np.clip(np.dot(u,v)/den,-1,1)))) if den>0 else None

def detect_reps(y,scale,fps):
    # Hysteresis: require standing baseline, substantial descent and return.
    y=np.asarray(y,float); n=len(y); out=[]
    if n<5 or not np.isfinite(scale) or scale<=0: return out
    smooth=np.array([np.median(y[max(0,i-2):i+3]) if np.isfinite(y[max(0,i-2):i+3]).all() else np.nan for i in range(n)])
    baseline=None; start=None; bottom=None; standing=None
    for i,v in enumerate(smooth):
        if not np.isfinite(v): baseline=start=bottom=standing=None; continue
        if baseline is None: baseline=v; standing=i
        if start is None:
            if v<baseline: baseline=v
            if v-baseline<.15*scale: standing=i
            if v-baseline>.30*scale: start=standing; bottom=i
        else:
            if v>smooth[bottom]: bottom=i
            if v-baseline<.18*scale:
                if smooth[bottom]-baseline>.55*scale and (i-start)/fps>=.6: out.append((start,bottom,i))
                start=bottom=None; baseline=v; standing=i
    return out

def plate_candidate(frame,shoulder,torso,previous=None):
    # Dark, round plate silhouette; no shoulder coordinate used as a bar point.
    if shoulder is None or torso<10: return None
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
    circles=cv2.HoughCircles(cv2.medianBlur(gray,5),cv2.HOUGH_GRADIENT,1, max(10,torso*.3),param1=80,param2=18,minRadius=max(5,int(torso*.30)),maxRadius=max(6,int(torso*.65)))
    candidates=[]
    if circles is None: return None
    yy,xx=np.ogrid[:gray.shape[0],:gray.shape[1]]
    for x,y,r in circles[0]:
        if not (abs(x-shoulder[0])<.55*torso and -.95*torso<y-shoulder[1]<.05*torso): continue
        if previous is not None and np.linalg.norm(np.array([x,y])-previous)>.40*torso: continue
        inner=(xx-x)**2+(yy-y)**2<(.85*r)**2
        dark=float(np.mean(gray[inner]<45)) if inner.any() else 0
        if dark<.80: continue
        candidates.append((dark-.15*abs(x-shoulder[0])/torso,float(x),float(y),float(r)))
    candidates.sort(reverse=True)
    if not candidates or (len(candidates)>1 and candidates[0][0]-candidates[1][0]<.04): return None
    _,x,y,r=candidates[0]; return {'x':x,'y':y,'radius':r,'provenance':'estimated','method':'dark circular plate silhouette center; not verified shaft center'}

def analyze(data,video,output,annotated=None):
    doc=load_assessment_skill(); params={k:v['value'] for k,v in doc['app_heuristics']['parameters'].items()}; floor=params['landmark_visibility_floor']; minimum=params['min_valid_frame_fraction_per_rep']
    fs=data['frames']; fps=float(data['fps']); w,h=data['width'],data['height']; n=len(fs)
    if not n or n!=data['frame_count'] or not math.isfinite(fps) or fps<=0 or any(f['frame']!=i for i,f in enumerate(fs)): raise ValueError('Invalid landmark sequence')
    def p(i,s,k):
        v=point(fs[i],s,k,floor)
        return v if v is not None and 0<=v[0]<w and 0<=v[1]<h else None
    def valid(i,s,ks): return all(p(i,s,k) is not None for k in ks)
    def side_score(s,ids): return sum(valid(i,s,NAMES) for i in ids),sum(fs[i]['landmarks'][s+'_'+k].get('visibility') or 0 for i in ids for k in NAMES)
    side=max(('left','right'),key=lambda s:side_score(s,range(n)))
    lengths=[np.linalg.norm(p(i,side,'hip')-p(i,side,'knee')) for i in range(n) if valid(i,side,('hip','knee'))]; scale=float(np.median(lengths)) if lengths else 0
    reps=detect_reps([p(i,side,'hip')[1] if valid(i,side,('hip','knee','ankle')) else np.nan for i in range(n)],scale,fps)
    quality=[]
    if min(w,h)<480: quality.append('Low resolution: small landmark errors may materially affect measurements.')
    ratios=[]
    for i in range(n):
        if valid(i,side,('shoulder','hip')) and valid(i,'left',('shoulder',)) and valid(i,'right',('shoulder',)):
            t=np.linalg.norm(p(i,side,'shoulder')-p(i,side,'hip'))
            if t>0: ratios.append(abs(p(i,'left','shoulder')[0]-p(i,'right','shoulder')[0])/t)
    side_fraction=sum(r<=params['side_view_max_shoulder_separation_fraction_of_torso'] for r in ratios)/n
    if side_fraction<minimum: quality.append('Side-view proxy insufficient; camera suitability uncertain.')
    if not reps: quality.append('No complete repetitions detected; partial or missing movement possible.')
    cap=cv2.VideoCapture(str(video)); ac=cv2.VideoCapture(str(annotated)) if annotated else None
    output=Path(output); output.mkdir(parents=True,exist_ok=False); writer=cv2.VideoWriter(str(output/'movement_annotated.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h)); bars=[]; previous=None
    try:
        if not cap.isOpened() or not writer.isOpened(): raise ValueError('Video open/export failed')
        if abs(cap.get(cv2.CAP_PROP_FPS)-fps)>.01: raise ValueError('FPS mismatch')
        for i in range(n):
            ok,frame=cap.read()
            if not ok or frame.shape[:2]!=(h,w): raise ValueError('Video/landmark mismatch')
            if ac is not None:
                ok,overlay=ac.read()
                if not ok or overlay.shape!=frame.shape: raise ValueError('Annotated video mismatch')
            sh=p(i,side,'shoulder'); hip=p(i,side,'hip'); b=plate_candidate(frame,sh,np.linalg.norm(sh-hip),previous) if sh is not None and hip is not None else None
            # Reject abrupt radius changes on adjacent detected frames.
            if b and bars and bars[-1] and abs(b['radius']-bars[-1]['radius'])>.25*bars[-1]['radius']: b=None
            bars.append(b); previous=np.array([b['x'],b['y']]) if b else None
            annotate(frame,fs[i]['landmarks'])
            if b: cv2.circle(frame,(round(b['x']),round(b['y'])),round(b['radius']),(0,200,255),1); cv2.circle(frame,(round(b['x']),round(b['y'])),3,(0,200,255),-1)
            for j,(a,m,z) in enumerate(reps,1):
                if a<=i<=z:
                    cv2.putText(frame,f'Rep {j}'+(' bottom' if i==m else ''),(4,h-8),0,.35,(255,255,255),1)
                    for k in range(max(a,i-60),i):
                        if bars[k] and bars[k+1]: cv2.line(frame,(round(bars[k]['x']),round(bars[k]['y'])),(round(bars[k+1]['x']),round(bars[k+1]['y'])),(0,200,255),1)
            writer.write(frame)
        if cap.read()[0] or (ac is not None and ac.read()[0]): raise ValueError('Extra video frames')
    finally:
        cap.release(); writer.release()
        if ac is not None: ac.release()
    results=[]
    for j,(a,b,z) in enumerate(reps,1):
        ids=range(a,z+1); s=max(('left','right'),key=lambda s:side_score(s,ids)); m={}
        def add(name,value,i,ks,unit=None):
            coverage=sum(valid(k,s,ks) for k in ids)/len(ids)
            conf=min((fs[i]['landmarks'][s+'_'+k]['visibility'] for k in ks),default=0) if valid(i,s,ks) else 0
            m[name]={'value':float(value) if value is not None and coverage>=minimum and math.isfinite(value) else None,'unit':unit or doc['measurements'][name]['unit'],'frame':i,'timestamp_s':i/fps,'coverage':coverage,'confidence':conf,'provenance':'estimated' if value is not None and coverage>=minimum and math.isfinite(value) else 'missing'}
        if valid(b,s,('hip','knee')):
            hip,knee=p(b,s,'hip'),p(b,s,'knee'); thigh=np.linalg.norm(hip-knee)
            add('hip_below_patella_top',(hip[1]-knee[1])/thigh+params['patella_top_offset_fraction_of_thigh'] if thigh>0 else None,b,('hip','knee'))
        if valid(b,s,('shoulder','hip')): add('back_angle_deg',angle(p(b,s,'shoulder'),p(b,s,'hip')),b,('shoulder','hip'))
        if valid(b,s,('hip','knee','ankle')): add('knee_angle_deg',knee_angle(p(b,s,'hip'),p(b,s,'knee'),p(b,s,'ankle')),b,('hip','knee','ankle'),'degrees (diagnostic only)')
        if valid(a,s,('heel','toe')):
            heel,toe=p(a,s,'heel'),p(a,s,'toe'); foot=np.linalg.norm(heel-toe); direction=np.sign(toe[0]-heel[0]); good=[i for i in ids if valid(i,s,('heel','toe'))]
            if foot>0:
                peak=min(good,key=lambda i:p(i,s,'heel')[1]); add('heel_rise',max(0,heel[1]-p(peak,s,'heel')[1])/foot,peak,('heel','toe'))
                if valid(b,s,('knee','toe')): add('knee_forward_of_toe',direction*(p(b,s,'knee')[0]-p(b,s,'toe')[0])/foot,b,('knee','toe'))
                bi=[i for i in good if bars[i]]; coverage=len(bi)/len(ids)
                if coverage>=minimum:
                    xs=[bars[i]['x'] for i in bi]; offsets=[direction*(bars[i]['x']-(p(i,s,'heel')[0]+p(i,s,'toe')[0])/2)/foot for i in bi]
                    m['bar_path_horizontal_range']={'value':(max(xs)-min(xs))/foot,'unit':doc['measurements']['bar_path_horizontal_range']['unit'],'coverage':coverage,'provenance':'estimated','note':'plate center proxy; not verified shaft'}
                    m['bar_offset_from_midfoot']={'value':max(offsets,key=abs),'unit':doc['measurements']['bar_offset_from_midfoot']['unit'],'coverage':coverage,'provenance':'estimated','note':'largest absolute signed offset; plate center proxy'}
        results.append({'rep':j,'side':s,'start_frame':a,'bottom_frame':b,'end_frame':z,'bottom_s':b/fps,'measurements':m,'assessment_ready':False})
    report={'frame_count':n,'fps':fps,'selected_side':side,'side_view_proxy_fraction':side_fraction,'quality_warnings':quality,'bar_frames':sum(x is not None for x in bars),'bar_points':bars,'reps':results,'limitations':['No verdicts; plate center is estimated, not shaft ground truth.','Rep thresholds are prototype heuristics; incomplete reps excluded; gaps reset detector.','Camera motion, lift type, occlusion and anatomical accuracy not verified.','Hip drive not implemented; missing measurements must not be interpreted as passes.','Existing annotated video checked for frame count and dimensions only.']}
    from evidence import verify, camera_check
    verify(data,report,camera_check(video,data))
    report['limitations']=[x for x in report['limitations'] if not x.startswith(('Camera motion','Hip drive'))]+['Camera and hip drive checks are image-plane heuristics; anatomy and lift type not independently verified.']
    (output/'movement.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf8'); return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('landmarks'); ap.add_argument('output'); ap.add_argument('--annotated'); args=ap.parse_args(); r=analyze(json.loads(Path(args.landmarks).read_text()),args.video,args.output,args.annotated); print(f"Detected {len(r['reps'])} candidate reps; plate estimates {r['bar_frames']}/{r['frame_count']}. No verdicts.")
