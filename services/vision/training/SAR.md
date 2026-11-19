# Victim detector (`person-sar`): data, training, measurement

Decided by Yamen on 2026-11-15 (proposal «مقترح تدريب كشف الضحايا»): free tools only, a first training now, then
local operation that keeps learning from the images reaching the platform, the same way as fire and smoke.
Detections stay suggestions (FR-C-11): the screens say "possible person lying here", never "victim".

## Classes

| id | class | meaning | public data |
|---|---|---|---|
| 0 | `person` | standing, walking, sitting, mostly visible | NOMAD, HERIDAL, WiSARD, HIT-UAV, C2A |
| 1 | `person_lying` | lying on the ground: a possible casualty | NOMAD (Laying), C2A (lying pose) |
| 2 | `person_in_water` | swimming, floating, drowning | NOMAD water routine |
| 3 | `body_part` | 30 % or less of the person visible | NOMAD visibility 1-3 |

Not covered by any free public set, so left to the field exercises with the civil protection (written consent):
an occupant inside a vehicle, a hand or foot under rubble seen from the ground, Tunisian scenes. They come in
through `sar_datasets.py convert --key yolo` (a CVAT "YOLO 1.1" export) and the training centre.

## Data (free, permissive; paid and licence-less sets are excluded)

| key | dataset | licence | download |
|---|---|---|---|
| `nomad` | NOMAD (Bernal et al., WACV 2024) | CC BY 4.0 | Google Drive folder linked from github.com/ArtRuss/NOMAD (images, labels, annotations; not the videos) |
| `heridal` | HERIDAL, keras-retinanet version | CC BY 3.0 | zenodo.org/records/5662351 |
| `hit_uav` | HIT-UAV (Suo et al., Sci. Data 2023), thermal | CC0 1.0 | doi.org/10.5281/zenodo.7633134 |
| `c2a` | C2A (Nihal et al., 2024), composited | CC0 1.0 | Drive or Kaggle, linked from github.com/Ragib-Amin-Nihal/C2A |
| `wisard` | WiSARD (Broyles et al., IROS 2022), visual + thermal | MIT | sites.google.com/uw.edu/wisard (40.5 GB) |

SeaDronesSee, PDD and the Z5cc drowning clips publish no licence: they are used only if their authors grant one in
writing. The two `lonlonago` drowning sets are paid and carry no licence: not used.

The cloud workspace cannot reach these hosts; the GPU machine downloads them (outside the repository).

## Steps

```bash
# 1. What a source holds, then the conversion (one folder per dataset; test split by video/flight/actor)
python training/sar_datasets.py inventory --key nomad --src D:/E-HIMAYA-data/sar/nomad
python training/sar_datasets.py convert --key nomad --src D:/E-HIMAYA-data/sar/nomad --out work/sar

# 2. Phase 0: the current COCO person model on every test split (no training), then with 2 x 2 tiles
python eval/evaluate_sar.py --model /models/person/model.onnx --labels person \
    --dir work/sar/nomad/test --dir work/sar/heridal/test --dir work/sar/hit_uav/test --dir work/sar/wisard/test \
    --out eval/sar/v0-coco-person.json
python eval/evaluate_sar.py ... --tiles 2 --out eval/sar/v0-coco-person-tiles2.json

# 2b. Large frames as 1280-pixel tiles of the train split (v0.3): a person 30 to 90 m below the drone is 3 to 8 px
#     once a 5472 x 3078 frame is shrunk to 640. The tiles then replace that split's folder in the --yolo list.
#     --relabel 3:0 folds body_part into person (too few examples to learn) while the four outputs keep their order.
python training/tile_dataset.py --src work/sar/nomad/train --out work/tiles/nomad/train \
    --size 1280 --overlap 0.2 --negatives 0.02 --relabel 3:0 --workers 8

# 3. Training (GPU), from the COCO weights
PYTHONPATH=<YOLOX checkout> python training/train.py --classes person,person_lying,person_in_water,body_part \
    --yolo work/sar/nomad/train:person,person_lying,person_in_water,body_part \
    --yolo work/sar/heridal/train:person,person_lying,person_in_water,body_part \
    --yolo work/sar/c2a/train:person,person_lying,person_in_water,body_part \
    --yolo work/sar/wisard/train:person,person_lying,person_in_water,body_part \
    --weights yolox_tiny.pth --size 640 --zoom 0.5 --repeat person_in_water:3 --repeat body_part:2 \
    --mixup 0.3 --val-fraction 0.1 --val-metric box --epochs 40 --batch 32 --device cuda --out work/sar-run
PYTHONPATH=<YOLOX checkout> python training/export_onnx.py --checkpoint work/sar-run/best.pth --out person-sar.onnx

# The best epoch is picked on box AP50 (--val-metric box): nearly every drone image holds somebody, so the
# image-level score used for fire and smoke is 1 from the first epoch and ranks nothing.

# 4. Same measurement as phase 0, on the same test splits
python eval/evaluate_sar.py --model person-sar.onnx --labels person,person_lying,person_in_water,body_part \
    --size 640 --dir ... --out eval/sar/v1.json
```

