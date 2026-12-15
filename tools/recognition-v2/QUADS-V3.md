# Physical quad proposals (V3, shadow)

Set `DECKLENS_QUAD_V3=shadow` to append `quadV3` evidence to photograph
scan output. Default is off. `DECKLENS_QUAD_V3_OCR=1` enables optional local
Tesseract checks for visually strong, compatible candidates only. Neither
flag can change items, quantities, leader, exclusions or deck total.

The detector operates before knowing candidate codes. It uses luminance
and chroma edges, closed/unclosed contours and sampled continuous borders,
then enforces size, aspect, orthogonality and perspective limits. It will
miss faces with substantially occluded edges; a quad is not identification.
The verifier protects overlapping baseline faces, retains visual top ten
unique codes, checks a uniquely recognized leader's colors, and records
local OCR agreement only for a strong visual lead. Crop evidence never
proves a second copy, and a plausible total never forces a candidate.
Margins and raw cosine-like scores are not calibrated probabilities.

The full proposal records and metadata are exported by the benchmark worker.
Coordinates are unit fractions of the rotated scan frame, in x/y order.
To map back to original normalized coordinates apply `(x,y) ← (y,1-x)`
once per reported clockwise quarter turn, then multiply by original width
and height. Metadata reports original and rotated sizes as [width,height]
and wall time for the shadow stage. OCR subprocesses are limited to three
per photo, each with a one-second timeout.
