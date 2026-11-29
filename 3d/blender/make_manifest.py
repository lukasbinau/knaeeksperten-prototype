"""Pick the BodyParts3D parts we need and give each one a role.

Writes 3d/blender/manifest.json: [{file, name, role}], where role is one of
  skin | bone | muscle | focus_* (parts that get highlighted in the story)

Run: python -I 3d/blender/make_manifest.py
"""
import json, re, glob, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "source" / "bodyparts3d" / "obj"

BONE = re.compile(r"(vertebra|\brib\b|sternum|clavicle|scapula|humerus|radius|ulna|carpal|metacarpal|phalan|hip bone|sacrum|coccyx|femur|patella|tibia$|fibula$|talus|calcaneus|navicular|cuboid|cuneiform|metatarsal|bone|mandible|maxilla|hyoid)", re.I)
NOT_BONE = re.compile(r"artery|vein|nerve|marrow|disk|cartilage|levator|ligament|muscle", re.I)

# muscles of the lower-limb chain + trunk stabilisers that matter for the knee story
MUSCLE = re.compile(r"^(right|left) (gluteus (maximus|medius|minimus)|tensor fasciae latae|iliotibial tract|sartorius|gracilis|rectus femoris|vastus (lateralis|medialis|intermedius)|"
                    r"semitendinosus|semimembranosus|(long|short) head of (right|left) biceps femoris|adductor (magnus|longus|brevis)|pectineus|"
                    r"(medial|lateral) head of (right|left) gastrocnemius|soleus|popliteus|plantaris|tibialis (anterior|posterior)|fibularis (longus|brevis|tertius)|"
                    r"extensor digitorum longus|extensor hallucis longus|flexor digitorum longus|flexor hallucis longus|psoas major|iliacus|quadratus lumborum)$", re.I)
# the BP3D naming puts the side inside some names ("long head of right biceps femoris")
MUSCLE2 = re.compile(r"^(long|short) head of (right|left) biceps femoris$|^(medial|lateral) head of (right|left) gastrocnemius$", re.I)

FOCUS = {
    # the painful knee (right side)
    "focus_knee": re.compile(r"^right (patella|femur|tibia|fibula)$|^right (vastus medialis|vastus lateralis|rectus femoris|vastus intermedius)$", re.I),
    # links in the chain
    "focus_hip": re.compile(r"^right (gluteus medius|gluteus maximus|tensor fasciae latae|iliotibial tract|hip bone)$", re.I),
    "focus_foot": re.compile(r"^right (talus|calcaneus|navicular bone of foot|cuboid bone|(medial|intermediate|lateral) cuneiform bone|tibialis (anterior|posterior)|fibularis (longus|brevis))$", re.I),
    "focus_back": re.compile(r"^(sacrum|(first|second|third|fourth|fifth) lumbar vertebra|right quadratus lumborum|right psoas major)$", re.I),
}


def read_header(path):
    name = ""
    with open(path, encoding="utf-8", errors="replace") as fh:
        for _ in range(16):
            line = fh.readline()
            if line.startswith("# English name"):
                name = line.split(":", 1)[1].strip()
    return name


def main():
    parts, seen = [], set()
    for d in ("partof_BP3D_4.0_obj_99", "isa_BP3D_4.0_obj_99"):
        for f in sorted(glob.glob(str(SRC / d / "*.obj"))):
            name = read_header(f)
            key = name.lower()
            if not name or key in seen:
                continue
            role = None
            if key == "skin":
                role = "skin"
            elif MUSCLE.match(name) or MUSCLE2.match(name):
                role = "muscle"
            elif BONE.search(name) and not NOT_BONE.search(name):
                role = "bone"
            if not role:
                continue
            for fr, rx in FOCUS.items():
                if rx.match(name):
                    role = f"{fr}:{role}"
                    break
            seen.add(key)
            parts.append({"file": os.path.relpath(f, ROOT).replace("\\", "/"), "name": name, "role": role})
    out = Path(__file__).with_name("manifest.json")
    out.write_text(json.dumps(parts, indent=1), encoding="utf-8")
    from collections import Counter
    print(Counter(p["role"] for p in parts))
    print("muscles:", sorted(p["name"] for p in parts if "muscle" in p["role"]))


if __name__ == "__main__":
    main()
