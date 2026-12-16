"""Register bit diagrams for the manual, drawn from the datasheet data the website already has.

    python3 scripts/register-figures.py [../encs4110/public/registers.json]

writes resources/registers/<NAME>.svg and <NAME>.pdf (rsvg-convert) for every register in REGISTERS.
The chapters include the PDFs with \\includegraphics, so building the manual needs neither this
script nor Inkscape; rerun it only to add or change a register.

registers.json is parsed from the TM4C123GH6PM datasheet by encs4110/scripts/register-data.py:
per register t title, o offset, a type, r reset, p page, f [[hi, lo, name, type, reset, ...]].

The drawing follows the datasheet's own register figures: a header (name, offset, type and reset,
datasheet page), bits 31-16 over 15-0, a heavy outer frame, short notches at the bit boundaries
inside multi-bit fields, grey reserved fields, and Type and Reset rows under each half.
The field labels are set like the website's register diagrams (encs4110/.vitepress/registers.mts).
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, '..', 'encs4110', 'public', 'registers.json')
OUT = os.path.join(ROOT, 'resources', 'registers')

REGISTERS = """
RCGCGPIO GPIOCR GPIODIR GPIODEN GPIODATA GPIOPUR GPIOPDR GPIOIS GPIOIBE GPIOIEV GPIOIM GPIOMIS GPIOICR
GPIOAFSEL GPIOAMSEL
STCTRL STRELOAD STCURRENT
GPTMCFG GPTMTAMR GPTMTAILR GPTMTAPR GPTMCTL GPTMIMR GPTMICR
RCGCADC ADCACTSS ADCSSMUX3 ADCSSCTL3 ADCEMUX ADCPSSI ADCSSFIFO3 ADCRIS ADCIM ADCISC
RCGCUART UARTCTL UARTIBRD UARTFBRD UARTLCRH UARTCC UARTFR UARTDR
""".split()

# Where the parser got a register wrong (checked against the datasheet page)
FIX = {
    # p. 141: the CURRENT row was not picked up
    'STCURRENT': [[31, 24, 'reserved'], [23, 0, 'CURRENT', 'RWC', '0x00.0000']],
}

CELL, NUM, BOX, TR, GAP, LEFT, HEAD = 40, 14, 30, 11, 14, 34, 30
FONT = 'Helvetica, Arial, sans-serif'
INK, SOFT, FAINT, RES = '#222', '#666', '#999', '#e6e6e6'
STYLE = {True: ' font-style="italic"', False: ' font-weight="bold"'}


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def hexval(s):
    try:
        return int(s.replace('.', ''), 16 if s.lower().startswith('0x') else 2)
    except (ValueError, AttributeError):
        return None


def fields(name, reg):
    """[(hi, lo, name, type, reset of the field or None, reserved)], once over bits 31-0"""
    out, seen = [], [0] * 32
    for f in FIX.get(name, reg['f']):
        if any(seen[b] for b in range(f[1], f[0] + 1)):
            break  # UARTDR: the next register's (UARTRSR/UARTECR) rows follow; keep the first set
        for b in range(f[1], f[0] + 1):
            seen[b] = 1
        res = f[2].lower() == 'reserved'
        out.append((f[0], f[1], f[2], 'RO' if res else (f[3] if len(f) > 3 else '-'),
                    0 if res else hexval(f[4] if len(f) > 4 else None), res))
    if not all(seen):
        raise SystemExit(f'{name}: fields do not cover bits 31-0; add it to FIX')
    return out


def reset_bit(rv, f, bit):
    if rv is not None:
        return str((rv >> bit) & 1)
    hi, lo, _, _, fr, _ = f
    return '-' if fr is None else str((fr >> (bit - lo)) & 1)


def svg(name, reg):
    fl = fields(name, reg)
    rv = hexval(reg.get('r'))
    rowh = NUM + BOX + 2 * TR + 4
    W, H = LEFT + 16 * CELL, HEAD + 2 * rowh + GAP + 2
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W + 1} {H}" width="{W + 1}" height="{H}" '
         f'font-family="{FONT}" role="img" aria-label="{esc(name)} register bits">']
    s.append(f'<text x="{LEFT}" y="12" font-size="11.5" font-weight="bold" fill="{INK}">{esc(name)}'
             f'<tspan dx="6" font-weight="normal" fill="{SOFT}">{esc(reg["t"])}</tspan></text>')
    s.append(f'<text x="{LEFT}" y="25" font-size="9" fill="{SOFT}">Offset {reg["o"]}   ·   '
             f'Type {reg.get("a", "-")}, reset {reg.get("r", "-")}   ·   Datasheet p. {reg["p"]}</text>')
    for k in range(2):
        top = HEAD + k * (rowh + GAP)
        hi_b, lo_b = 31 - 16 * k, 16 - 16 * k
        x = lambda bit: LEFT + (hi_b - bit) * CELL
        by = top + NUM
        for b in range(hi_b, lo_b - 1, -1):
            s.append(f'<text x="{x(b) + CELL / 2}" y="{top + 10}" font-size="9" fill="{SOFT}" text-anchor="middle">{b}</text>')
        for f in fl:
            hi, lo, n, t, _, r = f
            h, l = min(hi, hi_b), max(lo, lo_b)
            if h < l:
                continue
            x0, w = x(h), (h - l + 1) * CELL
            s.append(f'<rect x="{x0}" y="{by}" width="{w}" height="{BOX}" fill="{RES if r else "#fff"}" '
                     f'stroke="{INK}" stroke-width="0.8"/>')
            for bit in range(l + 1, h + 1):
                xb = x(bit) + CELL
                s.append(f'<line x1="{xb}" y1="{by}" x2="{xb}" y2="{by + 5}" stroke="{INK}" stroke-width="0.8"/>')
                s.append(f'<line x1="{xb}" y1="{by + BOX - 5}" x2="{xb}" y2="{by + BOX}" stroke="{INK}" stroke-width="0.8"/>')
            label = 'res.' if r and h == l else n
            room = w - 6
            size = min(11, room / (0.66 * len(label)))
            fit = f' textLength="{room}" lengthAdjust="spacingAndGlyphs"' if size < 7 else ''
            s.append(f'<text x="{x0 + w / 2}" y="{by + BOX / 2 + 0.5}" font-size="{max(size, 7):.1f}"{fit} '
                     f'text-anchor="middle" dominant-baseline="central" fill="{FAINT if r else INK}"'
                     f'{STYLE[r]}>{esc(label)}</text>')
            for bit in range(l, h + 1):
                xc = x(bit) + CELL / 2
                s.append(f'<text x="{xc}" y="{by + BOX + TR - 1}" font-size="8" fill="{SOFT}" text-anchor="middle">{t}</text>')
                s.append(f'<text x="{xc}" y="{by + BOX + 2 * TR}" font-size="8" fill="{SOFT}" text-anchor="middle">'
                         f'{reset_bit(rv, f, bit)}</text>')
        s.append(f'<rect x="{LEFT}" y="{by}" width="{16 * CELL}" height="{BOX}" fill="none" stroke="{INK}" stroke-width="1.6"/>')
        s.append(f'<text x="{LEFT - 4}" y="{by + BOX + TR - 1}" font-size="8" fill="{SOFT}" text-anchor="end">Type</text>')
        s.append(f'<text x="{LEFT - 4}" y="{by + BOX + 2 * TR}" font-size="8" fill="{SOFT}" text-anchor="end">Reset</text>')
    s.append('</svg>\n')
    return '\n'.join(s)


def main():
    data = json.load(open(SRC))
    os.makedirs(OUT, exist_ok=True)
    for name in REGISTERS:
        path = os.path.join(OUT, name + '.svg')
        with open(path, 'w') as fh:
            fh.write(svg(name, data[name]))
        subprocess.run(['rsvg-convert', '-f', 'pdf', '-o', path[:-4] + '.pdf', path], check=True)
    print(f'{len(REGISTERS)} registers -> {os.path.relpath(OUT, ROOT)}/')


if __name__ == '__main__':
    main()
