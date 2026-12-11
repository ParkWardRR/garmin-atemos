#!/bin/bash
# One MURS scan: control, capture, analyse, summarise.
#
# Captures are tagged with the start time so repeat scans accumulate instead of
# overwriting each other. readsb (adsb1090) and balzo (subghz915) are stopped
# only for the capture rounds and restored by the trap on any exit path.
set -u
cd /home/alfa/atemos-capture || exit 1
TAG="${1:-$(date +%Y%m%d-%H%M)}"
SECS="${2:-150}"
N=$((250000 * SECS))
GAIN=49.6
P=~/.venv-atemos/bin/python
echo "== scan $TAG, ${SECS}s per centre, gain $GAIN  $(date -Is)"

echo "== stopping readsb and balzo $(date -Is)"
systemctl --user stop readsb balzo
restore() {
  echo "== restoring services $(date -Is)"
  systemctl --user start readsb balzo
  sleep 3
  systemctl --user is-active readsb balzo | tr '\n' ' '; echo
}
trap restore EXIT

# Positive control: if NOAA is not there the rest of the scan means nothing.
# It runs inside the outage because which radio is unclaimed is not stable --
# the services pick a dongle by serial at start, and that choice has changed
# across restarts. Addressing by serial is what keeps the rest reproducible.
rtl_sdr -d 86007964 -f 162550000 -s 250000 -g "$GAIN" -n 5000000 "ctl-${TAG}.cu8" \
  2>"rtl-ctl-${TAG}.log"
cd ~/atemos-code || exit 1
CTL=$($P tools/channel_survey.py ~/atemos-capture/ctl-${TAG}.cu8 --band eu-169 \
  --center-hz 162550000 --channel-hz 162550000 --channel-hz 162480000 --channel-hz 162620000 \
  | $P -c 'import json,sys,statistics
d=json.load(sys.stdin); f={c["channel_hz"]:c["floor_dbfs"] for c in d["channels"]}
refs=[v for k,v in f.items() if k!=162550000]
print("%.1f" % (f[162550000]-statistics.median(refs)))')
echo "== NOAA control margin: +${CTL} dB"
cd /home/alfa/atemos-capture || exit 1

for F in 151867500 154585000; do
  echo "== $F Hz, three radios  $(date -Is)"
  for d in 86007964 subghz915 adsb1090; do
    rtl_sdr -d "$d" -f "$F" -s 250000 -g "$GAIN" -n "$N" "scan-${TAG}-${F}-${d}.cu8" \
      2>"rtl-scan-${TAG}-${F}-${d}.log" &
  done
  wait
done
restore
trap - EXIT

echo "== analysing $(date -Is)"
for d in 86007964 subghz915 adsb1090; do
  echo "scan-${TAG}-151867500-$d.cu8 us-murs-low 151867500"
  echo "scan-${TAG}-154585000-$d.cu8 us-murs-high 154585000"
done | xargs -P 2 -I{} sh -c "~/atemos-hunt/analyze.sh {}"
echo "== drops"
grep -hiE "lost|dropped|overflow" rtl-scan-${TAG}-*.log 2>/dev/null | sort | uniq -c || true
echo "== scan $TAG done $(date -Is)"
