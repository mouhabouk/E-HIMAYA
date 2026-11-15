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