Thermal (HIT-UAV, WiSARD thermal) is a separate model, `person-thermal`, trained the same way on the thermal folders
only: one grey channel has a different distribution, and the stream says which camera it is.

## Acceptance (proposal, §evaluation)

A version is proposed to the committee only if, on the fixed test splits: it beats the COCO person model on every
scenario (any-person AP50 and recall at 0.45), its false boxes on images without anybody do not grow, and a 720p frame
stays under 150 ms on the service CPU. C2A is synthetic and never counts in the test figures.

## Measured so far (2026-11-16; shakedown runs, none is a release)

"Any person" AP50 / recall at 0.45, CPU 2 threads, whole frame and 2 x 2 tiles. Test sides: HERIDAL test (101
images), NOMAD actors 003, 006, 009 (1,335 images, 20 of the 100 actors downloaded), and a sample of every WiSARD
flight (1,498 visible and 1,494 thermal images), which no model has seen in training.

| Test | Model | Whole frame | 2 x 2 tiles |
| --- | --- | --- | --- |
| HERIDAL | COCO person | 0.009 / 0.00 | 0.075 / 0.03 |
| | rgb v0.1 (HERIDAL + C2A) | 0.350 / 0.22 | 0.488 / 0.47 |
| | rgb v0.2 (+ NOMAD, 4 classes) | 0.424 / 0.34 | 0.512 / 0.51 |
| | rgb v0.3 (1280 px tiles, body_part → person) | 0.306 / 0.19 | 0.543 / 0.52 |
| NOMAD | COCO person | 0.021 / 0.02 | 0.052 / 0.05 |
| | rgb v0.1 | 0.019 / 0.02 | 0.048 / 0.06 |
| | rgb v0.2 | 0.056 / 0.04 | 0.088 / 0.07 |
| | rgb v0.3 | 0.052 / 0.04 | 0.097 / 0.09 |
| WiSARD visible | COCO person | 0.162 / 0.11 | 0.243 / 0.20 |
| | rgb v0.1 | 0.345 / 0.34 | 0.378 / 0.48 |
| | rgb v0.2 | 0.315 / 0.31 | 0.333 / 0.43 |
| | rgb v0.3 | 0.366 / 0.34 | 0.383 / 0.47 |
| WiSARD thermal | COCO person | 0.148 / 0.09 | 0.195 / 0.16 |
| | thermal v0.1 (HIT-UAV) | 0.131 / 0.21 | 0.113 / 0.25 |

What the figures say:

- v0.3 is the best model on tiles, the mode meant for 4K drone frames, and falls back on whole HERIDAL frames: it
  learned people at tile scale. False boxes per empty image rise with tiles (WiSARD: 0.43 against 0.32 for v0.2 and
  0.02 for COCO), so no version meets the acceptance rule below yet.
- NOMAD stays under 0.1 for every model: above 30 m the people are hidden under trees or lying (v0.3 recall on tiles:
  0.21 up to 30 m, 0.02 from 31 to 60 m). `person_lying` is weak (AP50 0.02), `body_part` was not learned in v0.2
  (AP50 0.0) and `person_in_water` has no training image yet (the water actors are not among the 20 downloaded).
- Thermal v0.1 does not generalise: 0.91 AP50 on HIT-UAV test (same flights as its training), but on WiSARD it is
  no better than COCO and raises 0.60 false boxes per empty image against 0.02.
- The hashed group split leaves a single visible flight on WiSARD's test side: pin the test flights by hand before
  training on WiSARD.

