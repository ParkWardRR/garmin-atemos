#!/bin/bash
# Positive control for the MURS hunt.
#
# A quiet band is only evidence if the chain could hear VHF at all. NOAA
# weather radio on 162.550 MHz is a continuous high-power transmitter 8 MHz
# above the MURS channels, so it exercises the same antenna, tuner and gain
# path. Also tunes 1090 MHz, where these dongles are known to work, to show
# whether the single "PLL not locked" line is frequency-specific or an
# initialisation artifact.
set -u
cd /home/alfa/atemos-capture || exit 1
SECS="${1:-20}"
N=$((250000 * SECS))
GAIN=49.6
echo "== free dongle: NOAA 162.550 MHz, ${SECS}s  $(date -Is)"
rtl_sdr -d 86007964 -f 162550000 -s 250000 -g "$GAIN" -n "$N" ctl-162550-86007964.cu8 \
  2>rtl-ctl-162550-86007964.log
echo "== free dongle: 1090 MHz PLL check, 2s"
rtl_sdr -d 86007964 -f 1090000000 -s 250000 -g "$GAIN" -n 500000 ctl-1090-86007964.cu8 \
  2>rtl-ctl-1090-86007964.log
echo "== stopping readsb and balzo for the other two radios $(date -Is)"
systemctl --user stop readsb balzo
restore() {
  echo "== restoring services $(date -Is)"
  systemctl --user start readsb balzo
  sleep 3
  systemctl --user is-active readsb balzo
}
trap restore EXIT
for d in subghz915 adsb1090; do
  rtl_sdr -d "$d" -f 162550000 -s 250000 -g "$GAIN" -n "$N" "ctl-162550-${d}.cu8" \
    2>"rtl-ctl-162550-${d}.log" &
done
wait
echo "== control captures done $(date -Is)"
ls -l ctl-*.cu8 | awk '{print $5, $9}'
echo "== PLL lines"
grep -H "PLL not locked" rtl-ctl-*.log || echo "(none)"
