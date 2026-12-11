#!/usr/bin/env python3
"""Build the Atemos/MURS hunt report HTML from the analysis results.

Usage: build_report.py <results-dir> <out.html>
"""
import json
import pathlib
import statistics
import sys

RESULTS = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])

RADIOS = {
    "86007964": ("86007964", "spare, unclaimed", "slot 1"),
    "subghz915": ("subghz915", "balzo sub-GHz detector, 915 MHz", "slot 2"),
    "adsb1090": ("adsb1090", "readsb ADS-B decoder, 1090 MHz", "slot 3"),
}
SERIES = {"86007964": ("#257de0", "#338ced"),
          "subghz915": ("#f47230", "#e76624"),
          "adsb1090": ("#00b894", "#00a888")}


def load(pattern):
    out = {}
    for path in sorted(RESULTS.glob(pattern)):
        try:
            out[path.name] = json.loads(path.read_text())
        except json.JSONDecodeError:
            pass
    return out


def stats_for(tag):
    path = RESULTS / f"{tag}.stats.txt"
    if not path.exists():
        return None
    text = path.read_text()
    start = text.find("{")
    if start < 0:
        return None
    try:
        return json.loads(text[start:])
    except json.JSONDecodeError:
        return None


def frames_for(tag):
    path = RESULTS / f"{tag}.frames.jsonl"
    return sum(1 for line in path.read_text().splitlines() if line.strip()) if path.exists() else 0


def relative(survey):
    """Each channel's floor minus the median floor of the other channels."""
    rows = survey["channels"]
    floors = {r["channel_hz"]: r["floor_dbfs"] for r in rows}
    out = {}
    for channel, floor in floors.items():
        others = [f for c, f in floors.items() if c != channel]
        if others:
            out[channel] = round(floor - statistics.median(others), 2)
    return out


def fmt_mhz(hz):
    return f"{hz / 1e6:.4f}".rstrip("0").rstrip(".")


surveys = load("*.survey.json")

# --- chart: dB above the same-capture reference floor -------------------------
control = {}
for radio in RADIOS:
    survey = surveys.get(f"ctl-162550-{radio}.survey.json")
    if survey:
        floors = {r["channel_hz"]: r["floor_dbfs"] for r in survey["channels"]}
        refs = [f for c, f in floors.items() if c != 162550000]
        if 162550000 in floors and refs:
            control[radio] = round(floors[162550000] - statistics.median(refs), 2)

hunt = {}
for radio in RADIOS:
    for center, band in ((151867500, "us-murs-low"), (154585000, "us-murs-high")):
        survey = surveys.get(f"hunt-{center}-{radio}.survey.json")
        if survey:
            for channel, value in relative(survey).items():
                hunt.setdefault(channel, {})[radio] = value

columns = [("162.550 MHz\nNOAA control", control)]
columns += [(f"{fmt_mhz(c)} MHz\nMURS", v) for c, v in sorted(hunt.items())]

span = max([abs(v) for _, col in columns for v in col.values()] + [1])
ceiling = max(5, 5 * round(span / 5 + 0.5))

BAR_W, GAP, GROUP_GAP = 13, 2, 26
PLOT_H, PAD_L, PAD_T, PAD_B = 230, 58, 18, 58
group_w = len(RADIOS) * BAR_W + (len(RADIOS) - 1) * GAP
plot_w = len(columns) * group_w + (len(columns) - 1) * GROUP_GAP
width, height = plot_w + PAD_L + 24, PLOT_H + PAD_T + PAD_B


def y_of(value):
    return PAD_T + PLOT_H - (value / ceiling) * PLOT_H


bars, labels, ticks = [], [], []
for index in range(0, ceiling + 1, 5):
    y = y_of(index)
    ticks.append(f'<line class="grid" x1="{PAD_L}" x2="{PAD_L + plot_w}" y1="{y:.1f}" y2="{y:.1f}"/>'
                 f'<text class="tick" x="{PAD_L - 10}" y="{y + 4:.1f}" text-anchor="end">{index}</text>')
