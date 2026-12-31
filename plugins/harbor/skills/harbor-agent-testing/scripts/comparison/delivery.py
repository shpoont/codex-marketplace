"""Bind one explicit participant skill to each observed native turn."""
import re
import shutil

from records import child, identifier, require, snapshot


def selection(root, job):
    skill = job['skill']
    require(set(skill) == {'path', 'version'} and
            re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._+-]{0,80}', skill['version']),
            'Specify a version and one participant skill directory')
    path = child(root, skill['path'])
    files = snapshot(path)
    require('SKILL.md' in files and not any(k.endswith('/SKILL.md') for k in files),
            'Select one complete skill directory')
    return dict(name=identifier(path.name), files=files, version=skill['version'])


def stage_skill(root, work, job, pin):
    require(selection(root, job) == pin, 'Restore the selected skill before dispatch')
    dest = child(work, 'skill/' + pin['name'])
    if not dest.exists():
        shutil.copytree(child(root, job['skill']['path']), dest, symlinks=True)
    require(snapshot(dest) == pin['files'], 'Staged skill changed before dispatch')


def verify_skill(job, pin, supplied, observations, summary):
    actual = supplied.get('effective', [])
    if not pin:
        require(not actual and 'skill' not in job, 'Unexpected participant skill')
        return
    require(job['role'] == 'participant' and len(actual) == 1
            and supplied['sources_in_order'] == actual and actual[0]['name'] == pin['name']
            and pin['version'] == job['skill']['version'] and actual[0]['files'] == pin['files'],
            'Wrong supplied skill or contents')
    expected = {pin['name'] + '/' + k: v for k, v in pin['files'].items()}
    ends = [o for o in observations if o['event'] == 'agent-end']
    require(ends and summary['skills_delivery'] == {'ok': True, 'checked_after_steps': len(ends)},
            'Missing skill delivery receipt')
    for obs in ends:
        for location in ('source', 'native'):
            view = obs['canaries']['skills'][location]
            require(view['exists'] is True and not view['symlinks'] and view['files'] == expected,
                    'Wrong delivered skill on a participant turn')
