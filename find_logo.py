"""Run with: TYPESAFE_API_KEY=... python3 find_logo.py puzzle.png
Dependencies: python3 -m pip install opencv-python numpy
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

import cv2
import numpy as np


# The apple-touch-icon linked by https://typesafe.ai/ at challenge time.
LOGO_URL = "https://framerusercontent.com/images/kcuF2BEp5XaVfkmFB634IPRKQH0.png"


def logo_mask(reference):
    if reference:
        image = cv2.imread(str(reference))
    else:
        with urllib.request.urlopen(LOGO_URL, timeout=30) as response:
            image = cv2.imdecode(np.frombuffer(response.read(), np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Could not decode the TypeSafe reference image.")
    _, mask = cv2.threshold(image[:, :, 2], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    x, y, w, h = cv2.boundingRect(mask)
    return mask[y:y+h, x:x+w]


def shortlist(board, reference):
    red = board[:, :, 2]
    _, binary = cv2.threshold(red, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # Use the board's typical glyph height to search several plausible logo scales.
    contours, _ = cv2.findContours(cv2.dilate(binary, np.ones((3, 3), np.uint8)),
                                   cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    heights = [h for c in contours for _, _, w, h in [cv2.boundingRect(c)]
               if w > 5 and h > 5 and 0.4 < w/h < 2]
    if not heights:
        raise ValueError("No glyphs found in the puzzle.")
    median = np.median(heights)
    proposals = []
    for h in range(max(6, int(median * 0.55)), min(red.shape[0], int(median * 1.9)) + 1):
        w = max(2, round(h * reference.shape[1] / reference.shape[0]))
        if w > red.shape[1]:
            continue
        template = cv2.resize(reference, (w, h), interpolation=cv2.INTER_AREA)
        scores = cv2.matchTemplate(red, template, cv2.TM_CCOEFF_NORMED)
        for _ in range(5):
            _, score, _, (x, y) = cv2.minMaxLoc(scores)
            proposals.append((score, x, y, w, h))
            scores[max(0,y-h//2):y+h//2+1, max(0,x-w//2):x+w//2+1] = -1
    selected = []
    for proposal in sorted(proposals, reverse=True):
        _, x, y, w, h = proposal
        if any(abs((x+w/2)-(a+aw/2)) < max(w,aw)*0.65 and
               abs((y+h/2)-(b+bh/2)) < max(h,bh)*0.65 for _, a,b,aw,bh in selected):
            continue
        selected.append(proposal)
        if len(selected) == 5:
            break
    return selected


def asset(mask):
    h, w = mask.shape
    scale = 224 / max(h, w)
    glyph = cv2.resize(mask, (max(1, round(w*scale)), max(1, round(h*scale))),
                       interpolation=cv2.INTER_LINEAR)
    tile = np.zeros((280, 280), np.uint8)
    h, w = glyph.shape
    x, y = (280-w)//2, (280-h)//2
    tile[y:y+h, x:x+w] = glyph
    ok, encoded = cv2.imencode(".png", tile)
    if not ok:
        raise ValueError("Could not encode glyph.")
    return {"type": "image", "format": "png", "data_base64": base64.b64encode(encoded).decode()}


def ask_jev(key, reference, board, candidates):
    assets = {"img-reference-001": asset(reference)}
    criteria = {}
    for name, (_, x, y, w, h) in candidates.items():
        ref = "img-candidate-" + name
        assets[ref] = asset(board[y:y+h, x:x+w, 2])
        criteria[name] = ref
    payload = {
        "model": "jev-1.14.0",
        "state": {"target": "img-reference-001"},
        "assets": assets,
        "questions": {"match": {
            "type": "choice",
            "instructions": "Which option depicts the exact symbol in `target`? Compare the outline, junctions and interior holes. Ignore raster blur.",
            "criteria": criteria}},
    }
    request = urllib.request.Request("https://api.typesafe.ai/v1/systemone",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                 "TypeSafe-Danger-Zone-Images": "true"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)["answers"]["match"]


def main():
    parser = argparse.ArgumentParser(description="Find the TypeSafe logo using multiscale matching and a Jev visual Choice.")
    parser.add_argument("puzzle", type=Path)
    parser.add_argument("--reference", type=Path, help="Local copy of the official apple-touch icon")
    parser.add_argument("--mark", type=Path, help="Save the puzzle with the chosen logo circled")
    args = parser.parse_args()
    key = os.environ.get("TYPESAFE_API_KEY")
    if not key:
        parser.exit(2, "Set TYPESAFE_API_KEY to run the live Jev comparison.\n")
    board = cv2.imread(str(args.puzzle))
    if board is None:
        parser.exit(2, "Could not read the puzzle image.\n")
    reference = logo_mask(args.reference)
    proposals = shortlist(board, reference)
    # Present candidates in reading order so the image model cannot use search rank.
    candidates = dict(zip("ABCDE", sorted(proposals, key=lambda p: (p[2], p[1]))))
    answer = ask_jev(key, reference, board, candidates)
    score, x, y, w, h = candidates[answer["choice"]]
    print(json.dumps({"center_px": [x+w//2, y+h//2], "box_xywh": [x,y,w,h],
                      "correlation": round(score, 4), "jev": answer}, indent=2))
    if args.mark:
        cv2.circle(board, (x+w//2, y+h//2), max(w,h)//2 + 7, (0,255,255), 2, cv2.LINE_AA)
        if not cv2.imwrite(str(args.mark), board):
            sys.exit("Could not save annotated image.")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as exc:
        sys.exit(f"HTTP {exc.code} from {exc.url}: {exc.read(512).decode(errors='replace')}")
