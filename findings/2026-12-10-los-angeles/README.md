# MURS hunt, Los Angeles, 10 December 2026

A negative result, with the measurements that make it one. Nothing matching the
Atemos frame format was received on any US MURS channel; the receive chain was
shown to work at VHF in the same session.

Open [report.html](report.html) for the written version with charts. This
directory is the evidence behind it.

## Site and rig

| | |
|---|---|
| Host | abaco, 34.0347 N 118.4682 W (Los Angeles) |
| Radios | 3 × Nooelec NESDR SMArt v5 (`86007964` spare, `subghz915` normally balzo @ 915 MHz, `adsb1090` normally readsb @ 1090 MHz) |
| Antennas | cut for 1090 MHz and 915 MHz — no VHF antenna was available |
| Sample rate | 250 kS/s, gain 49.6 dB (max) for the hunt, 40 dB for the earlier captures |
| Software | this repository at the commit that added `docs/us-murs.md` |

## What was captured

| Centre | Band | Radios | Length | Note |
|---|---|---|---|---|
| 151.8675 MHz | `us-murs-low` | all three | 150 s each | the planner's centre: 151.880 stays off the DC spike |
| 154.585 MHz | `us-murs-high` | all three | 150 s each | the planner's centre |
| 151.880 MHz | `us-murs-low` | all three + spare | 300 s each | earlier centre — puts 151.880 *on* the DC spike |
| 154.585 MHz | `us-murs-high` | all three + spare | 300 s each | earlier run |
| 153.000 MHz | `fw-153` | all three + spare | 300 s each | the firmware channel-table entry |
| 169.400 MHz | `eu-169` | all three + spare | 300 s each | the European plan, for contrast |
| 162.550 MHz | control | all three | 20 s each | NOAA weather radio, positive control |

## Result

22 listener runs plus 12 more sweeping the `alternate` and `diagnostic` modem
profiles. **Zero frames.** Every `*.frames.jsonl` in `results/` was empty, which
is why only the `*.stats.txt` counters and `*.survey.json` measurements are kept
here.

No MURS capture produced even a preamble candidate. One run did: the European
169.400 MHz capture on the `adsb1090` radio, with four candidates, all rejected
at the checksum, scattered across four different channels, with survey peaks
uniform across all five channels to within 0.3 dB — a broadband impulse, not a
2.5 kHz-wide FSK burst.

### The control

NOAA weather radio on 162.550 MHz, 8 MHz above the MURS block, through the same
antennas and gain:

| Radio | 162.550 floor | off-channel refs | margin |
|---|---|---|---|
| `86007964` | −28.4 dBFS | −42.3 | **+13.9 dB** |
| `subghz915` | −19.3 dBFS | −38.0 | **+18.7 dB** |
| `adsb1090` | −15.3 dBFS | −36.6 | **+21.3 dB** |

Every MURS channel sat within about a decibel of its neighbours in the same
capture. The chain hears VHF; the MURS channels were empty.

## Repeat scans

Each scan is one listening window, so they accumulate here rather than
replacing each other. `scripts/scan.sh` runs one end to end: control, two
capture rounds on all three radios, analysis.

| Scan | Local time | Per centre | Control margin | Frames | Preamble candidates |
|---|---|---|---|---|---|
| `hunt-*` | 10 Dec 2026, 22:06 (night) | 150 s | +13.9 / +18.7 / +21.3 dB | 0 | 0 |
| `scan-20261211-1112-*` | 11 Dec 2026, 11:12 (midday) | 150 s | +19.3 dB | 0 | 0 |

The midday scan was added because a hunting collar is likelier to be switched
on in daylight than at ten at night. Same result: no frames, no preamble
candidates on either centre on any radio, no sample drops, and every MURS
channel within 2.1–3.6 dB of its own floor — a burst would stand tens of dB
clear.

One operational note from that scan. Which dongle is unclaimed is **not
stable**: `readsb` was moved onto `86007964` on the evening of 10 December
because that dongle carries the building's good 1090 MHz antenna, leaving the
dongle *named* `adsb1090` idle. The first control capture failed because it
assumed the old owner. `scan.sh` now takes its control inside the service
outage for that reason. Everything here addresses radios by serial, never by
index — the enumeration order changed between the two scans.

## What it does not rule out

A US collar using a packet format that shares none of the Atemos preamble; a
collar out of range, switched off, or simply absent; and reduced sensitivity
from antennas cut for 1090 and 915 MHz. A kilowatt-class NOAA transmitter is a
much easier target than a 2 W collar.

## Files

- `report.html` — the written report.
- `results/*.stats.txt` — receiver counters per run (`--stats`).
- `results/*.survey.json` — per-channel floor, peak and frame counts from
  `tools/channel_survey.py`.
- `scripts/live.sh` — the three-radio capture, including stopping and restoring
  the services that own two of the dongles.
- `scripts/control.sh` — the NOAA control and the 1090 MHz PLL check.
- `scripts/analyze.sh`, `scripts/sweep.sh` — the analysis passes.
- `scripts/build_report.py` — builds `report.html` from `results/`.

The raw `.cu8` recordings (2.8 GB) are not in git; they stayed on abaco under
`~/atemos-capture`.

## Receive only

An RTL-SDR cannot transmit. Everything here is a receiver pointed at a
licence-free band to see whether anything was on it.
