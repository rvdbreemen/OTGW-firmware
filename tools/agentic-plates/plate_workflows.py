"""Overview plate of all workflows, from report to release (docs/process/agentic-workflows.md, as of 2026-12-21).

Run: python3 tools/agentic-plates/plate_workflows.py docs/process/images/agentic-workflows-overview.svg
Persona icons are the emoji of docs/process/agentic-setup.md; the codes (A1, C2) are the chapters of agentic-workflows.md.
"""
import sys
from svgkit import Svg, PAL as P

W, H = 2400, 1500
s = Svg(W, H, 'All workflows on one page', 'Four phases: come in, decide, make, go out, with thirteen workflows and five side routes.')
s.text(50, 72, 'From report to release: all workflows on one page', size=44, weight=800, family='d')
s.text(50, 108, 'OTGW firmware · as of 2026-12-21 · codes refer to agentic-workflows.md', size=20, fill=P['muted'])

COLS = [  # x, width, letter, title, question, soft, strong
    (50, 650, 'A', 'COME IN', 'What is going on?', 'blue_soft', 'blue'),
    (760, 420, 'B', 'DECIDE', 'Only when there is a choice', 'flame_soft', 'flame'),
    (1240, 530, 'C', 'MAKE', 'Does it really work?', 'cool_soft', 'cool'),
    (1830, 520, 'D', 'GO OUT', 'Who gets it, and when?', 'ok_soft', 'ok'),
]
TOP, BOT = 140, 1040
for x, w, letter, title, question, soft, strong in COLS:
    s.rect(x, TOP, w, BOT - TOP, fill=P['bg'], stroke=P[strong], sw=2, rx=16)
    s.rect(x, TOP, w, 74, fill=P[soft], stroke=P[strong], sw=2, rx=16)
    s.text(x + 22, TOP + 48, f'{letter} · {title}', size=30, weight=800, family='d', fill=P[strong])
    s.text(x + w - 20, TOP + 47, question, size=18, fill=P['muted'], anchor='end')


def card(x, y, w, h, code, icon, title, lines, strong, fill='surface'):
    s.rect(x, y, w, h, fill=P[fill], stroke=P[strong], sw=1.8, rx=12)
    s.text(x + 16, y + 34, code, size=20, weight=800, family='d', fill=P[strong])
    s.text(x + 56, y + 34, title, size=22, weight=700, family='d')
    s.text(x + w - 14, y + 35, icon, size=24, anchor='end')
    for i, ln in enumerate(lines):
        s.text(x + 56, y + 62 + i * 24, ln, size=18, fill=P['muted'])


def arrow(d, color, end, dash=None, sw=3):
    s.path(d, P[color], sw=sw, end=end, dash=dash)


# A: four doors into one funnel
AX, AW = 70, 330
doors = [('A1', '💬', 'Discord, Tweakers', ['a question gets an answer,', 'a fault becomes a task']),
         ('A2', '🌍', 'GitHub issue', ['known already? add to it,', 'otherwise a new task']),
         ('A3', '🎁 👀', 'Pull request', ['someone offers code:', 'review, test, Robert decides']),
         ('A4', '🔬 🎨', 'Own findings', ['tests, reviews, screens,', 'the daily look back'])]
ys = []
for i, (c, ic, t, ln) in enumerate(doors):
    y = 246 + i * 192
    ys.append(y + 56)
    card(AX, y, AW, 112, c, ic, t, ln, 'blue')
FX, FY, FW, FH = 460, 440, 222, 250
s.rect(FX, FY, FW, FH, fill=P['blue_soft'], stroke=P['blue'], sw=2.4, rx=12)
s.text(FX + FW / 2, FY + 46, '🚦 📐', size=32, anchor='middle')
s.text(FX + FW / 2, FY + 88, 'A5 · Sort', size=26, weight=800, family='d', fill=P['blue'], anchor='middle')
for i, ln in enumerate(['Do we know it?', 'What kind is it?', 'Make a clear task', 'with requirements']):
    s.text(FX + FW / 2, FY + 126 + i * 28, ln, size=19, fill=P['muted'], anchor='middle')
for i, y in enumerate(ys):
    ty = FY + 45 + i * 53
    arrow(f'M{AX + AW + 4},{y} C{AX + AW + 38},{y} {FX - 44},{ty} {FX - 6},{ty}', 'cool', 'ah-cool')

# B: who decides
BX, BW = 780, 380
card(BX, 246, BW, 150, 'B1', '🧭', 'Robert', ['Do we do it, and when?', 'May it go public?', 'one question, with advice'], 'flame', 'flame_soft')
card(BX, 436, BW, 150, 'B1', '🎖️', 'Sergeant D', ['How should SAT behave?', 'no answer in 24 hours:', 'Robert or our advice, he can correct'], 'flame', 'flame_soft')
card(BX, 626, BW, 104, '', '📚', 'Written down first', ['only then we build'], 'flame')
arrow(f'M{BX + BW / 2},398 V430', 'muted', None, dash='3 6', sw=2)
arrow(f'M{BX + BW / 2},588 V620', 'flame', 'ah-flame')
s.rect(BX, 830, BW, 150, fill=P['surface'], stroke=P['muted'], sw=1.6, rx=12, dash='7 5')
s.text(BX + BW / 2, 872, 'No choice needed?', size=22, weight=700, family='d', anchor='middle')
s.text(BX + BW / 2, 904, 'A fault with a measurement', size=18, fill=P['muted'], anchor='middle')
s.text(BX + BW / 2, 930, 'goes straight to the makers', size=18, fill=P['muted'], anchor='middle')
arrow(f'M{FX + FW + 2},520 C{FX + FW + 44},520 {BX - 52},420 {BX - 7},420', 'flame', 'ah-flame')
arrow(f'M{FX + FW + 2},640 C{FX + FW + 44},640 {BX - 52},905 {BX - 7},905', 'cool', 'ah-cool')

