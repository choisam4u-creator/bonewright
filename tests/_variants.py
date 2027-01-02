"""CC0 캐릭터(tests/assets)의 GLB 를 고쳐 '실제로 들어오는 모양'을 만든다. 순수 파이썬, 새 자산 파일 없음.

- `hands`: 손을 따로 떼어 별도 메시로 만든다(장갑·맨손이 몸과 다른 메시인 캐릭터).
- `drop`: 그 관절이 가장 세게 잡은 면을 지운다(옷에 가려 안 보이는 살을 지운 캐릭터 — 껍질에 큰 구멍이 난다).
- `sword`: 오른 손목에 스킨된 0.9 m 막대를 하나 보탠다 — 손과 달리 이건 들고 있는 소품이다."""
import json
import struct
from pathlib import Path

HAND = ("Wrist", "Thumb", "Index", "Middle", "Ring", "Pinky")
_FMT = {5121: ("B", 1), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
_N = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def variant(src, dst, hands=False, drop=(), sword=False) -> Path:
    data = Path(src).read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    g = json.loads(data[20:20 + n])
    blob = bytearray(data[28 + n:])

    def read(i):
        a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]
        ch, size = _FMT[a["componentType"]]; k = _N[a["type"]]
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0); step = v.get("byteStride", size * k)
        return [struct.unpack_from(f"<{k}{ch}", blob, at + j * step) for j in range(a["count"])]

    def add(rows, kind, comp, **extra):
        while len(blob) % 4:
            blob.append(0)
        ch, size = _FMT[comp]; flat = [x for r in rows for x in r]
        g["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": size * len(flat)})
        blob.extend(struct.pack(f"<{len(flat)}{ch}", *flat))
        g["accessors"].append({"bufferView": len(g["bufferViews"]) - 1, "componentType": comp, "count": len(rows), "type": kind, **extra})
        return len(g["accessors"]) - 1

    def add_indices(ids):
        return add([(i,) for i in ids], "SCALAR", 5125)

    def add_mesh(name, prims, skin):
        g["meshes"].append({"name": name, "primitives": prims})
        g["nodes"].append({"name": name, "mesh": len(g["meshes"]) - 1, "skin": skin})
        g["scenes"][g.get("scene", 0)]["nodes"].append(len(g["nodes"]) - 1)

    hand_prims, hand_skin, grip = [], None, []
    for node in [x for x in g["nodes"] if "mesh" in x and "skin" in x]:
        names = [g["nodes"][j].get("name", "") for j in g["skins"][node["skin"]]["joints"]]
        keep = []
        for p in g["meshes"][node["mesh"]]["primitives"]:
            js, ws = read(p["attributes"]["JOINTS_0"]), read(p["attributes"]["WEIGHTS_0"])
            top = [names[j[max(range(4), key=w.__getitem__)]] for j, w in zip(js, ws)]
            ids = [i[0] for i in read(p["indices"])]
            if sword:
                grip += [(q, node["skin"], names.index("Wrist.R")) for q, t in zip(read(p["attributes"]["POSITION"]), top) if t == "Wrist.R"]
            body, hand = [], []
            for t in zip(ids[::3], ids[1::3], ids[2::3]):
                if all(top[i].startswith(HAND) for i in t) and hands:
                    hand += t
                elif not any(top[i].startswith(tuple(drop)) for i in t):
                    body += t
            if hand:
                hand_prims.append({**p, "indices": add_indices(hand)}); hand_skin = node["skin"]
            if body:
                keep.append({**p, "indices": add_indices(body)})
        g["meshes"][node["mesh"]]["primitives"] = keep
    if hand_prims:
        add_mesh("Hands", hand_prims, hand_skin)
    if grip:
        c = [sum(q[0][i] for q in grip) / len(grip) for i in range(3)]; _, skin, wrist = grip[0]
        size = (0.0002, 0.0045, 0.0002)   # 이 파일의 정점 단위는 cm(노드 배율 100). 앞뒤로 0.9 m 막대: 손 하나보다 훨씬 멀리 뻗는다
        pos = [tuple(c[i] + size[i] * s[i] for i in range(3)) for s in [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]]
        faces = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
        lo, hi = ([f(p[i] for p in pos) for i in range(3)] for f in (min, max))
        add_mesh("Sword", [{"attributes": {"POSITION": add(pos, "VEC3", 5126, min=lo, max=hi),
                                           "JOINTS_0": add([(wrist, 0, 0, 0)] * 8, "VEC4", 5123), "WEIGHTS_0": add([(1.0, 0.0, 0.0, 0.0)] * 8, "VEC4", 5126)},
                            "indices": add_indices([i for f in faces for i in f])}], skin)
    g.pop("animations", None)
    g["buffers"][0]["byteLength"] = len(blob)
    while len(blob) % 4:
        blob.append(0)
    head = json.dumps(g).encode(); head += b" " * (-len(head) % 4)
    out = struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(blob))
    out += struct.pack("<II", len(head), 0x4E4F534A) + head + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    Path(dst).write_bytes(out)
    return Path(dst)