for ci, (name, column) in enumerate(columns):
    gx = PAD_L + ci * (group_w + GROUP_GAP)
    for ri, radio in enumerate(RADIOS):
        value = column.get(radio)
        x = gx + ri * (BAR_W + GAP)
        if value is None:
            continue
        top, base = y_of(max(value, 0)), y_of(0)
        bars.append(
            f'<g class="bar s{ri + 1}"><title>{radio}: {value:+.2f} dB at {name.splitlines()[0]}</title>'
            f'<rect x="{x}" y="{top:.1f}" width="{BAR_W}" height="{max(abs(base - top), 1.5):.1f}" rx="4"/></g>')
        # Selective direct labels: a number on every near-zero bar would collide
        # with its neighbours and say nothing. The table below carries them all.
        if abs(value) >= 2:
            labels.append(f'<text class="value" x="{x + BAR_W / 2:.1f}" y="{top - 6:.1f}" '
                          f'text-anchor="middle">{value:+.1f}</text>')
    head, tail = name.split("\n")
    labels.append(f'<text class="axis" x="{gx + group_w / 2:.1f}" y="{PAD_T + PLOT_H + 20:.1f}" '
                  f'text-anchor="middle">{head}</text>'
                  f'<text class="axis dim" x="{gx + group_w / 2:.1f}" y="{PAD_T + PLOT_H + 36:.1f}" '
                  f'text-anchor="middle">{tail}</text>')
chart = (f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
         f'aria-label="Channel floor relative to neighbouring channels, by radio">'
         f'{"".join(ticks)}'
         f'<line class="axisline" x1="{PAD_L}" x2="{PAD_L + plot_w}" y1="{y_of(0):.1f}" y2="{y_of(0):.1f}"/>'
         f'{"".join(bars)}{"".join(labels)}'
         f'<text class="tick" x="14" y="{PAD_T + PLOT_H / 2:.1f}" transform="rotate(-90 14 '
         f'{PAD_T + PLOT_H / 2:.1f})" text-anchor="middle">dB above neighbours</text></svg>')

# --- run tables ---------------------------------------------------------------
HUNT_RUNS = [(f"hunt-{c}-{r}", fmt_mhz(c), b, RADIOS[r][0], "150 s", "tonight, planner centre")
             for c, b in ((151867500, "us-murs-low"), (154585000, "us-murs-high")) for r in RADIOS]
EARLIER = [(f"{tag}-{r}", mhz, band, RADIOS[r][0], "300 s", note)
           for tag, mhz, band, note in (("151880", "151.88", "us-murs-low", "centred on a channel (DC spike)"),
                                        ("154585", "154.585", "us-murs-high", "earlier run"),
                                        ("153000", "153", "fw-153", "firmware table entry"),
                                        ("169400", "169.4", "eu-169", "European plan, for contrast"))
           for r in RADIOS]
SINGLE = [("151880-murs-low", "151.88", "us-murs-low", "86007964", "300 s", "first MURS capture"),
          ("154585-murs-high", "154.585", "us-murs-high", "86007964", "300 s", "first MURS capture"),
          ("153000-fwtable", "153", "fw-153", "86007964", "300 s", "firmware table entry"),
          ("169400-maxgain", "169.4", "eu-169", "86007964", "300 s", "max gain sensitivity check")]

rows, total_seconds, total_windows, total_frames, total_candidates = [], 0.0, 0, 0, 0
for tag, mhz, band, radio, length, note in HUNT_RUNS + EARLIER + SINGLE:
    st = stats_for(tag)
    if st is None:
        continue
    total_seconds += st["samples"] / 250000
    total_windows += st["windows"]
    total_frames += frames_for(tag)
    total_candidates += st["preamble_candidates"]
    rows.append(f"<tr><td class=\"mono\">{tag}</td><td>{mhz}</td><td class=\"mono\">{band}</td>"
                f"<td class=\"mono\">{radio}</td><td class=\"num\">{st['channels_searched']}</td>"
                f"<td class=\"num\">{st['windows']}</td><td class=\"num\">{st['preamble_candidates']}</td>"
                f"<td class=\"num\">{frames_for(tag)}</td><td class=\"dim\">{note}</td></tr>")

