"""Рисует картинки для каталога «Срисовки» через локальный ComfyUI (:8188).

Запуск:  python tools/gen_catalog.py            — дорисовать недостающие
         python tools/gen_catalog.py --only anime — только один раздел
Результат: catalog/<раздел>/<n>.webp + catalog/catalog.json
"""
import io
import json
import random
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "catalog"
API = "http://127.0.0.1:8188"
CKPT = "DreamShaperXL_Turbo_V2-SFW.safetensors"

LINE = ("clean black ink line art, coloring book page, bold clean outlines, pure white background, "
        "centered composition, simple shapes, no shading, no color, high contrast, masterpiece")
CUTE = ("cute kawaii cartoon illustration, thick clean black outlines, flat pastel colors, pure white background, "
        "centered, simple, sticker style")
SKETCH = ("detailed graphite pencil drawing, realistic sketch study, clean white paper background, centered, "
          "fine lines, art school study")
NEG = ("text, watermark, signature, letters, frame, border, blurry, photo, messy, noise, cropped, pencil, pen, hand holding, "
       "art supplies, gray background, colored background, shadow, multiple objects")

CATS = [
    ("easy", "Для начинающих", LINE, [
        "a simple five pointed star with a happy face", "a simple heart", "a simple daisy flower",
        "a smiling sun", "a small simple house with a tree", "a simple apple with a leaf",
    ]),
    ("anime", "Аниме", LINE, [
        "anime girl portrait with long hair and big eyes", "anime boy with a sword, dynamic pose",
        "chibi anime girl with cat ears", "anime girl with school uniform waving",
        "anime fox spirit girl with tails", "anime boy portrait with headphones",
    ]),
    ("space", "Космос", "simple kids coloring book page, thin black outlines only on pure white, white sky, no filled black areas, no night sky, no shading", [
        "astronaut floating in space with stars", "planet saturn with rings and stars", "retro rocket launching",
        "flying saucer ufo", "crescent moon with stars and clouds", "cute alien waving",
    ]),
    ("nature", "Природа", LINE, [
        "mountain landscape with pine trees and a lake", "big old oak tree", "waterfall in a forest",
        "sunflower", "lighthouse on rocks by the sea", "mushrooms in the grass",
    ]),
    ("anatomy", "Анатомия", SKETCH, [
        "human eye", "human hand, open palm", "lips", "human nose, side view", "human skull", "human ear",
    ]),
    ("animals", "Животные", LINE, [
        "sitting cat", "happy puppy dog", "fox", "lion head with mane", "owl on a branch", "running horse",
    ]),
    ("cute", "Милое", CUTE, [
        "kawaii bunny", "kawaii avocado", "kawaii teddy bear", "kawaii cupcake", "baby dragon", "kawaii panda",
    ]),
    ("cars", "Машины", LINE, [
        "sports car side view", "motorcycle", "tractor", "classic vintage car", "big truck", "bicycle",
    ]),
    ("food", "Еда", CUTE, [
        "donut with sprinkles", "ice cream cone", "slice of cake", "cup of coffee", "burger", "bowl of fruits",
    ]),
    ("fantasy", "Фэнтези", LINE, [
        "dragon with spread wings", "fairy tale castle", "unicorn", "wizard with a staff", "phoenix bird",
        "magic potion bottles",
    ]),
    ("people", "Люди", SKETCH, [
        "portrait of a young woman", "portrait of an old man with a beard", "ballerina dancing",
        "skateboarder jumping", "musician playing guitar", "face in profile",
    ]),
]


def post(path, data):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def get(path, raw=False):
    with urllib.request.urlopen(API + path, timeout=60) as r:
        b = r.read()
        return b if raw else json.loads(b)


def workflow(prompt, seed):
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CKPT}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": prompt}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": NEG}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 832, "height": 1024, "batch_size": 1}},
        "5": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0],
            "seed": seed, "steps": 7, "cfg": 2.0, "sampler_name": "dpmpp_sde", "scheduler": "karras", "denoise": 1.0}},
        "6": {"class_type": "VAEDecodeTiled", "inputs": {"samples": ["5", 0], "vae": ["1", 2], "tile_size": 512,
                                                          "overlap": 64, "temporal_size": 64, "temporal_overlap": 8}},
        "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": "srisovka"}},
    }


def generate(prompt, seed):
    pid = post("/prompt", {"prompt": workflow(prompt, seed)})["prompt_id"]
    for _ in range(600):
        time.sleep(1)
        h = get("/history/" + pid)
        if pid in h:
            st = h[pid].get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError(json.dumps(st)[:500])
            for node in h[pid]["outputs"].values():
                for im in node.get("images", []):
                    q = f"/view?filename={im['filename']}&subfolder={im['subfolder']}&type={im['type']}"
                    return Image.open(io.BytesIO(get(q, raw=True))).convert("RGB")
    raise TimeoutError(prompt)


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    OUT.mkdir(exist_ok=True)
    index = []
    for key, name, style, subjects in CATS:
        items = []
        d = OUT / key
        d.mkdir(exist_ok=True)
        for i, subj in enumerate(subjects, 1):
            f = d / f"{i}.webp"
            if (not f.exists()) and (only in (None, key)):
                salt = sys.argv[sys.argv.index("--salt") + 1] if "--salt" in sys.argv else ""
                seed = random.Random(f"{key}-{i}{salt}").randint(1, 2**31)
                t0 = time.time()
                img = generate(f"{subj}, {style}", seed)
                img.thumbnail((768, 768))
                img.save(f, "WEBP", quality=82)
                print(f"{key}/{i} {subj!r} {time.time() - t0:.0f}s", flush=True)
            if f.exists():
                items.append({"src": f"catalog/{key}/{i}.webp"})
        index.append({"id": key, "name": name, "items": items})
    (OUT / "catalog.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print("done", sum(len(c["items"]) for c in index), "images")


if __name__ == "__main__":
    main()
