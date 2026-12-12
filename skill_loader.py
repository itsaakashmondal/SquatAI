"""Load the original reference-derived skill; fail closed on invalid input."""
from pathlib import Path
from skill.validate_skill import load_skill, validate_skill
from finding_validator import validate_findings

ROOT = Path(__file__).resolve().parent

def load_assessment_skill(path=ROOT / 'skill' / 'squat_skill.yaml'):
    doc = load_skill(path)
    errors = validate_skill(doc)
    if errors:
        raise ValueError('Invalid skill: ' + '; '.join(errors))
    if doc['skill']['schema_version'] != '1.0':
        raise ValueError('Unsupported schema version')
    if not doc.get('criteria'):
        raise ValueError('No assessment criteria')
    return doc

def get_criterion(doc, criterion_id):
    return next(c for c in doc['criteria'] if c['id'] == criterion_id)

def check_findings(findings, doc):
    return validate_findings(findings, doc)
