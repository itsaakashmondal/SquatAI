"""Strict application validation layered over the unchanged reference validator."""
import math
from skill.validate_skill import validate_findings as original_validate


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def expected_verdict(cid, measurement, doc):
    """Recompute the supported verdict from supplied evidence, not video pixels."""
    params = doc['app_heuristics']['parameters']
    floor = params['landmark_visibility_floor']['value']
    name = {'C01': 'hip_below_patella_top', 'C05': 'heel_rise'}[cid]
    if not isinstance(measurement, dict) or measurement.get('provenance') != 'estimated':
        return 'cannot_assess'
    v, confidence = measurement.get('value'), measurement.get('confidence')
    if (measurement.get('name') != name or measurement.get('unit') != doc['measurements'][name]['unit']
            or not finite(v) or not finite(confidence) or not floor <= confidence <= 1):
        return 'cannot_assess'
    if cid == 'C01':
        margin = params['depth_margin_fraction_of_thigh']['value']
        return 'meets_standard' if v > margin else 'does_not_meet_standard' if v < -margin else 'cannot_assess'
    if v < 0:
        return 'cannot_assess'
    return 'does_not_meet_standard' if v > params['heel_lift_flag_fraction_of_foot_length']['value'] else 'meets_standard'


def validate_findings(findings, doc):
    if not isinstance(findings, list):
        return ['Findings must be a list'], []
    errors, warnings = [], []
    for i, f in enumerate(findings):
        tag = f'finding[{i}]'
        if not isinstance(f, dict):
            errors.append(f'{tag}: expected object'); continue
        try:
            e, w = original_validate([f], doc)
            errors.extend(f'{tag}: {x}' for x in e)
            errors.extend(f'{tag}: strict numeric check: {x}' for x in w)
        except (TypeError, ValueError, AttributeError, KeyError, OverflowError) as exc:
            errors.append(f'{tag}: malformed finding ({type(exc).__name__})'); continue
        cid, result = f.get('criterion_id'), f.get('result')
        if result not in ('meets_standard', 'does_not_meet_standard'):
            continue
        if cid not in ('C01', 'C05') or f.get('rule_source') == 'coach':
            errors.append(f'{tag}: verdict policy not implemented in strict validator'); continue
        if cid == 'C05' and f.get('rule_source') != 'app_heuristic':
            errors.append(f'{tag}: heel proxy must identify app heuristic')
        if expected_verdict(cid, f.get('measurement'), doc) != result:
            errors.append(f'{tag}: verdict inconsistent with measurement, confidence or margin')
        if not finite(f.get('timestamp_s')) or f['timestamp_s'] < 0:
            errors.append(f'{tag}: verdict requires valid timestamp')
        if type(f.get('rep')) is not int or f['rep'] < 1:
            errors.append(f'{tag}: verdict requires positive rep number')
    return errors, warnings
