# A1 native input acquisition — common pipeline

## Implemented boundary

The explicit `config/dante_workflow_a1_inputs_v1.json` profile uses the same
common CLI, controller, execution ledger and scientific-worker connection.
It is not a replacement pipeline or an O4b/default profile promotion.

Its two stages are `INPUT_CATALOG` and `INPUT_ACQUIRE`. The first discovers
only the full padded contexts of the fixed approved A1 reference identities;
the second downloads original native frames and admits their complete finite
native contexts. Neither stage applies preprocessing, the veto, DINO, index
fitting, scoring, thresholds or statistical validation.

Parameters/members/release derive from the approved A1 method; historical
ledger supplies membership/order only, never old4k arrays or output hashes.
Public DATA means availability, not physical data-quality certification.
No additional injection/CW/DQ population restriction is introduced.

## Transport and admission

Public dataset, links and DATA snapshots are selected with the unchanged
tested metadata helper. Official MD5 checksums and all-frame HEAD lengths
are retained. HEAD requests are network-only (eight at most), not concurrent
scientific processing. Positive complete lengths and full-population space
plus ten GiB operational headroom are required before any strain GET.
Disk headroom is an operational guard, not a scientific acceptance margin.

Original full frames remain in a new isolated archive directory under the
supplied raw root. The working context arrays remain on Linux ext4. Each raw
file must match the official MD5 and observed full length; a new SHA-256 and
released native GWOSC channel are recorded. `GWOSCmeta` names the released
GWF channel; it is not the original `GDS-CALIB_STRAIN_CLEAN_AR` channel name.
Release provenance comes from the approved release/official file checksums.

Complete half-open native contexts use the unchanged
`calibration_recovery.samples_from_frames`: detector, duration, float64,
native grid, sample count and finite selected samples. No resampling. The
read-only admission verifier freshly rehashes originals and re-reads native
slices, requires exact retained-array equality and complete ordered receipts.
This is a raw-content transport gate, not a new scientific preprocessing
algorithm or a verified-reference result. No automatic retry/resume, partial
deletion or old directory overwrite. Failure/interruption evidence remains.

Source/method/ledger changes refuse execution; scientific parent checks repeat
before completion. The catalogue verifier reconstructs the selected inventory
from retained metadata without a second public query or strain read.

## Observed tests

- First raw fixture suite: 27 passed/one message-expectation failure, 8.36s,
  OS1; malformed input was already refused. Expectation corrected.
- Raw plus approved-method fixtures: 58 passed, 11 upstream warnings, 18.08s,
  observed OS0. Input implementation freeze `7c73029`.
- First integration: 95 passed/three failures, 83.01s, OS1. Two fixtures
  assumed different existing CLI APIs; corrected. Malformed direct profile
  refusal was made explicit in the adapter before graph traversal.
- Final full scoped input/method/adapter/legacy-adapter/schema-v2/common-CLI
  suite: **156 passed**, 11 upstream warnings, 103.80s, observed OS0.
  Ruff lint and format check passed on all six changed Python files.
  Common profile/source freeze `eadd36e`.

All raw/admission test data are synthetic temporary fixtures. Fake controller
execution establishes routing, not actual raw admission or scientific E2E.
The installed distribution must be rebuilt to obtain this new adapter;
historical installed-worker qualification is not evidence for its new bytes.

## Real execution paths

Observed catalogue execution after `eadd36e`: common CLI OS0;
run OS0 and read-only verifier OS0 in the durable verified-stage receipt.
`PASS_VERIFIED_A1_INPUT_CATALOG_ONLY`: 1,196 frames, 1,294 identities.
Plan SHA `4173350d8f18a0cb0fb3cfef102304886a9983b6b5ee00eb0d465fdb609293de`.
Run key `d38cdf76eb144a3ca5c7c892f2a6734763edd59878d1dc4edc9e2e6076a5fb12`.
Both stage stderr files empty. This is metadata proof, not admitted strain.

**Catalogue-time resource checkpoint (resolved below):** actual summed HEAD lengths are 587,940,205,131B;
E free515,638,018,048B. Deficit72,302,187,083B, or83,039,605,323B including
ten-GiB operational headroom. That checkpoint required about85GB more on E or
another archive destination with about600GB free. Native context working
allocation6,789,586,944B remains Linux ext4. Its logical free space is not
additional physical disk capacity: the Windows backing C drive was separately
checked (about292GiB free), enough for this working allocation, not all raw.

**2026-10-08 storage resolution:** after technical cleanup, the author explicitly
authorized deletion of the named726 O3a raw HDF5 files in E:/o3a/H1 and
E:/o3a/L1 (365H1+361L1). Observed recovery91,022,082,048B; final checked E free
607,305,990,144B, exceeding this A1 raw budget plus10GiB headroom by
8,628,366,773B. All13 retained O3a manifest/run files passed SHA256 comparison;
results and other inputs remain. Deleted O3a raw paths need reacquisition and
verification before any future replay. Exact deletion inventory/receipt:
E:/dante_cache/storage_cleanup_20261008/o3a_raw_deletion/deletion.result.json.
This resolves observed storage only; recheck capacity before acquisition.

`INPUT_ACQUIRE` is PENDING. The raw directory and context directory do not
exist. No strain GET, preprocessing, model/index/scientific verifier launched;
catalogue/controller processes have exited. No A1 archive deletion or relocation.
Sequential frame eviction / keeping only selected contexts would change the
retained-input verification boundary and is NOT silently implemented here.

On WSL Ubuntu, the approved full science environment is
`/home/atafe/miniconda/envs/dante_env/bin/python`.

New working cache:
`/home/atafe/dante_bench/a1_inputs_20261008/profile_v1`.
Execution ledger:
`/home/atafe/dante_bench/a1_inputs_20261008/workflow`.
Archive root (no raw yet):
`E:/dante_cache/dante_workflow/a1_inputs_20261008/raw`.
Durable common-CLI stdout/stderr:
`E:/dante_cache/dante_workflow/a1_inputs_20261008/catalogue.*.log`.

The common command explicitly selects this config and `--through-stage
INPUT_CATALOG`; it never launches acquisition as a side effect. A capacity
block does not invalidate the catalogue, but does prevent any raw acquisition.

After a documentation-only commit changes the administrative Git run identity,
reuse this catalogue only through the existing common CLI `adopt-verified
--through-stage INPUT_CATALOG`, which reruns its read-only verifier. Never
rerun catalogue creation into an existing directory or infer admission from
the retained metadata. Acquisition still needs space and its actual verifier.

## Official sources

GWOSC describes the public links/timeline queries and bulk-release download
format in [its official tutorial](https://gwosc.org/tutorial_get_data2/).
Dataset metadata, frame URLs and official checksums used here are the actual
O4a_16KHZ_R1 endpoints retained in the catalogue, not size estimates taken
from an older-run tutorial. The observed local GWpy4.0.1 HDF5 reader confirms
that `strain/GWOSCmeta` supplies the released channel name.
