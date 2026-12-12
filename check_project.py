import json
from skill_loader import ROOT, load_assessment_skill, check_findings

def main():
    doc = load_assessment_skill()
    print('Skill:', doc['skill']['id'], '| version:', doc['skill']['version'])
    for c in doc['criteria']:
        print(c['id'], c['title'], '|', c['verdict_policy']['mode'])
    for name in ('valid', 'invalid'):
        findings = json.loads((ROOT / 'tests' / 'fixtures' / f'findings_{name}.json').read_text())
        errors, warnings = check_findings(findings, doc)
        print(f'{name}: {len(errors)} errors, {len(warnings)} warnings')
        assert (not errors and not warnings) if name == 'valid' else bool(errors or warnings)
    print('Foundation smoke check passed. No video analysis performed.')
if __name__ == '__main__':
    main()
