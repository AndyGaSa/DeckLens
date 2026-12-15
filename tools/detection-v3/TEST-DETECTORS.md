# Class-agnostic card detector candidates (not production)
Upstream source: [YOLOX Apache 2.0](https://github.com/Megvii-BaseDetection/YOLOX/blob/419778480ab6ec0590e5d3831b3afb3b46ab2aa3/LICENSE) and [NanoDet Apache 2.0](https://github.com/RangiLyu/nanodet/blob/08bad3294608953b1e1a8aacc50f67336420a435/LICENSE). Their [YOLOX releases](https://github.com/Megvii-BaseDetection/YOLOX/releases) and [NanoDet releases](https://github.com/RangiLyu/nanodet/releases) publish checkpoints but I found no checkpoint-specific grant in the primary materials inspected. The YOLOX upstream [license question](https://github.com/Megvii-BaseDetection/YOLOX/issues/1915) is not itself a grant. Do not fetch, use, or redistribute upstream weights on this basis. Both recipes initialize from scratch; NanoDet's otherwise automatic ShuffleNet download is explicitly disabled.

Public COCO numbers only guide candidate size, not DeckLens scores. YOLOX-Nano is ~0.91M params, 416 square; NanoDet-Plus-m ~1.17M params, 320 square. YOLOX has more input pixels for tiny distant cards; NanoDet's fixed-resolution model can lower compute, but NMS/padding and tiny-card recall must be measured on the same input sets. Neither gives card identity, pose/quadrilaterals, or quantity directly. Do not use either to auto-label.

## Setup
Use isolated Linux environments (upstream training requires CUDA for YOLOX). Start with Python 3.10, torch 1.13.1/torchvision 0.14.1, numpy 1.26.4, ONNX 1.14.1, ONNX Runtime 1.16.3, onnxsim 0.4.36 and NanoDet Lightning 1.9.5/torchmetrics 0.11.4; these are a proposed compatibility starting point, not execution-verified. Install the other runtime requirements from each checkout excluding YOLOX's legacy pinned onnx/onnxruntime/onnx-simplifier and using onnxsim for both; install each local project with pip install --no-deps -e . in its own env. Record dependency lock, hardware and actual checkpoint/env hashes alongside real runs.

Check out upstream:
- YOLOX tag 0.3.0 at 419778480ab6ec0590e5d3831b3afb3b46ab2aa3.
- NanoDet v1.0.0-alpha-1 at 08bad3294608953b1e1a8aacc50f67336420a435.

Dataset layout: train2017/, val2017/, test2017/ and annotations/instances_{train,val,test}2017.json. Use one COCO category card=1, box xywh, area=width*height, iscrowd=0. Tag each image with label_source=human_authored or human_verified and a nonempty group_id representing player, original photograph, all crops/augmentations/near duplicates as one connected group. A reviewer must independently verify these metadata; the local validator does not infer provenance, permission, or near duplicates. Include non-card negatives (e.g. trophies, dice and playmats) with empty annotations when consistent with written labeling policy and don't silently drop measurable negative failures.

    python detector_experiments.py --dataset /path/data --nano /path/nanodet --yolox /path/YOLOX --output /path/run --epochs 30

Then separately in each upstream checkout with its own environment, from scratch (never pass pretrained resume/initialization):

    cd /path/YOLOX
    python tools/train.py -f /path/run/decklens_yolox.py -d 1 -b 8
    python tools/export_onnx.py -f /path/run/decklens_yolox.py -c /path/run/decklens_yolox/best_ckpt.pth --output-name /path/run/yolox.onnx --opset 11 --no-onnxsim --decode_in_inference

    cd /path/nanodet
    python tools/train.py /path/run/decklens_nanodet.yml --seed 1987
    python tools/export_onnx.py --cfg_path /path/run/decklens_nanodet.yml --model_path /path/run/decklens_nanodet/model_best/model_best.ckpt --out_path /path/run/nanodet.onnx

Use orchestration timeouts and smaller epochs (e.g. 1 with disposable, manually authored geometry) for pipeline smoke only. Never report that as trained metrics. Fix preprocessing explicitly: upstream YOLOX pads on right/bottom and expects BGR unscaled float input; use its decoder mapping back to original pixels. NanoDet-Plus config uses warped resize and BGR mean/std normalization; upstream inference feature-prior/distribution decoder is still required. Test exported graph against its native graph and verify decoder on visual boxes, then ONNX Runtime CPU ARM64 batch=1, comparable thread caps and warmup. Compare AP50 and AP50:95, small-card recall, false positives per negative scene and score calibration on validation, plus median/p95 end-to-end latency and peak RSS. Freeze thresholds on val; run isolated unseen test once. No model or results are claimed by config validation alone.

Optional graph-only smoke on the target (does not include decoder or validate accuracy):

    python check_detector_onnx.py /path/run/yolox.onnx --size 416 --threads 2 --runs 30
    python check_detector_onnx.py /path/run/nanodet.onnx --size 320 --threads 2 --runs 30

Use the V3 annotator exporter as the supported source of production-quality input. Stage a fresh **private** snapshot per run; the adapter applies the current ledger and withdrawals when it stages. Never stage unpermissioned public diagnostic photos; public availability and a polygon do not constitute training permission. Withdrawals invalidate affected existing snapshots/checkpoints as described by the annotation protocol.

    python prepare_detector_dataset.py --input reviewed.jsonl --consents private-ledger.json --withdrawals withdrawals.json --media /path/exif-free-images --output /private/run-data

Every approved main/leader/DON/prize *card* maps to category 1; skip ambiguous unknown images rather than labeling their cards as background. This differs from non-card items such as trophies, dice and playmats, which remain background. Keep roles in COCO for stratified reporting.

### Reproduced graph smoke (x86_64, no checkpoint)

Both pinned source trees ran with one class from random initialization with
zero tensors and exported valid ONNX (checker plus ONNX Runtime CPU run,
2 threads). See `reports/yolox-smoke.json` and `reports/nanodet-smoke.json`.
YOLOX tensor 1×3549×6 at 416²; NanoDet tensor 1×2125×33 at 320².
NanoDet's reported native parameter count includes its training auxiliary
branch, which is not the graph inference path. Timings are graph smoke only,
not an ARM comparison, detection benchmark, or accuracy. The tiny smoke
shim supplies the legacy Lightning logger import for graph-only work on
this Python environment; it does not validate upstream training.

    python smoke_untrained_models.py --model yolox --upstream /path/YOLOX --out /private/smoke
    python smoke_untrained_models.py --model nanodet --upstream /path/nanodet --out /private/smoke

Verified smoke versions: Python 3.12, torch 2.6.0 CPU, torchvision 0.21.0
CPU, ONNX 1.17.0, Runtime 1.20.1, with project dependencies (and the
graph-only legacy logger shim with Lightning 1.9.5). Never publish the
random graphs or use them to label examples. The upstream training
configuration and production decoder still need their own verification.