## Measured on 2026-11-17 and 18 (v0.4 to v0.6, thermal v0.2; none is a release)

Test sides fixed by hand from v0.4 on: HERIDAL test, NOMAD actors 003, 006, 009 (then 038 water and 039, then 063
and 069, pinned with `--test-groups` or left out of training), and three whole WiSARD visible flights
(200321-Baker-Phantom, 210417-MtErie-Enterprise, 210812-Hannegan-Enterprise, the last one without anybody). The
WiSARD figures therefore differ from the sample used in the table above. "Any person" AP50 / recall at 0.45.

| Test | Model | Whole frame | 2 x 2 tiles |
| --- | --- | --- | --- |
| HERIDAL | rgb v0.4 (+ WiSARD tiles, 42,014 images) | 0.279 / 0.16 | 0.559 / 0.55 |
| | rgb v0.5 (+ NOMAD 031-040, 051-060; 53,768) | 0.256 / 0.18 | 0.570 / 0.55 |
| | rgb v0.6 (+ NOMAD 041-050, 061-070; about 72,000) | 0.257 / 0.16 | 0.555 / 0.52 |
| NOMAD 003, 006, 009 | COCO person | 0.021 / 0.02 | 0.052 / 0.05 |
| | rgb v0.4 | 0.052 / 0.04 | 0.098 / 0.10 |
| | rgb v0.5 | 0.062 / 0.05 | 0.121 / 0.12 |
| | rgb v0.6 | 0.064 / 0.06 | 0.129 / 0.12 |
| NOMAD 038 (water), 039 | rgb v0.5 | 0.269 / 0.19 | 0.466 / 0.37 |
| | rgb v0.6 | 0.255 / 0.18 | 0.438 / 0.37 |
| NOMAD 063, 069 | rgb v0.5 | 0.075 / 0.04 | 0.231 / 0.19 |
| | rgb v0.6 | 0.093 / 0.07 | 0.250 / 0.18 |
| WiSARD, 3 test flights | COCO person | 0.085 / 0.06 | 0.104 / 0.10 |
| | rgb v0.2 | 0.163 / 0.21 | 0.183 / 0.29 |
| | rgb v0.3 | 0.206 / 0.22 | 0.193 / 0.30 |
| | rgb v0.4 | 0.223 / 0.31 | 0.182 / 0.34 |
| | rgb v0.5 | 0.140 / 0.13 | 0.190 / 0.29 |
| | rgb v0.6 | 0.103 / 0.13 | 0.168 / 0.32 |

Operating points on the WiSARD test flights, 2 x 2 tiles (recall / false boxes per image without anybody):

| Model | 0.45 | 0.6 | 0.7 |
| --- | --- | --- | --- |
| COCO person | 0.099 / 0.003 | – / 0 | – |
| rgb v0.2 | 0.291 / 0.57 | 0.230 / 0.048 | – |
| rgb v0.5 | 0.295 / 1.11 | 0.260 / 0.57 | 0.217 / 0.031 |

Thermal, whole frame (one model per camera type):

| Test | COCO person | thermal v0.1 (HIT-UAV) | thermal v0.2 (+ 7 WiSARD thermal flights) |
| --- | --- | --- | --- |
| HIT-UAV test | 0.016 / 0.00 | 0.912 / 0.89 | 0.918 / 0.90 |
| WiSARD thermal, MtErie (unseen flight) | 0.093 / 0.07 | 0.015 / 0.05 | 0.498 / 0.60 |

What the figures say:

- `person_in_water` is learned once water actors are in training: on actor 038, never seen, AP50 0.659 and recall
  0.61 with tiles for v0.5 (0.669 / 0.59 for v0.6). By altitude, any person on 038 and 039: 0.59 up to 30 m, 0.41
  from 31 to 60 m, 0.13 above. `person_lying` stays weak (0.205, then 0.246 for v0.6).
- v0.6 had the higher validation score (0.401 against 0.365) and is not better on the test sides: eighteen more
  NOMAD actors bring about two points on NOMAD and lose two to three elsewhere. Validation ranks epochs, the fixed
  test sides rank versions.
- More NOMAD lowers the whole-frame WiSARD score (0.223 for v0.4, 0.140 for v0.5): tile-trained models are meant for
  tiled inference.
