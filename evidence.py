"""Conservative image-plane evidence checks; not anatomical ground truth."""
import cv2
import numpy as np
from movement import point, angle, knee_angle
from skill_loader import load_assessment_skill

def camera_check(video, data):
    cap=cv2.VideoCapture(str(video)); prev=None; shifts=[]; n=0
    try:
        for f in data['frames']:
            ok,img=cap.read()
            if not ok: return {'stable':False,'reason':'missing frame'}
            gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY); mask=np.full(gray.shape,255,np.uint8)
            pts=[(v['x'],v['y']) for v in f['landmarks'].values() if v.get('x') is not None and v.get('y') is not None]
            if pts:
                x,y=np.array(pts).T; cv2.rectangle(mask,(int(min(x))-20,int(min(y))-30),(int(max(x))+20,int(max(y))+20),0,-1)
            if prev is not None:
                old,oldmask=prev; p=cv2.goodFeaturesToTrack(old,100,.01,5,mask=oldmask)
                if p is not None and len(p)>=8:
                    q,status,_=cv2.calcOpticalFlowPyrLK(old,gray,p,None)
                    if q is not None:
                        good=status.ravel()==1; a=p.reshape(-1,2)[good]; b=q.reshape(-1,2)[good]
                        if len(a)>=8:
                            mat,inliers=cv2.estimateAffinePartial2D(a,b,method=cv2.RANSAC,ransacReprojThreshold=1.5)
                            if mat is not None and inliers.sum()>=8 and inliers.mean()>=.7:
                                corners=np.array([[0,0],[gray.shape[1],0],[0,gray.shape[0]],[gray.shape[1],gray.shape[0]]]); shifts.append(float(np.max(np.linalg.norm(corners@mat[:,:2].T+mat[:,2]-corners,axis=1))))
            prev=(gray,mask); n+=1
    finally: cap.release()
    coverage=len(shifts)/max(1,n-1); limit=.005*min(data['width'],data['height']); total=sum(shifts)
    return {'stable':bool(coverage>=.8 and max(shifts,default=1e9)<=limit and total<=.05*min(data['width'],data['height'])),'coverage':coverage,'max_step_px':max(shifts,default=None),'cumulative_motion_px':total,'step_limit_px':limit,'method':'background optical flow; conservative cumulative motion bound; app heuristic'}

def verify(data, report, camera):
    p={k:v['value'] for k,v in load_assessment_skill()['app_heuristics']['parameters'].items()}; fs=data['frames']; fps=data['fps']; w,h=data['width'],data['height']
    for r in report['reps']:
        a,b,z=[r[k] for k in ('start_frame','bottom_frame','end_frame')]; s=r['side']; ids=range(a,z+1)
        def pt(i,k,side=s):
            v=point(fs[i],side,k,p['landmark_visibility_floor']); return v if v is not None and 0<=v[0]<w and 0<=v[1]<h else None
        def valid(i,ks): return all(pt(i,k) is not None for k in ks)
        def side_ok(i):
            l,rr=pt(i,'shoulder','left'),pt(i,'shoulder','right'); sh,hip=pt(i,'shoulder'),pt(i,'hip')
            return all(v is not None for v in (l,rr,sh,hip)) and np.linalg.norm(sh-hip)>0 and abs(l[0]-rr[0])/np.linalg.norm(sh-hip)<=p['side_view_max_shoulder_separation_fraction_of_torso']
        view=sum(side_ok(i) for i in ids)/len(ids); near=list(range(b-3,b+4)); depth=a<=b-3 and b+3<=z and all(valid(i,('hip','knee')) and side_ok(i) for i in near)
        # Require the entire neighborhood to support the same direction outside the margin.
        vals=[]
        if depth:
            for i in near:
                hip,knee=pt(i,'hip'),pt(i,'knee'); length=np.linalg.norm(hip-knee)
                if length<=0: depth=False; break
                vals.append(float((hip[1]-knee[1])/length+p['patella_top_offset_fraction_of_thigh']))
        margin=p['depth_margin_fraction_of_thigh']; depth=bool(depth and (all(v>margin for v in vals) or all(v< -margin for v in vals)))
        baseline=list(range(max(0,a- max(3,round(.15*fps))),a+1)); feet=all(valid(i,('hip','knee','ankle','heel','toe')) for i in baseline)
        if feet:
            foot=np.linalg.norm(pt(a,'heel')-pt(a,'toe')); feet=foot>0 and len(baseline)>=4 and all(knee_angle(pt(i,'hip'),pt(i,'knee'),pt(i,'ankle'))>=155 for i in baseline) and max(np.linalg.norm(pt(i,'heel')-pt(a,'heel')) for i in baseline)<=.05*foot
        feet=bool(feet and all(valid(i,('heel','toe')) for i in ids))
        r['automatic_evidence']={'depth_neighborhood_verified':depth,'heel_baseline_verified':feet,'camera_stable':camera['stable'],'side_view_fraction':view,'depth_neighborhood_values':vals,'baseline_frames':baseline,'anatomical_proxy_reviewed':False}
        # First 0.2 seconds of ascent, normalized by thigh length; ratio withheld near zero angle change.
        e=min(z,b+max(1,round(.2*fps))); good=[i for i in range(b,e+1) if valid(i,('shoulder','hip','knee'))]; cov=len(good)/(e-b+1)
        if b in good and e in good and cov>=p['min_valid_frame_fraction_per_rep']:
            thigh=np.linalg.norm(pt(b,'hip')-pt(b,'knee')); delta=angle(pt(e,'shoulder'),pt(e,'hip'))-angle(pt(b,'shoulder'),pt(b,'hip')); rise=float((pt(b,'hip')[1]-pt(e,'hip')[1])/thigh) if thigh>0 else 0
            if thigh>0 and abs(delta)>=1:
                r['measurements']['hip_rise_vs_torso_angle_change']={'value':rise/delta,'unit':'ratio','frame':e,'timestamp_s':e/fps,'coverage':cov,'confidence':min(fs[i]['landmarks'][s+'_'+k]['visibility'] for i in good for k in ('shoulder','hip','knee')),'provenance':'estimated','hip_rise_thigh_fraction':rise,'torso_angle_change_deg':delta,'note':'normalized thigh lengths per degree; first 0.2 seconds; app heuristic'}
    report['camera_evidence']=camera
    return report
