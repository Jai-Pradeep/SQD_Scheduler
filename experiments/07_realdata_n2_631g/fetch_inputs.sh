#!/usr/bin/env bash
# Download the pinned public inputs (jrm874/sqd_data_repository @ 865bd762, CC-BY-4.0 via Zenodo
# 10.5281/zenodo.15324153) into downloads/ and verify their git blob hashes. Run from this folder.
set -euo pipefail
C=865bd762d3f96ee79bb362eb3dd46951b48b426e
B=https://raw.githubusercontent.com/jrm874/sqd_data_repository/$C
mkdir -p downloads
fetch() { curl -sfL -o "downloads/$2" "$1"; }
fetch "https://github.com/jrm874/sqd_data_repository/raw/$C/experiments/N2_6-31G/experiment_data.zip" experiment_data_N2_6-31G.zip
fetch "$B/integrals/N2_6-31G/R_16_1.00_fcidump.txt" R_16_1.00_fcidump.txt
fetch "$B/experiments/N2_6-31G/sqd_hardware_energetics/sqd_energies_d-4M.txt" sqd_energies_d-4M.txt
fetch "$B/classical_reference_energies/N2_6-31G/energies_n2_6-31g.txt" energies_n2_6-31g.txt
fetch "$B/numerics/N2_6-31G_noiseless_LUCJ/energies.txt" noiseless_LUCJ_energies.txt
while read -r sha f; do
  got=$(git hash-object "downloads/$f"); [ "$got" = "$sha" ] && echo "ok  $f" || { echo "HASH MISMATCH $f ($got)"; exit 1; }
done <<HASHES
5c0dca2035ed19929ba5978e826587dd43c8ce6f experiment_data_N2_6-31G.zip
22e6a993a25e21361a2a9696be035aecca5188b6 R_16_1.00_fcidump.txt
8aa13807976a0db0addab2e791ee84a413e42616 sqd_energies_d-4M.txt
9e37a87c1b264e5142109edbe43daabcd0bc785a energies_n2_6-31g.txt
9970d452f9465b64d9fcf2ef6d647db32a89c50d noiseless_LUCJ_energies.txt
HASHES
