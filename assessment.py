"""Offline skill-driven assessment. No model calls or invented measurements."""
import argparse, json, hashlib
from pathlib import Path
from collections import Counter
from skill_loader import load_assessment_skill, ROOT
from finding_validator import expected_verdict, validate_findings, finite


def assess(data, lift_type='unknown', doc=None):
    doc = doc or load_assessment_skill()
    instructions=(ROOT/'skill/SKILL.md').read_text(encoding='utf8')
    if doc['skill']['version']!='1.0.0' or not all(x in instructions for x in ('Copy the result','Prefer "cannot assess"','C09')):
        raise ValueError('Unsupported skill/instructions; review interpreter before changing version')
    if lift_type not in ('unknown','low_bar','front_squat','high_bar_squat','suited_wide_stance_powerlifting'):
        raise ValueError('Unknown lift type')
    p={k:v['value'] for k,v in doc['app_heuristics']['parameters'].items()}
    fps=data['fps']; n=data['frame_count']; reps=data['reps']; view=data['side_view_proxy_fraction']
    if not finite(fps) or fps<=0 or type(n)!=int or n<=0 or not finite(view) or not 0<=view<=1: raise ValueError('Invalid clip metadata')
    bars=data['bar_points']
    if len(bars)!=n or sum(b is not None for b in bars)!=data['bar_frames']: raise ValueError('Invalid plate sequence')
    warnings=data.get('quality_warnings',[]); out=[]; previous=-1
    for j,r in enumerate(reps,1):
        a,b,z=(r[k] for k in ('start_frame','bottom_frame','end_frame'))
        if r['rep']!=j or any(type(x)!=int for x in (a,b,z)) or not previous<a<=b<=z<n: raise ValueError('Invalid repetition boundaries')
        previous=z
        for c in doc['criteria']:
            cid=c['id']; policy=c['verdict_policy']; mode=policy['mode']
            if not policy.get('emit_finding',True): continue
            names=c['required_measurements']; name=names[0] if names else None
            raw=r['measurements'].get(name); m=None; reason=policy.get('default_reason_code'); result='cannot_assess'; origin=None
            isbar=cid in ('C02','C03'); barcoverage=sum(x is not None for x in bars[a:z+1])/(z-a+1)
            if name:
                reason='bar_tracking_low_confidence' if isbar else 'landmark_missing'
                if isinstance(raw,dict) and finite(raw.get('value')) and raw.get('unit')==doc['measurements'][name]['unit'] and raw.get('provenance')=='estimated':
                    cov=raw.get('coverage'); conf=raw.get('confidence'); frame=raw.get('frame'); ts=raw.get('timestamp_s')
                    good=finite(cov) and p['min_valid_frame_fraction_per_rep']<=cov<=1
                    if isbar:
                        good=good and barcoverage>=p['min_valid_frame_fraction_per_rep'] and cov<=barcoverage+1e-9
                    else:
                        good=good and finite(conf) and p['landmark_visibility_floor']<=conf<=1 and type(frame)==int and a<=frame<=z and finite(ts) and abs(ts-frame/fps)<1e-6
                        if cid in ('C01','C04','C06'): good=good and frame==b
                    if good:
                        m={**raw,'name':name}; reason='no_document_threshold' if mode=='measurement_only' else 'low_landmark_confidence'
                    elif not isbar: reason='low_landmark_confidence'
            if mode in ('threshold_verdict','proxy_verdict') and m:
                # Legacy movement JSON does not establish the required depth neighborhood,
                # verified lift scope, camera stability, or baseline heel confidence.
                candidate=expected_verdict(cid,m,doc)
                if cid=='C01' and candidate=='cannot_assess': reason='within_measurement_margin'
                elif cid=='C01': reason='low_landmark_confidence'
                else: reason='low_landmark_confidence'
                # Explicit manual QA attestation, never inferred from visibility alone.
                qa=r.get('verified_evidence',{})
                auto=r.get('automatic_evidence',{})
                automatic=auto.get('depth_neighborhood_verified' if cid=='C01' else 'heel_baseline_verified') is True and auto.get('camera_stable') is True and auto.get('side_view_fraction',0)>=p['min_valid_frame_fraction_per_rep']
                required='depth_neighborhood_verified' if cid=='C01' else 'heel_baseline_verified'
                if lift_type=='low_bar' and (automatic or (qa.get(required) is True and qa.get('camera_stable') is True and qa.get('anatomical_proxy_reviewed') is True)) and view>=p['min_valid_frame_fraction_per_rep'] and candidate!='cannot_assess':
                    result=candidate; reason=None; origin='document' if cid=='C01' else 'app_heuristic' 
            if lift_type not in ('unknown','low_bar') and 'out_of_standard_lift' in c['cannot_assess_reasons']: reason='out_of_standard_lift'
            elif view<p['min_valid_frame_fraction_per_rep'] and 'view_unsuitable' in c['cannot_assess_reasons']: reason='view_unsuitable'
            if cid=='C16': reason='not_visible_in_side_view' # event detector absent, do not assert absence
            if result=='cannot_assess' and reason not in c['cannot_assess_reasons']: raise ValueError(f'Unsupported reason for {cid}: {reason}')
            pages=sorted({v for s in c['source'] for v in s['pages_ref']})
            combined=sorted({v for s in c['source'] for v in s['pages_combined']})
            text=f"Rep {j}: {c['title']}. "
            text+=('Estimated measurement available; see value and evidence interval.' if m else 'Required evidence is unavailable or not sufficiently reliable.')
            if cid=='C01' and m and result=='cannot_assess': text+=' Depth verdict withheld; review the neighborhood, camera and lift scope checks.'
            if cid=='C05' and m and result=='cannot_assess': text+=' Heel verdict withheld; review standing baseline, camera and lift scope checks.'
            cue=c['feedback']['on_cannot_assess']
            if '{' in cue or cid in ('C01','C05','C16'):
                cue='Reference guidance: '+c['document_rule']['statement']+' '
                if cid=='C01': cue+='Record a clearer side view with hips and knees visible.'
                elif cid=='C05': cue+='Keep the feet visible and camera still; heel movement is only a proxy.'
                elif cid=='C16': cue+='Include the walkout and return to the rack for review.'
                elif cid in ('C02','C03'): cue+='Review the estimated plate path with the feet and bar visible. No document tolerance is specified.'
                elif cid=='C07': cue+='Review the early ascent with a coach; the motion ratio is descriptive only.'
                else: cue+='Compare the estimate with the reference; no document tolerance is specified.'
            if result!='cannot_assess':
                cue='Estimated evidence: '+c['feedback']['on_'+('meets' if result=='meets_standard' else 'does_not_meet')]
            uncertainty=' '.join(c['uncertainty_notes']+warnings).replace('Fig 2-10','the half-squat figure').replace('Fig 2-1','the depth figure')
            if cid in ('C01','C05') and result=='cannot_assess': uncertainty+=' Lift scope, camera stability and required local evidence are not verified; app heuristic, not from the document.'
            if result!='cannot_assess': uncertainty+=' Evidence checks passed (automatic proxy checks or manual QA); app heuristic, not from the document. Anatomical accuracy is not established.'
            if isbar: uncertainty+=' Plate center is not verified shaft center; no calibrated confidence score. Midfoot extrema are not available.'
            if lift_type=='unknown': uncertainty+=' Low-bar placement is unconfirmed.'
            out.append(dict(rep=j,criterion_id=cid,result=result,reason_code=reason,source_pages_ref=pages,source_pages_combined=combined,timestamp_s=m.get('timestamp_s') if m else None,frame=m.get('frame') if m else None,evidence_interval_s=[a/fps,z/fps],measurement=m,explanation=text,feedback=cue,uncertainty=uncertainty,rule_source=origin,skill_version=doc['skill']['version']))
    errors,_=validate_findings(out,doc)
    if errors: raise ValueError('Report validation failed: '+'; '.join(errors))
    counts=Counter(f['result'] for f in out)
    return {'skill_version':doc['skill']['version'],'skill_instructions_sha256':hashlib.sha256(instructions.encode()).hexdigest(),'lift_type_user_input':lift_type,'findings':out,'summary':{'candidate_reps':len(reps),'counts':{k:counts[k] for k in doc['results']},'reps_with_meets':len({f['rep'] for f in out if f['result']=='meets_standard'}),'reps_with_does_not_meet':len({f['rep'] for f in out if f['result']=='does_not_meet_standard'}),'priorities':[{'criterion_id':c['id'],'source_pages_ref':sorted({v for s in c['source'] for v in s['pages_ref']}),'reps':[f['rep'] for f in out if f['criterion_id']==c['id'] and f['result']=='does_not_meet_standard']} for c in sorted(doc['criteria'],key=lambda c:c['priority']) if any(f['criterion_id']==c['id'] and f['result']=='does_not_meet_standard' for f in out)][:3],'unassessed':[{'rep':f['rep'],'criterion_id':f['criterion_id'],'reason':f['reason_code']} for f in out if f['result']=='cannot_assess'],'recording_changes':['Use a stationary true side view with hips, knees, feet and bar visible.','Confirm low-bar lift type; use front view for knees and stance.'],'disclosure':doc['summary_policy']['disclosure']},'quality_warnings':warnings,'camera_evidence':data.get('camera_evidence'),'automatic_evidence':[r.get('automatic_evidence') for r in reps],'limitations':['Verdicts require verified proxy evidence and user-confirmed low-bar scope; legacy inputs may lack checks.','C09 intentionally emits no finding.','No runtime LLM; deterministic skill-based feedback.']}


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('movement'); ap.add_argument('output'); ap.add_argument('--lift-type',default='unknown'); args=ap.parse_args()
    report=assess(json.loads(Path(args.movement).read_text(encoding='utf8')),args.lift_type)
    target=Path(args.output); target.mkdir(parents=True,exist_ok=False)
    (target/'assessment.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf8')
    lines=['# SquatAI assessment',str(report['summary']['counts']),report['summary']['disclosure']]
    for f in report['findings']:
        lines.extend(['',f"## Rep {f['rep']} — {f['criterion_id']} — {f['result']}",f"Reference pages: {f['source_pages_ref']}; combined PDF pages: {f['source_pages_combined']}",f"Evidence interval (s): {f['evidence_interval_s']}; measurement timestamp: {f['timestamp_s']}",f"Reason: {f['reason_code']}",f"Measurement: {f['measurement']}",f['explanation'],f['feedback'],f['uncertainty']])
    (target/'assessment.md').write_text('\n'.join(lines),encoding='utf8')
    print(f"{len(report['findings'])} validated findings; {report['summary']['counts']}")
if __name__=='__main__': main()
