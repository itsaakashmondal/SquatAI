"""Presentation only: never changes validated verdicts or source pages."""
from skill_loader import load_assessment_skill

def measurement_text(m):
    if not m: return 'Unavailable'
    v=m['value']; u=m['unit']
    if u.startswith('fraction of '): return f'{v*100:.2f}% of {u[12:]}'
    if u.startswith('degrees'): return f'{v:.2f}° ({u})'
    return f'{v:.4f} {u}'

def evidence_notes(f, report, movement):
    r=movement['reps'][f['rep']-1]; e=r.get('automatic_evidence',{}); cid=f['criterion_id']; notes=[]
    if f['result']=='cannot_assess' and cid in ('C01','C05'):
        if report['lift_type_user_input']!='low_bar': notes.append('Low-bar lift type not confirmed.')
        notes.append('Camera stability proxy passed.' if e.get('camera_stable') is True else 'Camera stability not verified.')
        floor=load_assessment_skill()['app_heuristics']['parameters']['min_valid_frame_fraction_per_rep']['value']
        notes.append('Per-repetition side-view proxy passed.' if e.get('side_view_fraction',0)>=floor else 'Per-repetition side-view proxy insufficient.')
        if cid=='C01' and not e.get('depth_neighborhood_verified'):
            notes.append('Bottom-frame neighborhood failed verification; '+('no complete valid depth window was recorded.' if not e.get('depth_neighborhood_values') else 'window did not consistently clear the depth margin.'))
        if cid=='C05' and not e.get('heel_baseline_verified'): notes.append('Standing baseline or full-repetition foot visibility failed verification; individual cause not recorded.')
        if f['reason_code']=='within_measurement_margin': notes.append('Estimated depth is within the uncertainty margin.')
        if not f['measurement']: notes.append('Required measurement unavailable.')
    elif f['reason_code']=='no_document_threshold': notes.append('Reference has no numerical pass/fail tolerance; measurement only.')
    elif f['reason_code']=='bar_tracking_low_confidence': notes.append('Plate tracking or required foot evidence is insufficient; plate center is not verified shaft center.')
    elif f['reason_code']: notes.append(f['reason_code'].replace('_',' ').capitalize()+'.')
    return notes

def status(f):
    return {'meets_standard':'Estimated meets standard','does_not_meet_standard':'Estimated does not meet standard'}.get(f['result'], 'Measurement only' if f['measurement'] and f['reason_code']=='no_document_threshold' else 'Verdict withheld' if f['measurement'] else 'Not assessable')

def clean_uncertainty(f):
    return f['uncertainty'].replace(' Lift scope, camera stability and required local evidence are not verified; app heuristic, not from the document.','')

def readable_report(report,movement):
    titles={c['id']:c['title'] for c in load_assessment_skill()['criteria']}
    lines=['# SquatAI assessment', 'Estimated video measurements; not a safety certification.',f"Candidate repetitions: {len(movement['reps'])}",f"Lift type: {report['lift_type_user_input']}",str(report['summary']['counts'])]
    for f in report['findings']:
        lines += ['',f"## Rep {f['rep']} — {titles[f['criterion_id']]} — {status(f)}",measurement_text(f['measurement']),f"Reference pages: {f['source_pages_ref']}; combined PDF pages: {f['source_pages_combined']}",f"Evidence interval: {f['evidence_interval_s'][0]:.2f}–{f['evidence_interval_s'][1]:.2f}s",f"Measurement timestamp: {f['timestamp_s']:.2f}s" if f['timestamp_s'] is not None else 'No measurement timestamp',*evidence_notes(f,report,movement),f['feedback'],clean_uncertainty(f)]
    return '\n\n'.join(lines)
