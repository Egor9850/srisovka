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
       "art supplies, gray background, colored background, shadow, multiple objects, nude, naked, nsfw, underwear")

EASY = ("very simple minimalist cartoon doodle, few thick bold black outlines, big simple shapes, "
        "easy drawing for beginners, children's drawing lesson, pure white background, centered, "
        "no shading, no small details, no color, lots of empty white space")
MED = ("simple cartoon line drawing, clean black outlines, moderate detail, pure white background, centered, "
       "no shading, no color, coloring page")
SPACE_LINE = ("simple kids coloring book page, thin black outlines only on pure white, white sky, "
              "no filled black areas, no night sky, no shading")

# раздел: (id, название, [(уровень, стиль, сюжет), ...]) — порядок не менять: номер файла = позиция
def L(level, style, *subjects):
    return [(level, style, x) for x in subjects]

CATS = [
    ("easy", "Для начинающих",
     L("easy", LINE, "a simple five pointed star with a happy face", "a simple heart", "a simple daisy flower",
       "a smiling sun", "a small simple house with a tree", "a simple apple with a leaf")
     + L("easy", EASY, "a smiling cloud", "a simple balloon", "a simple fish", "a cute snail", "a simple umbrella",
         "a cupcake", "a simple boat on waves", "a happy smiling face emoji", "a simple butterfly", "a simple tulip",
         "a simple car", "a simple ice cream cone")),
    ("anime", "Аниме",
     L("hard", LINE, "anime girl portrait with long hair and big eyes", "anime boy with a sword, dynamic pose",
       "chibi anime girl with cat ears", "anime girl with school uniform waving",
       "anime fox spirit girl with tails", "anime boy portrait with headphones")
     + L("easy", EASY, "simple chibi anime girl face with big eyes", "simple chibi anime boy face",
         "simple anime eyes", "simple chibi cat girl", "simple chibi ninja", "simple kawaii anime girl smiling")
     + L("medium", MED, "chibi anime girl full body", "chibi anime boy with backpack", "anime girl side profile",
         "chibi anime witch with hat")),
    ("space", "Космос",
     L("hard", SPACE_LINE, "astronaut floating in space with stars", "planet saturn with rings and stars",
       "retro rocket launching", "flying saucer ufo", "crescent moon with stars and clouds", "cute alien waving")
     + L("easy", EASY, "a simple rocket", "a simple planet with a ring", "a simple crescent moon with a face",
         "a simple star", "a simple ufo", "a cute simple alien")
     + L("medium", MED, "cute astronaut", "a rocket flying past planets", "a cute robot in space", "a comet")),
    ("nature", "Природа",
     L("hard", LINE, "mountain landscape with pine trees and a lake", "big old oak tree", "waterfall in a forest",
       "sunflower", "lighthouse on rocks by the sea", "mushrooms in the grass")
     + L("easy", EASY, "a simple tree", "a simple mountain with a sun", "a simple mushroom", "a simple leaf",
         "a simple cactus in a pot", "a simple rainbow with clouds")
     + L("medium", MED, "a palm tree on an island", "a flower in a pot", "a pine tree", "a little house in the hills")),
    ("anatomy", "Анатомия",
     L("hard", SKETCH, "human eye", "human hand, open palm", "lips", "human nose, side view", "human skull", "human ear")
     + L("easy", EASY, "a simple cartoon eye", "simple cartoon lips", "a simple cartoon hand waving",
         "a simple cartoon nose", "a simple cartoon face front view", "a simple stick figure running")
     + L("medium", MED, "an eye with eyelashes", "a hand making a peace sign", "a face in profile, line drawing",
         "a skull cartoon")
     # фигура целиком — только манекены и люди в одежде
     + L("easy", EASY, "a simple wooden art mannequin standing", "a simple cartoon kid waving, wearing t-shirt and pants",
         "a simple cartoon fist", "a simple cartoon person jumping, wearing t-shirt and shorts")
     + L("medium", MED, "a wooden drawing mannequin in a walking pose", "a wooden drawing mannequin sitting on a chair",
         "a cartoon girl running, wearing a tracksuit", "a cartoon boy kicking a ball, wearing t-shirt and shorts",
         "a hand holding a pencil", "a cartoon face in three-quarter view")
     + L("hard", SKETCH, "wooden artist mannequin figure in a dynamic pose, full body",
         "full body figure study of a woman standing, wearing long-sleeve top and long trousers, fully clothed",
         "full body figure study of a man running, wearing tracksuit, fully clothed",
         "seated figure study, person sitting on a stool, wearing jeans and hoodie, fully clothed",
         "human feet in sneakers, several angles", "human hands in several poses", "human face, three-quarter view")),
    ("animals", "Животные",
     L("hard", LINE, "sitting cat", "happy puppy dog", "fox", "lion head with mane", "owl on a branch", "running horse")
     + L("easy", EASY, "a simple cat", "a simple dog face", "a simple bird", "a simple pig", "a simple bunny",
         "a simple bear face", "a simple duck", "a simple turtle")
     + L("medium", MED, "a cartoon elephant", "a cartoon giraffe", "a cartoon penguin", "a cartoon monkey")),
    ("cute", "Милое",
     L("medium", CUTE, "kawaii bunny", "kawaii avocado", "kawaii teddy bear", "kawaii cupcake", "baby dragon",
       "kawaii panda")
     + L("easy", EASY, "a kawaii cat face", "a kawaii strawberry", "a kawaii cloud", "a kawaii ghost",
         "a kawaii milk carton", "a kawaii frog")),
    ("cars", "Машины",
     L("hard", LINE, "sports car side view", "motorcycle", "tractor", "classic vintage car", "big truck", "bicycle")
     + L("easy", EASY, "a simple cartoon car", "a simple bus", "a simple airplane", "a simple train",
         "a simple boat", "a simple helicopter")
     + L("medium", MED, "a cartoon race car", "a cartoon fire truck", "a cartoon scooter", "a cartoon jeep")),
    ("food", "Еда",
     L("medium", CUTE, "donut with sprinkles", "ice cream cone", "slice of cake", "cup of coffee", "burger",
       "bowl of fruits")
     + L("easy", EASY, "a simple pizza slice", "a simple cherry", "a simple lollipop", "a simple banana",
         "a simple carrot", "a simple watermelon slice")),
    ("fantasy", "Фэнтези",
     L("hard", LINE, "dragon with spread wings", "fairy tale castle", "unicorn", "wizard with a staff", "phoenix bird",
       "magic potion bottles")
     + L("easy", EASY, "a simple cute dragon", "a simple magic wand", "a simple crown", "a simple castle",
         "a simple cute unicorn", "a simple treasure chest")
     + L("medium", MED, "a cartoon knight", "a cartoon fairy", "a cartoon sword and shield", "a cartoon wizard hat")),
    ("people", "Люди",
     L("hard", SKETCH, "portrait of a young woman", "portrait of an old man with a beard", "ballerina dancing",
       "skateboarder jumping", "musician playing guitar", "face in profile")
     + L("easy", EASY, "a simple cartoon girl", "a simple cartoon boy", "a simple stick figure dancing",
         "a simple cartoon face with glasses", "a simple cartoon baby", "a simple cartoon superhero")
     + L("medium", MED, "a cartoon girl with a ponytail", "a cartoon boy playing football", "a cartoon chef",
         "a cartoon girl reading a book")),
    # новые разделы
    ("sea", "Море",
     L("easy", EASY, "a simple whale", "a simple octopus", "a simple crab", "a simple starfish", "a simple jellyfish",
       "a simple seashell")
     + L("medium", MED, "a cartoon dolphin jumping", "a cartoon shark", "a cartoon sea turtle", "a cartoon clownfish")
     + L("hard", LINE, "a detailed sea turtle", "a coral reef with fish")),
    ("dino", "Динозавры",
     L("easy", EASY, "a simple cute dinosaur", "a simple cute t-rex", "a simple dinosaur egg hatching",
       "a simple cute stegosaurus", "a simple cute long neck dinosaur", "a simple cute triceratops")
     + L("medium", MED, "a cartoon t-rex roaring", "a cartoon pterodactyl flying", "a cartoon triceratops",
         "a cartoon dinosaur skeleton")
     + L("hard", LINE, "a realistic t-rex", "a realistic triceratops")),
    ("robots", "Роботы и игры",
     L("easy", EASY, "a simple cute robot", "a simple game controller", "a simple sword", "a simple heart and star game icons",
       "a simple pixel art heart", "a simple robot head")
     + L("medium", MED, "a cartoon robot waving", "a cartoon knight helmet", "a cartoon spaceship",
         "a cartoon treasure map")
     + L("hard", LINE, "a giant mecha robot", "a cyberpunk character with a helmet")),
    ("holiday", "Праздники",
     L("easy", EASY, "a simple christmas tree", "a simple snowman", "a simple gift box", "a simple pumpkin",
       "a simple birthday cake with candles", "a simple easter egg")
     + L("medium", MED, "a cartoon santa claus", "a cartoon reindeer", "a cartoon halloween ghost",
         "a cartoon party balloons")
     + L("hard", LINE, "a cozy christmas house in snow", "a jack o lantern with candles")),
    ("sport", "Спорт",
     L("easy", EASY, "a simple soccer ball", "a simple basketball", "a simple trophy cup", "a simple medal",
       "a simple sneaker", "a simple tennis racket")
     + L("medium", MED, "a cartoon soccer player kicking", "a cartoon basketball hoop", "a cartoon skateboard",
         "a cartoon boxing glove")
     + L("hard", LINE, "a soccer player in action", "a basketball player dunking")),
    ("flowers", "Цветы",
     L("easy", EASY, "a simple rose", "a simple sunflower", "a simple tulip", "a simple daisy", "a simple flower pot",
       "a simple bouquet")
     + L("medium", MED, "a rose with leaves", "a lotus flower", "a bunch of lavender", "a cherry blossom branch")
     + L("hard", LINE, "a big detailed bouquet of roses", "a detailed peony")),
]

