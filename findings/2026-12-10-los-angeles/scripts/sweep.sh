#!/bin/bash
# Analyse every capture with the new band-aware listener and the energy survey.
# Two at a time: abaco is a 4-core box still running readsb, balzo and sorvolo.
set -u
cd /home/alfa/atemos-capture || exit 1
A=~/atemos-hunt/analyze.sh
JOBS=()
# Tonight's hunt, on the planner's centres.
for d in 86007964 subghz915 adsb1090; do
  JOBS+=("hunt-151867500-$d.cu8 us-murs-low 151867500")
  JOBS+=("hunt-154585000-$d.cu8 us-murs-high 154585000")
done
# The earlier captures, including the one centred on a channel (DC spike).
for d in 86007964 subghz915 adsb1090; do
  JOBS+=("151880-$d.cu8 us-murs-low 151880000")
  JOBS+=("154585-$d.cu8 us-murs-high 154585000")
  JOBS+=("153000-$d.cu8 fw-153 153000000")
  JOBS+=("169400-$d.cu8 eu-169 169400000")
done
JOBS+=("151880-murs-low.cu8 us-murs-low 151880000")
JOBS+=("154585-murs-high.cu8 us-murs-high 154585000")
JOBS+=("153000-fwtable.cu8 fw-153 153000000")
JOBS+=("169400-maxgain.cu8 eu-169 169400000")
# Does another firmware modem profile see anything the ordinary one missed?
for phy in alternate diagnostic; do
  for d in 86007964 subghz915 adsb1090; do
    JOBS+=("hunt-151867500-$d.cu8 us-murs-low 151867500 $phy")
    JOBS+=("hunt-154585000-$d.cu8 us-murs-high 154585000 $phy")
  done
done
printf '%s\n' "${JOBS[@]}" | xargs -P 2 -I{} sh -c "$A {}"
echo "== sweep done $(date -Is)"