phy_rows = []
for phy in ("alternate", "diagnostic"):
    runs = [(f"hunt-{c}-{r}-{phy}") for c in (151867500, 154585000) for r in RADIOS]
    present = [stats_for(tag) for tag in runs]
    present = [s for s in present if s]
    if present:
        phy_rows.append(f"<tr><td class=\"mono\">{phy}</td><td class=\"num\">{len(present)}</td>"
                        f"<td class=\"num\">{sum(s['windows'] for s in present)}</td>"
                        f"<td class=\"num\">{sum(s['preamble_candidates'] for s in present)}</td>"
                        f"<td class=\"num\">{sum(frames_for(t) for t in runs)}</td></tr>")

control_rows = []
for radio in RADIOS:
    survey = surveys.get(f"ctl-162550-{radio}.survey.json")
    if not survey:
        continue
    floors = {r["channel_hz"]: r["floor_dbfs"] for r in survey["channels"]}
    refs = [f for c, f in floors.items() if c != 162550000]
    control_rows.append(
        f"<tr><td class=\"mono\">{radio}</td><td class=\"dim\">{RADIOS[radio][1]}</td>"
        f"<td class=\"num\">{floors.get(162550000, float('nan')):.1f}</td>"
        f"<td class=\"num\">{statistics.median(refs):.1f}</td>"
        f"<td class=\"num strong\">{control.get(radio, 0):+.1f}</td></tr>")

legend = "".join(
    f'<span class="key"><i class="s{i + 1}"></i>{RADIOS[r][0]}</span>' for i, r in enumerate(RADIOS))

chart_rows = []
for name, column in columns:
    head, tail = name.split("\n")
    cells = "".join(f'<td class="num">{column[r]:+.2f}</td>' if r in column else '<td class="num dim">—</td>'
                    for r in RADIOS)
    chart_rows.append(f'<tr><td>{head}</td><td class="dim">{tail}</td>{cells}</tr>')
chart_table = (f'<table><thead><tr><th>Channel</th><th></th>'
               + "".join(f'<th class="num mono">{RADIOS[r][0]}</th>' for r in RADIOS)
               + f'</tr></thead><tbody>{"".join(chart_rows)}</tbody></table>')