# поправки после просмотра: уровень сложности и выкинутые картинки (похожи на чужие бренды/героев)
LEVEL_FIX = {"easy/13": "hard", "easy/9": "medium", "cars/10": "medium", "fantasy/12": "medium",
             "space/14": "hard", "space/15": "hard", "space/16": "hard", "nature/16": "hard",
             "nature/13": "medium", "holiday/9": "hard",
             "anatomy/17": "medium", "anatomy/20": "medium"}
SKIP = {"people/12", "sport/5", "anatomy/31"}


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
    salt = sys.argv[sys.argv.index("--salt") + 1] if "--salt" in sys.argv else ""
    OUT.mkdir(exist_ok=True)
    index = []
    order = {"easy": 0, "medium": 1, "hard": 2}
    for key, name, items_def in CATS:
        items = []
        d = OUT / key
        d.mkdir(exist_ok=True)
        for i, (level, style, subj) in enumerate(items_def, 1):
            f = d / f"{i}.webp"
            level = LEVEL_FIX.get(f"{key}/{i}", level)
            if f"{key}/{i}" in SKIP:
                f.unlink(missing_ok=True)
                continue
            if (not f.exists()) and (only in (None, key)):
                seed = random.Random(f"{key}-{i}{salt}").randint(1, 2**31)
                t0 = time.time()
                img = generate(f"{subj}, {style}", seed)
                img.thumbnail((768, 768))
                img.save(f, "WEBP", quality=82)
                print(f"{key}/{i} {level} {subj!r} {time.time() - t0:.0f}s", flush=True)
            if f.exists():
                items.append({"src": f"catalog/{key}/{i}.webp", "lv": level})
        items.sort(key=lambda it: order[it["lv"]])
        index.append({"id": key, "name": name, "items": items})
    (OUT / "catalog.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print("done", sum(len(c["items"]) for c in index), "images")


if __name__ == "__main__":
    main()