- The candidate is v0.5 final with 2 x 2 tiles and threshold 0.7: 0.031 false boxes per empty WiSARD image, recall
  0.217 there, 0.365 on HERIDAL, 0.071 on NOMAD and 0.138 on 038 and 039. It still raises more false boxes than the
  COCO model, so the acceptance rule is not met.
- Thermal v0.2 generalises to an unseen WiSARD flight, and raises 0.89 false boxes per image on the empty Hannegan
  flight at 0.45 (0.61 at 0.7, COCO 0): hot ground. Empty thermal flights belong in the next training.

Recipe from v0.4 on: 1280-pixel tiles of every large-frame set, NOMAD training actors one frame in two with their
empty "TN" frames, WiSARD one frame in three, empty tiles about 14 % of the list, `--zoom 0.6`, 30 epochs.

## Measured on 2026-11-18 (v0.6 operating points, thermal v0.3; none is a release)

Operating points of the two RGB candidates, 2 x 2 tiles, threshold 0.7 (recall / false boxes per image without
anybody; HERIDAL test has no empty image):

| Test | rgb v0.5 final | rgb v0.6 final |
| --- | --- | --- |
| HERIDAL | 0.365 | 0.341 |
| NOMAD 003, 006, 009 | 0.071 / 0.02 | 0.081 / 0 |
| NOMAD 038 (water), 039 | 0.138 / 0 | 0.120 / 0 |
| NOMAD 063, 069 | – | 0.071 / 0 |
| WiSARD, 3 test flights | 0.217 / 0.031 | 0.220 / 0.018 |

At 0.6 both raise about 0.5 false boxes per empty WiSARD image, so 0.7 stays the proposed threshold.

Thermal v0.3, whole frame, final weights (AP50):

| Test | thermal v0.2 | thermal v0.3 |
| --- | --- | --- |
| HIT-UAV test | 0.918 | 0.915 |
| WiSARD thermal, MtErie (unseen flight) | 0.498 | 0.513 |

False boxes per image of the empty WiSARD thermal flight (recall on the flight with people in brackets):

| Threshold | thermal v0.2 | thermal v0.3 |
| --- | --- | --- |
| 0.45 | 0.89 (0.60) | 0.66 (0.55) |
| 0.6 | 0.77 (0.56) | 0.55 (0.51) |
| 0.7 | 0.61 (0.50) | 0.43 (0.46) |

On HIT-UAV at 0.7: v0.3 raises 0.027 false boxes per empty image with recall 0.70 (v0.2: 0.058 and 0.74).

What the figures say:

- v0.5 final and v0.6 final are both kept as RGB candidates for the committee. v0.6 raises fewer false boxes at 0.7
  and finds slightly more on NOMAD; v0.5 finds more on HERIDAL and on the water actors. Neither meets the acceptance
  rule on every test side.
- Thermal v0.3 final replaces v0.2 as the thermal candidate: about a quarter to a third fewer false boxes on empty
  hot ground for four to five points of recall. Its "best" checkpoint (epoch 2 by validation) is weak, 0.738 on
  HIT-UAV and 0.383 on MtErie: the small thermal validation set is noisy, so the final weights are the ones
  measured and proposed.
- 0.43 false boxes per empty thermal image at 0.7 is still far from the COCO model (0): thermal detection is an
  operator aid only. Hard negatives from empty hot ground are the next step if a further version is trained.

The prepared data, models, measurements and step-by-step guides of these runs are kept outside the repository, in
the owner's training package (`Victim_Detection_kit`, `Fire_Smoke_kit`, entry point `START-HERE-training.md`).

## In the platform

The four labels are known end to end: the vision service (`app/models.py` `PERSON_LABELS`, one box per person
across the family), the API (`streams/domain.py`, migration 0114; the persons of a frame are the boxes of the whole
family), and the dashboard (names worded as possibilities, one line style per kind next to the name). They never
raise an alert. Installing a version: see "Victim detector" in the service README.

## The loop (training centre)

The training centre has a `victims` task next to `fire_smoke` (launched or scheduled from the same screen; its image
set holds the boxes of the person family only, `GET /learning/datasets/victims`).
`training/from_manifest.py` is the GPU trainer of the training centre (`docs/learning.md`): it downloads the job's
image manifest, writes confirmed images three times, trains from the current weights plus the reference sets, exports,
measures on the fixed test splits and posts the figures to the job. Installing a version stays with the
administrator after the committee's decision.
