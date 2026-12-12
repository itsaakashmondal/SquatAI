import hashlib, json, tempfile
from pathlib import Path
import streamlit as st
from pipeline import run
from presentation import measurement_text, evidence_notes, status, clean_uncertainty
from skill_loader import load_assessment_skill

st.set_page_config(page_title='SquatAI',page_icon='🏋️',layout='wide')
st.title('SquatAI')
st.caption('Side-view barbell squat analysis · local processing · reference-grounded feedback')
st.info('Record a stationary side view, with the whole lifter, feet and bar visible. MP4, MOV or AVI; up to 100 MB, 60 seconds and 3600 frames. Estimates are not a safety certification.')
upload=st.file_uploader('Upload your squat video',type=['mp4','mov','avi'])
lifts={'Unknown / not sure':'unknown','Confirmed low-bar back squat':'low_bar','High-bar back squat':'high_bar_squat','Front squat':'front_squat','Suited wide-stance powerlifting':'suited_wide_stance_powerlifting'}
lift=st.selectbox('Lift type (your confirmation, not AI detection)',list(lifts))
if upload is None:
    st.session_state.pop('analysis',None); st.stop()
raw=upload.getvalue(); key=(hashlib.sha256(raw).hexdigest(),lifts[lift])
if st.session_state.get('analysis_key')!=key: st.session_state.pop('analysis',None)
if st.button('Analyze squat',type='primary'):
    st.session_state.pop('analysis',None)
    bar=st.progress(0,text='Preparing video')
    try:
        if not raw or len(raw)>100*1024*1024: raise ValueError('Choose a nonempty video under 100 MB.')
        with tempfile.TemporaryDirectory(prefix='squatai_') as tmp:
            root=Path(tmp); source=root/('input'+Path(upload.name).suffix.lower()); source.write_bytes(raw)
            result=run(source,root,lifts[lift],lambda p,t:bar.progress(int(p),text=t))
        st.session_state['analysis']=result; st.session_state['analysis_key']=key
    except Exception as exc:
        bar.empty(); st.error(f'Analysis failed: {exc}. Check the video format or run setup.bat again.')
if 'analysis' not in st.session_state: st.stop()
a=st.session_state['analysis']; m=a['movement']; r=a['report']; counts=r['summary']['counts']; cam=m.get('camera_evidence',{})
st.header('Recording overview')
c=st.columns(4); c[0].metric('Candidate reps',len(m['reps'])); c[1].metric('Side-view proxy',f"{m['side_view_proxy_fraction']:.1%}"); c[2].metric('Camera proxy','Passed' if cam.get('stable') else 'Not verified'); c[3].metric('Plate coverage',f"{m['bar_frames']/m['frame_count']:.1%}")
for warning in m['quality_warnings']: st.warning(warning)
st.caption('Plate coverage is detection availability, not tracking accuracy. Green/blue pose overlays and yellow plate markers are estimates; gaps are not interpolated.')
original, annotated, _ = st.columns([1,1,1])
with original:
    st.subheader('Original video')
    st.video(raw)
with annotated:
    st.subheader('Annotated video')
    if a['video']: st.video(a['video'],format='video/mp4')
    else: st.warning(a['warning'])
st.caption('Players are independent; use matching timestamps to compare. Original playback depends on browser codec support.')
st.download_button('Download annotated video',a['video'] or a['raw_video'],'annotated.mp4','video/mp4')
st.header('Assessment')
c=st.columns(3); c[0].metric('Estimated meets',counts['meets_standard']); c[1].metric('Estimated does not meet',counts['does_not_meet_standard']); c[2].metric('No definitive verdict',counts['cannot_assess'])
if not m['reps']: st.warning('No complete repetitions detected. Try a full standing-to-standing recording.')
else:
    rep=st.selectbox('Choose repetition',[x['rep'] for x in m['reps']]); rr=m['reps'][rep-1]
    st.caption(f"Bottom at {rr['bottom_s']:.2f}s · frame {rr['bottom_frame']}")
    titles={c['id']:c['title'] for c in load_assessment_skill()['criteria']}
    for f in r['findings']:
        if f['rep']!=rep: continue
        with st.expander(f"{titles[f['criterion_id']]} — {status(f)} — {measurement_text(f['measurement'])}"):
            st.write(f['feedback'])
            st.caption(f"Evidence interval: {f['evidence_interval_s'][0]:.2f}–{f['evidence_interval_s'][1]:.2f}s")
            for note in evidence_notes(f,r,m): st.write(note)
            st.caption(clean_uncertainty(f))
            st.write(f"Reference pages: {f['source_pages_ref']} · combined PDF pages: {f['source_pages_combined']}")
            if f['timestamp_s'] is not None: st.write(f"Measurement at {f['timestamp_s']:.2f}s (frame {f['frame']})")
            if f['measurement'] and f['measurement'].get('confidence') is not None: st.caption(f"Landmark visibility score: {f['measurement']['confidence']:.1%} (not accuracy)")
            if f['criterion_id']=='C07' and f['measurement']:
                mm=f['measurement']; st.write(f"Hip rise: {mm.get('hip_rise_thigh_fraction',0)*100:.2f}% of thigh length; torso change: {mm.get('torso_angle_change_deg',0):.2f}°")
st.caption('C09: bottom bounce is intentionally not penalized. The skill includes 16 criteria; 15 emit findings per repetition.')
st.header('Export results')
st.download_button('Readable report',a['markdown'],'assessment.md','text/markdown')
st.download_button('Validated assessment JSON',json.dumps(r,indent=2),'assessment.json','application/json')
st.download_button('Movement evidence JSON',json.dumps(m,indent=2),'movement.json','application/json')
