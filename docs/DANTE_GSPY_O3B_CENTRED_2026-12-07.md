# Centred multiscale arm on Gravity Spy O3b glitches (2026-12-07)

Contract `config/dante_gspy_o3b_centred_v1.json`; protocol, report and data in `scripts/diagnostics/gspy_o3b_centred/`. Frozen
before any strain of the O3b reserve half was read; approved by the author (PR #25); analysis code identical to the frozen commit.

- 7,351 windows, five endpoints each, 0 errors; frozen O4a references, nothing fitted on O3b.
- Validity: `Extremely_Loud` recall 1.00 for every method, both detectors.
- **Confirmatory hypothesis (Whistle, A1 above all three energy joint statistics): not confirmed.** L1: A1 equal to peak energy
  in all four SNR cells (largest difference 0.63 against 0.52 at SNR 7.5-10, Holm p 0.10), above top-k and mean energy. H1: peak
  better at matched rate (0.57 against 0.40 at SNR 7.5-10), equal at the point threshold.
- Descriptive: centred Blip, Tomte, Koi_Fish at ceiling above SNR 10-15 for every method; H1 scattering far better with energy.
- Consequence: no real-data evidence that the DANTE scores add detection sensitivity over peak energy on catalogued glitches.
