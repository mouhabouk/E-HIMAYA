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

Research versions, trained on one NVIDIA GPU from the COCO `yolox_tiny.pth`; none is installed in the service. Same
code and fixed test sides as above (`eval/evaluate_sar.py`, CPU onnxruntime, 2 threads). "False / empty" is the
number of false boxes per test image without anybody (HERIDAL test has none).

**RGB v0.6 final** (ONNX sha256 `f479159d…17cb9a`), candidate together with **v0.5 final** (sha256
`277390df…dc73d85`). Recipe: 1280-pixel tiles (overlap 0.2, `body_part` relabelled `person`) of NOMAD (actors
outside the test groups), HERIDAL, 11 WiSARD visible training flights plus empty WiSARD tiles, and C2A (train only):

    python training/train.py --classes person,person_lying,person_in_water,body_part --yolo <tiles>:<classes> ... \
        --weights yolox_tiny.pth --size 640 --zoom 0.6 --mixup 0.3 --repeat person_in_water:3 --repeat body_part:2 \
        --val-fraction 0.1 --val-metric box --epochs 30 --batch 32 --device cuda --workers 16

2 x 2 tiles, "any person" recall / precision / false per empty image:

| Test | 0.45 | 0.5 | 0.6 | 0.7 | v0.5 final at 0.7 |
| --- | --- | --- | --- | --- | --- |
| HERIDAL | 0.519 / 0.714 / – | 0.493 / 0.751 / – | 0.451 / 0.788 / – | 0.341 / 0.858 / – | 0.365 / 0.891 / – |
| NOMAD 003, 006, 009 | 0.124 / 0.431 / 0.050 | 0.115 / 0.451 / 0.033 | 0.101 / 0.569 / 0.033 | 0.081 / 0.929 / 0.000 | 0.071 / 0.782 / 0.017 |
| NOMAD 038 (water), 039 | 0.369 / 0.791 / 0.000 | 0.327 / 0.835 / 0.000 | 0.240 / 0.932 / 0.000 | 0.120 / 0.962 / 0.000 | 0.138 / 0.959 / 0.000 |
| NOMAD 063, 069 | 0.181 / 0.766 / 0.000 | 0.165 / 0.824 / 0.000 | 0.125 / 0.898 / 0.000 | 0.071 / 0.984 / 0.000 | – |
| WiSARD, 3 test flights | 0.322 / 0.192 / 0.964 | 0.302 / 0.198 / 0.848 | 0.269 / 0.243 / 0.483 | 0.220 / 0.360 / 0.018 | 0.217 / 0.488 / 0.031 |

Proposed operating point: **2 x 2 tiles, threshold 0.7**. WiSARD false boxes fall from 0.96 per empty image at 0.45
to 0.018. Recall stays low on the hardest NOMAD actors (altitude, occlusion).

**Thermal v0.3 final** (ONNX sha256 `415880e3…12e38f4`). Recipe of v0.2 (HIT-UAV and 7 WiSARD thermal training
flights, `--zoom 0.5 --mixup 0.3`, other settings as above) with `--negatives-per-positive 1.0`. Whole frames: 2 x 2
tiles raise the thermal false boxes (0.87 per empty image at 0.7). AP50: HIT-UAV test 0.915 (v0.2: 0.918), WiSARD
thermal 0.513 (v0.2: 0.498). Recall / precision / false per empty image:

| Test | Model | 0.45 | 0.5 | 0.6 | 0.7 |
| --- | --- | --- | --- | --- | --- |
| HIT-UAV test | thermal v0.2 | 0.902 / 0.904 / 0.174 | 0.889 / 0.913 / 0.165 | 0.855 / 0.936 / 0.116 | 0.737 / 0.963 / 0.058 |
| | thermal v0.3 | 0.895 / 0.905 / 0.116 | 0.882 / 0.919 / 0.103 | 0.838 / 0.940 / 0.080 | 0.700 / 0.969 / 0.027 |
| WiSARD thermal, MtErie and Hannegan | thermal v0.2 | 0.597 / 0.461 / 0.890 | 0.586 / 0.467 / 0.863 | 0.557 / 0.488 / 0.775 | 0.498 / 0.521 / 0.611 |
| | thermal v0.3 | 0.548 / 0.528 / 0.659 | 0.534 / 0.536 / 0.626 | 0.507 / 0.557 / 0.549 | 0.455 / 0.589 / 0.433 |

What the figures say:

- v0.5 final and v0.6 final are both kept as RGB candidates for the committee. v0.6 raises fewer false boxes at 0.7
  and finds slightly more on NOMAD 003, 006, 009; v0.5 finds more on HERIDAL and on the water actors. Neither meets
  the acceptance rule on every test side.
- Thermal v0.3 final replaces v0.2 as the thermal candidate: at 0.7, about 29 % fewer false boxes on the WiSARD
  thermal flights for 4 points less recall. Use the final epoch: the best validation epoch (2) is much weaker on the
  test sides (HIT-UAV AP50 0.738 against 0.915, MtErie 0.383 against 0.513); the small thermal validation set is
  noisy.
- 0.43 false boxes per empty thermal image at 0.7 (the Hannegan flight has nobody) is still too many for an
  automatic alert: thermal detections stay suggestions for the operator. Hard negatives from empty hot ground, taken
  from training flights only, are the next step if a further version is trained.

