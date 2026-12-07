# Centred multiscale arm on Gravity Spy O3b glitches: results

Run 2026-12-07 under the frozen contract `config/dante_gspy_o3b_centred_v1.json` and `PROTOCOL.md` (commit 53eacfb, approved by the
author by merging PR #25). Analysis code identical to the frozen commit. Numbers: `summary.json`.

## Gates
- Lists: hashes equal. 7,351 of 7,351 windows scored, 0 errors, 0 non-finite exclusions.
- Chain on O4a (before the freeze): 24/24 windows of the A1 joint null reproduced, largest score difference 4.8e-07.
- Cross-machine: 110 windows on both machines, all five image hashes equal for 110, largest native-score difference 6.9e-07,
  energy statistics identical. The PC used `JOB_SIZE=1` and `DRAIN_ON_BUDGET` (commit a1bbfc0, after the freeze, execution only), the cloud the
  defaults: equal outputs.

## D0. Validity
`Extremely_Loud|100+`: recall 1.00 [1.00, 1.00] for A1 and for the three energy joint statistics, H1 and L1 (60 windows each).

## D1. Rate check on 750 held-out quiet windows per detector
- H1: native 11/750 (Holm p 0.273), peak 7/750 (Holm p 0.623), topk 12/750 (Holm p 0.235), mean 17/750 (Holm p 0.00739). **Failed for mean energy**: by the protocol H1 is read first at matched rate.
- L1: native 9/750 (Holm p 1), peak 5/750 (Holm p 1), topk 7/750 (Holm p 1), mean 8/750 (Holm p 1). Passed: L1 is read at the point threshold.
The joint statistic is a rank statistic, so the point threshold is the same for all methods (2.574 = -log10(4/1500)).

## D2. Confirmatory: Whistle
**The hypothesis is not confirmed.** In L1 the combined label is `NOT_SHOWN` and not stable; in H1 it is
`ENERGY_AT_LEAST_AS_GOOD` at matched rate and `NOT_SHOWN` at the point threshold.

### L1, point threshold (reported first)
| class | SNR | n | A1 | peak | top-k | mean | A1 only | energy only | A1 vs peak (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|---|
| Whistle | 7.5-10 | 150 | 0.63 [0.54, 0.71] | 0.52 [0.42, 0.61] | 0.17 [0.11, 0.23] | 0.20 [0.14, 0.26] | 0.14 | 0.10 | 28/12, 0.0995 |
| Whistle | 10-15 | 150 | 0.70 [0.58, 0.80] | 0.69 [0.57, 0.79] | 0.55 [0.43, 0.66] | 0.55 [0.43, 0.65] | 0.01 | 0.01 | 3/1, 1 |
| Whistle | 15-30 | 150 | 0.54 [0.40, 0.67] | 0.53 [0.40, 0.66] | 0.48 [0.34, 0.62] | 0.45 [0.31, 0.58] | 0.03 | 0.03 | 5/4, 1 |
| Whistle | 30-100 | 136 | 0.82 [0.70, 0.91] | 0.82 [0.70, 0.90] | 0.79 [0.66, 0.89] | 0.79 [0.66, 0.89] | 0.01 | 0.01 | 1/1, 1 |

### H1, matched rate (reported first)
| class | SNR | n | A1 | peak | top-k | mean | A1 only | energy only | A1 vs peak (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|---|
| Whistle | 7.5-10 | 150 | 0.40 [0.32, 0.47] | 0.57 [0.49, 0.66] | 0.03 [0.01, 0.06] | 0.06 [0.03, 0.10] | 0.10 | 0.29 | 15/41, 0.00411 |
| Whistle | 10-15 | 75 | 0.57 [0.45, 0.69] | 0.68 [0.57, 0.79] | 0.28 [0.18, 0.39] | 0.36 [0.25, 0.48] | 0.04 | 0.16 | 4/12, 0.384 |

### H1, point threshold (second reading)
| class | SNR | n | A1 | peak | top-k | mean | A1 only | energy only | A1 vs peak (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|---|
| Whistle | 7.5-10 | 150 | 0.53 [0.45, 0.61] | 0.57 [0.49, 0.66] | 0.05 [0.01, 0.08] | 0.07 [0.03, 0.12] | 0.15 | 0.21 | 22/29, 1 |
| Whistle | 10-15 | 75 | 0.69 [0.58, 0.80] | 0.68 [0.57, 0.79] | 0.36 [0.25, 0.48] | 0.41 [0.30, 0.53] | 0.08 | 0.08 | 7/6, 1 |

Reading:
- A1 against **peak** energy: no significant difference in any L1 cell (largest: 7.5-10, 28 against 12 discordant windows, Holm p
  0.10; at matched rate 20 against 19). In H1 peak energy is better at 7.5-10 at matched rate (15 against 41, Holm p 0.004) and
  equal at the point threshold (22 against 29).
- A1 against **top-k and mean** energy: A1 better in both detectors, in every cell below SNR 30 (L1 7.5-10: 70 against 1 and 67
  against 3; H1 7.5-10: 74 against 2 and 71 against 3 at the point threshold).
- L1 recall is not monotonic in SNR (0.70 at 10-15, 0.54 at 15-30, for A1 and peak alike). Not explained here.
- Endpoint with the largest surprise among the Whistles recovered by A1 (point threshold). L1 7.5-10: primary_32: 3, 0.5: 17, 1: 12, 2: 18, 4: 44.
  L1 30-100: primary_32: 12, 0.5: 98, 1: 0, 2: 0, 4: 1. H1 7.5-10: primary_32: 0, 0.5: 15, 1: 47, 2: 10, 4: 7.

## D3. Descriptive classes (not confirmatory; Holm inside the descriptive family)
### H1, matched rate
| class | SNR | n | A1 | peak | top-k | mean | A1 only | energy only | A1 vs peak (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|---|
| Blip | 7.5-10 | 60 | 0.52 [0.40, 0.65] | 1.00 [1.00, 1.00] | 0.27 [0.16, 0.39] | 0.32 [0.20, 0.44] | 0.00 | 0.48 | 0/29, 1.08e-07 |
| Blip | 10-15 | 60 | 0.95 [0.89, 1.00] | 1.00 [1.00, 1.00] | 0.85 [0.76, 0.93] | 0.90 [0.82, 0.97] | 0.00 | 0.05 | 0/3, 1 |
| Blip | 15-30 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Blip | 30-100 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Tomte | 15-30 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Tomte | 30-100 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Koi_Fish | 30-100 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Koi_Fish | 100+ | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Scattered_Light | 7.5-10 | 60 | 0.02 [0.00, 0.05] | 0.70 [0.58, 0.81] | 0.55 [0.42, 0.68] | 0.53 [0.40, 0.66] | 0.00 | 0.80 | 0/41, 2.73e-11 |
| Scattered_Light | 10-15 | 60 | 0.18 [0.08, 0.29] | 1.00 [1.00, 1.00] | 0.95 [0.89, 1.00] | 0.92 [0.84, 0.98] | 0.00 | 0.82 | 0/49, 1.14e-13 |
| Scattered_Light | 15-30 | 60 | 0.73 [0.62, 0.84] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.27 | 0/16, 0.000793 |
| Scattered_Light | 30-100 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Fast_Scattering | 7.5-10 | 60 | 0.12 [0.05, 0.20] | 0.67 [0.55, 0.78] | 0.62 [0.49, 0.73] | 0.60 [0.48, 0.71] | 0.03 | 0.68 | 2/35, 2.87e-07 |
| Fast_Scattering | 10-15 | 60 | 0.18 [0.10, 0.29] | 0.98 [0.95, 1.00] | 0.97 [0.91, 1.00] | 0.98 [0.95, 1.00] | 0.00 | 0.80 | 0/48, 2.2e-13 |

| class | role | vs peak | vs top-k | vs mean | combined | stable |
|---|---|---|---|---|---|---|
| Whistle | confirmatory | BASELINE_DOMINATES | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY | ENERGY_AT_LEAST_AS_GOOD | n/a |
| Extremely_Loud | validity | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | n/a |
| Blip | descriptive | BASELINE_DOMINATES | DANTE_ADDS_SENSITIVITY | NOT_RESOLVED | ENERGY_AT_LEAST_AS_GOOD | n/a |
| Tomte | descriptive | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | n/a |
| Koi_Fish | descriptive | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | n/a |
| Scattered_Light | descriptive | BASELINE_DOMINATES | BASELINE_DOMINATES | BASELINE_DOMINATES | ENERGY_AT_LEAST_AS_GOOD | n/a |
| Fast_Scattering | descriptive | BASELINE_DOMINATES | BASELINE_DOMINATES | BASELINE_DOMINATES | ENERGY_AT_LEAST_AS_GOOD | n/a |

### L1, point threshold
| class | SNR | n | A1 | peak | top-k | mean | A1 only | energy only | A1 vs peak (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|---|
| Blip | 7.5-10 | 60 | 0.77 [0.66, 0.87] | 0.78 [0.67, 0.88] | 0.28 [0.17, 0.40] | 0.22 [0.12, 0.32] | 0.10 | 0.15 | 8/9, 1 |
| Blip | 10-15 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.90 [0.82, 0.97] | 0.85 [0.76, 0.93] | 0.00 | 0.00 | 0/0, 1 |
| Blip | 15-30 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Blip | 30-100 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Tomte | 7.5-10 | 60 | 0.98 [0.95, 1.00] | 0.83 [0.74, 0.92] | 0.97 [0.92, 1.00] | 0.98 [0.95, 1.00] | 0.02 | 0.02 | 10/1, 0.305 |
| Tomte | 10-15 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Tomte | 15-30 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Tomte | 30-100 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Koi_Fish | 30-100 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Koi_Fish | 100+ | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Scattered_Light | 7.5-10 | 60 | 0.18 [0.09, 0.29] | 0.08 [0.02, 0.16] | 0.40 [0.28, 0.52] | 0.40 [0.27, 0.53] | 0.07 | 0.32 | 10/4, 1 |
| Scattered_Light | 10-15 | 60 | 0.52 [0.40, 0.64] | 0.47 [0.34, 0.59] | 0.72 [0.60, 0.83] | 0.68 [0.57, 0.79] | 0.07 | 0.28 | 10/7, 1 |
| Scattered_Light | 15-30 | 60 | 0.82 [0.71, 0.91] | 0.78 [0.67, 0.88] | 0.82 [0.71, 0.90] | 0.82 [0.71, 0.90] | 0.03 | 0.08 | 5/3, 1 |
| Scattered_Light | 30-100 | 60 | 0.98 [0.95, 1.00] | 0.98 [0.95, 1.00] | 0.97 [0.91, 1.00] | 0.98 [0.95, 1.00] | 0.00 | 0.02 | 0/0, 1 |
| Scattered_Light | 100+ | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |
| Fast_Scattering | 7.5-10 | 60 | 0.48 [0.36, 0.61] | 0.68 [0.56, 0.80] | 0.73 [0.61, 0.84] | 0.75 [0.63, 0.85] | 0.00 | 0.33 | 2/14, 0.113 |
| Fast_Scattering | 10-15 | 60 | 0.78 [0.69, 0.88] | 0.87 [0.77, 0.95] | 0.88 [0.80, 0.96] | 0.90 [0.82, 0.97] | 0.03 | 0.17 | 4/9, 1 |
| Fast_Scattering | 15-30 | 60 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 | 0/0, 1 |

| class | role | vs peak | vs top-k | vs mean | combined | stable |
|---|---|---|---|---|---|---|
| Whistle | confirmatory | NOT_RESOLVED | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY | NOT_SHOWN | no |
| Extremely_Loud | validity | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | yes |
| Blip | descriptive | NOT_RESOLVED | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY | NOT_SHOWN | no |
| Tomte | descriptive | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | yes |
| Koi_Fish | descriptive | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | yes |
| Scattered_Light | descriptive | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | no |
| Fast_Scattering | descriptive | NOT_RESOLVED | BASELINE_DOMINATES | BASELINE_DOMINATES | ENERGY_AT_LEAST_AS_GOOD | no |

With the glitch centred, Blip, Tomte and Koi_Fish above SNR 10-15 are recovered by every method (ceiling). Below that, peak energy
is better than A1 for H1 Blip 7.5-10 (1.00 against 0.52) and equal in L1 (0.78 against 0.77). For Scattered_Light and
Fast_Scattering in H1 every energy statistic is far above A1 at low SNR (Scattered_Light 10-15: 1.00, 0.95, 0.92 against 0.18).

## Predictions written before the data
1. Extremely_Loud above 0.9 for A1, peak, top-k: **confirmed**.
2. Whistle L1, A1 above all three energy statistics in at least one cell: **not confirmed** (above top-k and mean, not above peak).
3. Blip, Tomte, Koi_Fish: peak at least as good as A1: **confirmed with one nominal exception** (mostly at ceiling; peak better for
   H1 Blip 7.5-10; in L1 Tomte 7.5-10 A1 is nominally higher, 0.98 against 0.83, not significant after Holm).
4. Recovered Whistles driven by the 1-4 s crops: **partly**. H1: 1 s crop. L1: 4 s crop at SNR 7.5-10, 0.5 s crop above SNR 15.

## Execution notes
PC 4,462 windows, cloud 2,889 (a second cloud share of 468 windows was taken from the end of the PC list during the run). No
window scored twice except the 110 of the cross-machine check. One PC call was lost to a disconnection and one started and
stopped without output; both were resumed, no error rows.

## What this shows
- On real Whistles at the centre of the window the A1 joint statistic is as sensitive as the peak-energy joint statistic in L1 and
  not more; in H1 it is equal or worse depending on the threshold reading. It is clearly more sensitive than the two integrated
  energy statistics. The pre-registered hypothesis required all three: not met.
- With the injection study, arm A2 and the 32 s control, no real-data evidence remains that the DANTE scores add detection
  sensitivity over the peak of the Q-transform energy on catalogued glitches. For scattering in H1 they are markedly worse.
- Limits as in the protocol: Omicron selection favours peak energy; thresholds rest on 15 calibration windows above the 99th
  percentile; H1 matched-rate thresholds rest on 750 held-out windows.
