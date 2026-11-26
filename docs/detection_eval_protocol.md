# Detection reliability evaluation protocol

Written **before** the evaluation was run. Changes after results exist go under "Amendments".

## Question

How does the detector's precision and recall change when image quality degrades
(darkness, blur), compared with the same images clean?

This evaluates the **detector**, separately from the reliability monitor.

## Data

- `coco128`: 128 images with COCO ground-truth boxes (80 classes), downloaded from the
  Ultralytics assets release into `data/` (git-ignored, never committed).
- Provenance/licence: images and labels come from COCO. As far as I know COCO's published terms are
  CC BY 2.0 (images) and CC BY 4.0 (annotations), and the conversion tooling is GPL-3.0.
  **Not verified here; check before redistributing.**
- Ground truth is human-made COCO annotation, independent of the detector. False negatives are counted
  against it, not against detector output.

## Known limitation: training overlap (leakage)

`coco128` is a subset of COCO **train2017**, and YOLO11n was pretrained on COCO train2017.
So the model has seen these images (and labels). Consequences:

- **Absolute precision/recall are optimistic** and must not be quoted as the detector's real-world accuracy.
- The comparison between conditions on the same images is still informative about *relative* degradation,
  but memorised images may degrade less than unseen ones, so even that trend may be understated.
- A clean fix needs held-out images (e.g. COCO val2017 or my own footage). val2017 was not downloadable from
  this environment. Pending.

Adjacent-frame leakage (near-duplicate video frames across splits) does not apply: the images are independent photos.

## Split

- Deterministic: `sha1(filename)[0] % 4 == 0` goes to **dev**, the rest to **eval**. Disjoint by construction.
- Dev is used for exactly one decision: choose the confidence threshold from {0.1, 0.25, 0.5} that maximises
  clean micro-F1 on dev. Every reported number comes from eval only.

## Matching and metrics

- Detections are produced once at conf 0.05 and thresholded afterwards.
- Class-aware greedy matching: detections sorted by confidence (descending); each takes the unmatched
  same-class ground-truth box with the highest IoU, if IoU >= 0.5. Unmatched detections are FP;
  unmatched ground truth are FN. A duplicate detection of one object is an FP.
- Reported: micro precision, recall, F1 over all classes, and the same for `person` only
  (the class that matters for the warehouse use case); TP/FP/FN counts; up to 5 example FPs and FNs per condition.
- Uncertainty: bootstrap over **images** (1000 resamples, seed 0), 95% percentile interval for micro-F1.

## Conditions

clean; darken x0.5, x0.3, x0.15; Gaussian blur kernel 5, 15, 31. Applied to the BGR image before inference,
using the same operations as the fault injector. **Synthetic degradations are not real low light**: real
dark footage has sensor noise and different tone curves, so these results do not predict night-time performance.

## Settings

YOLO11n (`models/yolo11n.pt`), CPU, `imgsz=640`, no tuning beyond the one dev decision above.

## Not covered

Zone-entry events, video/temporal behaviour, tracking, real low-light or obstructed footage, other model sizes.

## Amendments

(none yet)
