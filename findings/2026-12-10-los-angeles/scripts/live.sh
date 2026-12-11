#!/bin/bash
# Hijack all three RTL-SDRs for the US MURS hunt, then hand them back.
#
# Outage: two rounds of $SECS seconds. readsb (adsb1090) and balzo (subghz915)
# are systemd --user units; 86007964 is unclaimed. Centres come from
# "atemos bands --band us-murs": 151867500 keeps 151.880 clear of the tuner's
# DC spike, which the earlier 151880000 capture did not, and 154585000 covers
# the two wideband channels. Max tuner gain, because this is a presence check.
set -u
cd /home/alfa/atemos-capture || exit 1
SECS="${1:-150}"
N=$((250000 * SECS))
GAIN=49.6
echo "== stopping readsb and balzo $(date -Is)"
systemctl --user stop readsb balzo
restore() {
  echo "== restoring services $(date -Is)"
  systemctl --user start readsb balzo
  sleep 3
  systemctl --user is-active readsb balzo
}
trap restore EXIT
for F in 151867500 154585000; do
  echo "== hunt $F Hz, ${SECS}s, three radios, gain $GAIN  $(date -Is)"
  for d in 86007964 subghz915 adsb1090; do
    rtl_sdr -d "$d" -f "$F" -s 250000 -g "$GAIN" -n "$N" "hunt-${F}-${d}.cu8" \
      2>"rtl-hunt-${F}-${d}.log" &
  done
  wait
done
echo "== captures done $(date -Is)"
ls -l hunt-*.cu8 | awk '{print $5, $9}'
grep -hiE "lost|dropped|error|overflow" rtl-hunt-*.log 2>/dev/null | sort | uniq -c
