"""Finishes a stand-in project quickly, then puts two faults into it: the chin 4 mm too long, and hair that still sits on the older head."""
import json
import os
import shutil
import subprocess
import sys

import numpy as np

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts')
sys.path.insert(0, SCRIPTS)
import face3d
from project import NS, NSKIN, Project, stamp, write_json

P = Project(sys.argv[1])
GIVEN = ('check', 'frames', 'cameras', 'scan', 'head')                             # the stand-in brings these with it
DONE = (*GIVEN, 'skin', 'eyes', 'moods', 'wear')


def rewrite(name, **new):
    """changes single arrays of a result file"""
    a = dict(np.load(P.w(name)))
    a.update(new)
    np.savez_compressed(P.w(name), **a)


def finished(step):
    """the note that a step has run on what is there now"""
    return dict(code=0, time='2026-01-05 18:20', seconds=60., hash=face3d.input_hash(P, step, face3d.module(step)), stamp=P.head()['stamp'],
                warnings=[])


def keep(steps, **more):
    """writes the notes of these steps into work/state.json"""
    state = face3d.read_state(P)
    state.update({step: finished(step) for step in steps}, **more)
    write_json(P.w('state.json'), state)


def step(*argv):
    """runs one step of the skill"""
    subprocess.run([sys.executable, os.path.join(SCRIPTS, 'face3d.py'), *argv, '--project', P.dir], check=True)


write_json(P.w('check.json'), dict(clips={}, missing=[]))
keep(GIVEN)
for argv in (('skin', '--fast'), ('eyes',), ('hair', '--fast'), ('wear',)):
    step(*argv)
hair = finished('hair')                                                          # made on the good head
V = P.head()['V'].astype(float)
old = P.head()['stamp']
low = V[:6706][np.argmin(V[:6706, 1] - .5 * V[:6706, 2])]                        # lowest point of the chin
near = np.exp(-(np.linalg.norm(V[:NS] - low, axis=1) / 2.6) ** 2)
V[:NS, 1] -= .4 * near
back = np.exp(-(np.linalg.norm(V[:NSKIN] - [0, 5, V[:NSKIN, 2].min()], axis=1) / 4) ** 2)
V[:NSKIN, 2] -= .7 * back                                                       # the back of the skull now covers the hair there
new = stamp(V)
rewrite('head.npz', V=V, stamp=new)
for f in ('moods.npz', 'hair.npz', 'light.npz'):
    if os.path.exists(P.w(f)):
        rewrite(f, stamp=new)
for f in ('skin.json', 'eyes.json'):                                             # only the hair shall look older than the head
    with open(P.w(f)) as g:
        made = json.load(g)
    write_json(P.w(f), dict(made, stamp=new))
step('pack')
rewrite('hair.npz', stamp=old)
shutil.rmtree(P.w('truth'), ignore_errors=True)                                  # the solution must not lie beside the task
P = Project(P.dir)
keep(DONE, hair=hair)