html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Atemos to MURS — the Los Angeles hunt, 10 Dec 2026</title>
<style>
  :root {{ color-scheme: light dark;
    --surface-1:#ffffff; --surface-2:#f7f7f7; --line:#e4e4e4;
    --text-primary:#191919; --text-secondary:#666666;
    --s1:#257de0; --s2:#f47230; --s3:#00b894; }}
  @media (prefers-color-scheme: dark) {{ :root {{
    --surface-1:#191919; --surface-2:#202020; --line:#333333;
    --text-primary:#efefef; --text-secondary:#9c9c9c;
    --s1:#338ced; --s2:#e76624; --s3:#00a888; }} }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:40px 24px 72px; background:var(--surface-1); color:var(--text-primary);
    font:15px/1.6 ui-sans-serif,-apple-system,"Segoe UI",Roboto,sans-serif; }}
  main {{ max-width:960px; margin:0 auto; }}
  h1 {{ font-size:28px; line-height:1.25; margin:0 0 6px; letter-spacing:-.02em; }}
  h2 {{ font-size:19px; margin:44px 0 10px; letter-spacing:-.01em; }}
  h3 {{ font-size:15px; margin:26px 0 6px; }}
  p, li {{ color:var(--text-primary); }}
  .sub {{ color:var(--text-secondary); margin:0 0 28px; }}
  .tiles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin:24px 0 8px; }}
  .tile {{ background:var(--surface-2); border:1px solid var(--line); border-radius:10px; padding:14px 16px; }}
  .tile .n {{ font-size:26px; font-weight:650; letter-spacing:-.02em; }}
  .tile .l {{ font-size:12.5px; color:var(--text-secondary); }}
  table {{ border-collapse:collapse; width:100%; font-size:13.5px; margin:10px 0 6px; }}
  th, td {{ text-align:left; padding:7px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ font-size:11.5px; text-transform:uppercase; letter-spacing:.04em; color:var(--text-secondary);
    font-weight:600; }}
  td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .mono {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12.5px; }}
  .dim {{ color:var(--text-secondary); }}
  .strong {{ font-weight:650; }}
  pre {{ background:var(--surface-2); border:1px solid var(--line); border-radius:10px; padding:14px 16px;
    overflow-x:auto; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12.5px; }}
  .card {{ background:var(--surface-2); border:1px solid var(--line); border-radius:12px; padding:18px 20px; }}
  .legend {{ display:flex; gap:18px; flex-wrap:wrap; margin:4px 0 2px; font-size:13px;
    color:var(--text-secondary); }}
  .key {{ display:flex; align-items:center; gap:7px; }}
  .key i {{ width:11px; height:11px; border-radius:3px; display:inline-block; }}
  .key i.s1, .bar.s1 rect {{ background:var(--s1); fill:var(--s1); }}
  .key i.s2, .bar.s2 rect {{ background:var(--s2); fill:var(--s2); }}
  .key i.s3, .bar.s3 rect {{ background:var(--s3); fill:var(--s3); }}
  .bar rect {{ stroke:var(--surface-2); stroke-width:2; }}
  .bar:hover rect {{ stroke:var(--text-primary); }}
  svg text {{ fill:var(--text-secondary); font:11px ui-sans-serif,-apple-system,sans-serif; }}
  svg text.value {{ fill:var(--text-primary); font-size:10.5px; font-variant-numeric:tabular-nums; }}
  svg text.axis {{ font-size:11px; }}
  svg text.axis.dim {{ fill:var(--text-secondary); font-size:10px; }}
  .grid {{ stroke:var(--line); stroke-width:1; }}
  .axisline {{ stroke:var(--text-secondary); stroke-width:1; }}
  .note {{ border-left:3px solid var(--s2); padding:2px 0 2px 14px; margin:18px 0; color:var(--text-primary); }}
  footer {{ margin-top:52px; padding-top:18px; border-top:1px solid var(--line); color:var(--text-secondary);
    font-size:12.5px; }}
  a {{ color:var(--s1); }}
</style></head>
<body><main>

<h1>Atemos to MURS: hunting a Garmin dog collar over Los Angeles</h1>
<p class="sub">10 December 2026 · abaco, 34.0347&deg;&nbsp;N 118.4682&deg;&nbsp;W · three RTL-SDRs ·
{total_seconds / 60:.0f} minutes of VHF analysed · <span class="mono">garmin-atemos</span></p>

<div class="tiles">
  <div class="tile"><div class="n">{total_frames}</div><div class="l">collar frames decoded</div></div>
  <div class="tile"><div class="n">{total_candidates}</div><div class="l">preamble candidates</div></div>
  <div class="tile"><div class="n">{total_windows:,}</div><div class="l">processing windows</div></div>
  <div class="tile"><div class="n">+{max(control.values()):.0f} dB</div><div class="l">control signal margin</div></div>
</div>

<h2>The question</h2>
<p>This decoder was built for Garmin's <strong>Atemos K5/KT15</strong>, which is the European and Asian
version of its dog-tracking system: five 12.5&nbsp;kHz channels between 169.4125 and 169.4625&nbsp;MHz. That
block is a European allocation. abaco sits in Los Angeles, where Garmin's equivalent collars &mdash; the
<strong>DC&nbsp;40</strong>, <strong>T&nbsp;5</strong> and <strong>TT&nbsp;15</strong> &mdash; transmit on the
five US <strong>MURS</strong> channels at 151.820, 151.880, 151.940, 154.570 and 154.600&nbsp;MHz instead. So
the receiver was pointed 15&nbsp;MHz away from anything that could answer.</p>
<p>Two things were done about that: the receiver was made band-agnostic so the US plan is a flag, and then
the US plan was actually hunted with every radio on this host.</p>

<h2>What changed in the code</h2>
<ul>
  <li><strong>Channel plans and modem profiles are now tables</strong> (<span class="mono">atemos/bands.py</span>).
      <span class="mono">--band</span> picks <span class="mono">eu-169</span>,
      <span class="mono">us-murs</span>, <span class="mono">us-murs-low</span>,
      <span class="mono">us-murs-high</span> or <span class="mono">fw-153</span>;
      <span class="mono">--phy</span> picks one of the three firmware modem profiles. The receiver reads its
      frame geometry, filter cutoffs and accepted tone separation from the profile, so the European path is
      numerically unchanged.</li>
  <li><strong>A capture planner.</strong> The five MURS channels span 2.78&nbsp;MHz, which no single RTL-SDR
      capture covers at the 6&nbsp;kHz guard this receiver keeps. <span class="mono">atemos bands</span>
      splits them into two tunings and keeps every channel at least 12.5&nbsp;kHz off the tuner's DC spike.</li>
  <li><strong>Garmin's collar-ID mapping.</strong> The handheld assigns a channel from the collar ID, ten IDs
      per channel, so a known ID narrows the search to one channel.</li>
  <li><strong>Evidence for negative results.</strong> <span class="mono">--stats</span> exposes the detector
      counters, and <span class="mono">tools/channel_survey.py</span> measures per-channel energy with no
      protocol assumptions.</li>
</ul>
<div class="note">Retuning is the easy half. The preamble, sync byte, nine-byte body and 10-bit checksum are
still the ones read out of Atemos 7.10 firmware. No US collar firmware was analysed and no US capture has
been decoded, so <span class="mono">--band us-murs</span> is a correctly tuned receiver, not a US decoder.</div>

<h2>The rig, and whether it could hear anything at all</h2>
<p>A quiet band only means something if the chain works. NOAA weather radio on 162.550&nbsp;MHz is a
continuous high-power transmitter 8&nbsp;MHz above the MURS block, through the same antennas, tuners and gain
setting. All three radios see it well clear of their own noise floor.</p>
<table><thead><tr><th>Radio</th><th>Day job</th><th class="num">162.550 floor (dBFS)</th>
<th class="num">off-channel refs</th><th class="num">margin</th></tr></thead>
<tbody>{''.join(control_rows)}</tbody></table>
<p class="dim">Off-channel references are 162.480 and 162.620&nbsp;MHz in the same capture. A continuous
carrier raises a channel's own median, so it shows as a raised floor rather than as a peak &mdash; which is
why the comparison is against neighbouring channels.</p>

<h2>What the MURS channels looked like</h2>
<p>Same measurement, same metric: each channel's noise floor against its neighbours in the same capture. The
control stands {min(control.values()):+.0f} to {max(control.values()):+.0f}&nbsp;dB above its neighbours.
Every MURS channel sits within about a decibel of its own, which is what an empty channel looks like.</p>
<div class="card">
  <div class="legend">{legend}</div>
  {chart}
</div>
<details><summary class="dim">The same numbers as a table (dB above the other channels in the same capture)</summary>
{chart_table}</details>

<h2>Every run</h2>
<p>Tonight's hunt used the planner's centres at maximum tuner gain, all three radios at once, 150&nbsp;s per
centre. The earlier captures from the same evening are included for contrast, among them one centred on
151.880&nbsp;MHz &mdash; directly on a channel, so that channel sat on the DC spike. No run on any MURS
channel produced a frame or even a preamble candidate; the single run that detected anything was on the
European band, and is picked apart below.</p>
<table><thead><tr><th>Capture</th><th>Centre (MHz)</th><th>Band</th><th>Radio</th><th class="num">Ch</th>
<th class="num">Windows</th><th class="num">Preamble</th><th class="num">Frames</th><th>Note</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>

<h3>The one run that was not all zeros</h3>
<p>One capture produced detections: the <strong>European</strong> 169.400&nbsp;MHz recording on the
<span class="mono">adsb1090</span> radio, with <strong>four preamble candidates</strong> &mdash; bursts whose
amplitude and preamble correlation were good enough to slice. All four failed the nine-byte position layout
and its checksum, so nothing was emitted. Three things say this was noise rather than a collar:</p>
<ul>
  <li>The four landed on <strong>four different channels</strong> (two on 169.4125, one each on 169.4250 and
      169.4625, none on the middle two). A collar transmits on one channel.</li>
  <li>The survey peaks are <strong>uniform across all five channels</strong> to within 0.3&nbsp;dB
      (5.3&ndash;5.6&nbsp;dB over floor). Energy that appears equally 50&nbsp;kHz away is broadband impulse
      noise, not a 2.5&nbsp;kHz-wide FSK burst.</li>
  <li>No 20&nbsp;ms frame anywhere in that capture reached floor&nbsp;+&nbsp;6&nbsp;dB, and there was no
      repetition at the 2.5&nbsp;s cycle a collar uses.</li>
</ul>
<p class="dim">This is what the counters are for: four rejected candidates in 300&nbsp;s is a false-alarm rate,
and being able to say so is the difference between a negative result and an absence of output.</p>

<h3>Sweeping the other firmware modem profiles</h3>
<p>If a US collar used a different symbol rate, preamble length or sync byte, the ordinary profile would
never correlate. Both other profiles in the firmware were run over tonight's six captures.</p>
<table><thead><tr><th>PHY profile</th><th class="num">Runs</th><th class="num">Windows</th>
<th class="num">Preamble</th><th class="num">Frames</th></tr></thead>
<tbody>{''.join(phy_rows)}</tbody></table>

<h3>The live path, on hardware</h3>
<p>Piping <span class="mono">rtl_sdr</span> straight into the listener for 60&nbsp;s of real RF: 134 windows,
three channels searched, 18&nbsp;s of processing &mdash; about 30% of real time, with no sample loss. The
streaming receiver keeps up with a live SDR on this host.</p>

<h2>What this rules out, and what it does not</h2>
<ul>
  <li><strong>Ruled out:</strong> a Garmin collar transmitting the Atemos nine-byte format, on any of the five
      MURS channels, loudly enough for these antennas, during the windows measured. Also ruled out: the two
      other firmware modem profiles on those channels, in those windows.</li>
  <li><strong>Not ruled out:</strong> a collar on a US-specific packet format that shares none of the Atemos
      preamble. A collar out of range, switched off, or simply not present &mdash; the most likely answer in a
      residential neighbourhood with no hunting dogs on the air.</li>
  <li><strong>Not ruled out:</strong> reduced sensitivity. These are 1090&nbsp;MHz and 915&nbsp;MHz antennas
      pressed into VHF service. They hear a kilowatt-class NOAA transmitter comfortably; a 2&nbsp;W collar a
      few kilometres away is a much weaker proposition.</li>
  <li><strong>Settled along the way:</strong> the single <span class="mono">[R82XX] PLL not locked!</span>
      line every <span class="mono">rtl_sdr</span> run prints appears at 1090&nbsp;MHz too, where these
      dongles do production ADS-B work daily. It is an initialisation artifact, not a failed tune.</li>
</ul>

<h2>Reproduce it</h2>
<pre>python3 -m atemos bands --band us-murs --collar-id 23
rtl_sdr -f 151867500 -s 250000 - | python -m atemos listen - --band us-murs-low --stats
rtl_sdr -f 154585000 -s 250000 - | python -m atemos listen - --band us-murs-high --stats
python3 tools/channel_survey.py capture.cu8 --band us-murs-low --center-hz 151867500</pre>
<p>Captures and per-run results are on abaco under
<span class="mono">~/atemos-capture</span> and <span class="mono">~/atemos-hunt/results</span>.</p>

<footer>Receive only. Everything here is a receiver; an RTL-SDR cannot transmit. Listening to your own collar,
or to a signal you have permission to study, is the intended use.</footer>
</main></body></html>
"""

OUT.write_text(html)
print(f"wrote {OUT} ({len(html)} bytes), {len(rows)} runs, control {control}")