**Correction of 2026-11-19: the WiSARD "empty" flights are not empty.** Some WiSARD sequences ship no per-image
labels, only a `count.txt` saying "number of humans: 0", and the converter used them as images without anybody. The
count is not reliable: the thermal folder `210529_Carnation_Enterprise_IR_0026` and both sensors of the test flight
`210812-Hannegan-Enterprise` say 0 and show people walking (checked by eye). Sequences concerned: thermal training
Carnation IR_0026, FHL IR_0127, IR_0408, IR_0410; RGB training FHL VIS_0403, VIS_0409, VIS_0564, VIS_0566; test
Hannegan IR_0054, IR_0056, VIS_0053, VIS_0055.

Hannegan was 1,137 of the 1,166 "empty" RGB test images and 1,137 of the 1,140 thermal ones. Without it WiSARD keeps
29 confirmed-empty RGB test images and 3 thermal ones, too few to measure false boxes. So:

- Every "false boxes per image without anybody" figure measured on WiSARD in this file (RGB and thermal, all
  versions, including the tables above) is wrong and must not be quoted. The reference for false boxes is HIT-UAV
  (224 confirmed-empty test images) for thermal and NOMAD (60) for RGB; those figures stand, as do the HERIDAL and
  NOMAD ones and every recall figure.
- Re-measured from the saved predictions without the `count.txt` sequences (old → corrected):

| Model, WiSARD test | Threshold | Recall | Precision | False / empty |
| --- | --- | --- | --- | --- |
| thermal v0.2, MtErie | 0.45 | 0.597 | 0.461 → 0.809 | not measurable (3 images) |
| | 0.7 | 0.498 | 0.521 → 0.867 | |
| thermal v0.3, MtErie | 0.45 | 0.548 | 0.528 → 0.875 | not measurable (3 images) |
| | 0.7 | 0.455 | 0.589 → 0.906 | |
| rgb v0.5, 2 x 2 tiles | 0.45 | 0.295 | 0.254 → 0.421 | 1.106 → 0.138 (29 images) |
| | 0.7 | 0.217 | 0.488 → 0.502 | 0.031 → 0.069 |
| rgb v0.6, 2 x 2 tiles | 0.45 | 0.322 | 0.192 → 0.252 | 0.964 → 0.552 (29 images) |
| | 0.7 | 0.220 | 0.360 → 0.364 | 0.018 → 0.034 |

- Thermal: "v0.3 raises about 29 % fewer false boxes than v0.2" holds on HIT-UAV only (0.027 against 0.058 per empty
  image at 0.7, 0.116 against 0.174 at 0.45), not on WiSARD, where v0.3 simply finds fewer people (0.455 against
  0.498 at 0.7). Its advantage is small; v0.2 final is a reasonable alternative candidate.
- RGB: threshold 0.7 still gives the highest precision and 0 false boxes on the 60 empty NOMAD images for v0.6
  (0.017 for v0.5), but on WiSARD the two versions differ by one false box in 29 images: not separable there.
- Thermal v0.2 and v0.3 and RGB v0.5 and v0.6 were trained with some of these sequences as negatives (between 1,119
  and 1,552 of the 5,970 empty thermal training images are doubtful), which may cost recall. A retraining without
  them is the next step.
- `sar_datasets.py` now leaves these sequences out (unknown, never a negative). Empty WiSARD frames must come from
  sequences labelled image by image.

**Thermal v0.4 "cleaned" (2026-11-19).** Recipe and seed of v0.3 without 1,566 doubtful "empty" training images:
the 1,552 of the four `count.txt` thermal sequences and 14 images with an empty label where v0.3 final finds a person
at 0.7 or above (11 WiSARD, 3 HIT-UAV); 5,001 images with people and 3,783 confirmed-empty ones remain. 30 epochs,
71 minutes. Final weights (ONNX sha256 `a5a7c491…cac0`); the best validation epoch (13) is again much weaker on the
test (HIT-UAV recall 0.510 at 0.7). Whole frame, v0.2 / v0.3 / v0.4, all measured without the `count.txt` sequences:

| Test | Threshold | Recall | Precision | False / empty |
| --- | --- | --- | --- | --- |
| HIT-UAV test (224 empty images) | 0.45 | 0.902 / 0.895 / 0.899 | 0.904 / 0.905 / 0.908 | 0.174 / 0.116 / 0.116 |
| | 0.5 | 0.889 / 0.882 / 0.883 | 0.913 / 0.919 / 0.920 | 0.165 / 0.103 / 0.107 |
| | 0.6 | 0.855 / 0.838 / 0.845 | 0.936 / 0.940 / 0.942 | 0.116 / 0.080 / 0.080 |
| | 0.7 | 0.737 / 0.700 / 0.699 | 0.963 / 0.969 / 0.974 | 0.058 / 0.027 / 0.031 |
| WiSARD thermal, MtErie | 0.45 | 0.597 / 0.548 / 0.580 | 0.809 / 0.875 / 0.818 | not measurable |
| | 0.7 | 0.498 / 0.455 / 0.465 | 0.867 / 0.906 / 0.868 | |

v0.4 final is about equal to v0.3 final: the same false boxes on HIT-UAV and part of the WiSARD recall recovered
(three points at 0.45, one at 0.7). Removing the doubtful negatives was right and harmless, and it was not the main
cause of the lower recall. v0.4 final is the thermal candidate (clean training data), whole frame, threshold 0.6 to
0.7. The next gain is expected from data, not from another run: a WiSARD flight checked by eye as a real empty test
side, Hannegan labelled, real empty hot ground. The same cleaning of the RGB training (FHL VIS_0403, VIS_0409,
VIS_0564, VIS_0566) waits for that.

Data, models, measurement files and step-by-step guides are kept outside the repository, in the owner's training
package (`Victim_Detection_kit`, `Fire_Smoke_kit`, entry point `START-HERE-training.md`).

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