# C: make
CX, CW = 1262, 486
card(CX, 246, CW, 112, 'C1', '🎨 📐', 'Choose and plan', ['almost finished work first · a screen? sketch it first', 'say beforehand how you will prove it'], 'cool')
card(CX, 398, CW, 136, 'C2', '⚙️ 🖥️ 🧰 📊', 'Make it', ['1 show the fault in the old version', '2 change it', '3 show it is gone in the new version'], 'cool')
card(CX, 574, CW, 112, 'C2', '🤖 👀', 'Check it', ['automatic checks, then a colleague who', 'looks for mistakes: more risk, stricter check'], 'amber', 'amber_soft')
card(CX, 726, CW, 136, 'C3', '🔬', 'Test on a real device', ['only the bench tester installs it', 'right version? does it do what was promised?', 'everything goes into the logbook'], 'amber', 'amber_soft')
card(CX, 902, CW, 104, '', '🚦', 'Turn to add it to the shared code', ['one at a time'], 'cool')
for a, b in [(360, 392), (536, 568), (688, 720), (864, 896)]:
    arrow(f'M{CX + CW / 2},{a} V{b}', 'cool', 'ah-cool')
arrow(f'M{CX + CW - 40},724 C{CX + CW + 16},680 {CX + CW + 16},520 {CX + CW + 6},480', 'crit', 'ah-flame', dash='7 6', sw=2.4)
s.text(CX + CW - 52, 712, 'not good: back', size=17, fill=P['crit'], weight=700, anchor='end')
arrow(f'M{BX + BW + 4},678 C{BX + BW + 50},678 {CX - 56},302 {CX - 7},302', 'flame', 'ah-flame')
arrow(f'M{BX + BW + 4},905 C{BX + BW + 62},905 {CX - 40},330 {CX - 7},330', 'cool', 'ah-cool')

# D: go out
DX, DW = 1852, 476
card(DX, 246, DW, 136, 'D1', '🏠 🌱', 'Alpha', ['for regular testers', 'after every approved change', 'in #alpha-testing'], 'ok')
card(DX, 432, DW, 136, 'D2', '👥 🌿', 'Beta', ['for everyone who wants to test', 'normally ran one hour first', '08:00 · 13:00 · 18:00'], 'ok')
card(DX, 618, DW, 136, 'D3', '🧭 🌳', 'Stable', ['for everyone', 'did well as a beta with testers', 'only after a yes from Robert'], 'crit', 'crit_soft')
card(DX, 850, DW, 136, 'D4', '🔥', 'Tell people', ['who asked for it hears that it is done', 'Sergeant D hears what changed in SAT'], 'blue', 'blue_soft')
for a, b, c in [(384, 426, 'ok'), (570, 612, 'ok'), (756, 844, 'cool')]:
    arrow(f'M{DX + DW / 2},{a} V{b}', c, 'ah-ok' if c == 'ok' else 'ah-cool')
arrow(f'M{DX + DW - 2},500 C{DX + DW + 16},560 {DX + DW + 16},800 {DX + DW - 40},844', 'cool', 'ah-cool', sw=2.4)
arrow(f'M{CX + CW + 4},954 C{CX + CW + 68},954 {DX - 66},314 {DX - 7},314', 'ok', 'ah-ok')

# the circle closes
arrow(f'M{DX + DW / 2},988 V1078 H34 Q22,1078 22,1066 V314 Q22,302 34,302 H62', 'blue', 'ah-cool', dash='10 7')
s.rect(960, 1060, 480, 36, fill=P['bg'], rx=8)
s.text(1200, 1085, 'new experiences and measurements come back in', size=20, fill=P['blue'], weight=700, anchor='middle')

# side routes
s.text(50, 1158, 'SIDE ROUTES', size=20, weight=700, family='m', fill=P['muted'], spacing='2')
side = [('S1', '🔥 🚦', 'Study a measurement', ['count the facts, make charts,', 'check, share']), ('S2', '📚', 'Update the manual', ['what changed? write it,', 'check it']),
        ('S3', '🖥️', 'Translate', ['word list, translate,', 'two critical readers']), ('S4', '📊 🧰', 'Look from a distance', ['fetch data of a joining unit,', 'make charts']),
        ('S5', '🚦', 'Daily look back', ['what went wrong?', 'improve it today'])]
for i, (c, ic, t, ln) in enumerate(side):
    card(50 + i * 464, 1176, 444, 112, c, ic, t, ln, 'muted')

# legend
s.path(f'M50,1322 H{W - 50}', P['line'], sw=1.5)
s.text(50, 1362, 'WHO IS WHO', size=20, weight=700, family='m', fill=P['muted'], spacing='2')
who = [('🧭', 'Robert, maintainer'), ('🎖️', 'Sergeant D, SAT'), ('🏠', 'Testers'), ('👥', 'Users'), ('🚦', 'Coordinator'), ('🔥', 'BlueFlame'), ('📐', 'Architect'),
       ('🎨', 'UX designer'), ('⚙️', 'Dev'), ('🧰', 'Dev 2'), ('🖥️', 'Web UI'), ('🔬', 'Bench tester'), ('📚', 'Docs'), ('📊', 'Dashboard builder')]
for i, (ic, t) in enumerate(who):
    x, y = 50 + (i % 7) * 330, 1406 + (i // 7) * 50
    s.text(x, y, ic, size=28)
    s.text(x + 46, y - 2, t, size=20, weight=600)

open(sys.argv[1], 'w', encoding='utf-8').write(s.render())
print('wrote', sys.argv[1])
