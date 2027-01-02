"""구멍 난 껍질에서도 통하는 안/밖 판정: 점을 둘러싼 **입체각의 합**(generalized winding number, 토큰 0).

복셀 리메시는 목·소매 같은 작은 구멍은 메우지만, 옷에 가려 안 보이는 살을 통째로 지운 캐릭터나
허리·목·손목에서 조각이 끊긴 캐릭터는 구멍이 너무 커서 **속이 빈 껍질**이 된다. 그러면 몸 한가운데가
'밖'으로 읽혀, 제자리에 있던 척추·팔뚝이 껍질 벽으로 끌려가고 자동 가중치도 껍질 안쪽 벽에 막혀 실패한다.

점에서 본 모든 면의 입체각을 더해 4π 로 나누면 닫힌 껍질 안은 1, 밖은 0 이고, 구멍이 난 껍질은
구멍이 차지하는 시야만큼만 모자란다(허리가 뚫린 몸통 한가운데도 0.7 안팎). 그래서 반 넘게 둘러싸였으면
안으로 본다. 복셀 판정이 '밖'이라고 한 점에만 물으므로 닫힌 메시의 결과는 바뀌지 않는다.

점이 많을 때(`field`)는 먼 면을 칸마다 묶어 쌍극자 하나로 셈한다(Barill 2018 의 착상). 가까운 칸만 정확히 푼다."""


def _solid_angles(np, tri, pts):
    """면마다 점에서 본 입체각의 합 / 4π. tri (T,3,3) · pts (P,3) → (P,)"""
    v = tri[None, :, :, :] - pts[:, None, None, :]
    a, b, c = v[:, :, 0], v[:, :, 1], v[:, :, 2]
    la, lb, lc = (np.sqrt((x * x).sum(-1)) for x in (a, b, c))
    num = (a * np.cross(b, c)).sum(-1)
    den = la * lb * lc + (a * b).sum(-1) * lc + (b * c).sum(-1) * la + (c * a).sum(-1) * lb
    return np.arctan2(num, den).sum(-1) / (2.0 * np.pi)


class Winding:
    INSIDE = 0.5

    def __init__(self, obj):
        import numpy as np
        me = obj.data
        me.calc_loop_triangles()
        nv, nt = len(me.vertices), len(me.loop_triangles)
        co = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", co)
        idx = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("vertices", idx)
        m = np.array([list(r) for r in obj.matrix_world], np.float64)
        w = co.reshape(-1, 3).astype(np.float64) @ m[:3, :3].T + m[:3, 3]
        self.np = np
        self.pts = w
        self.idx = idx.reshape(-1, 3)
        self.tri = w[self.idx] if nt else np.zeros((0, 3, 3))
        self.sign = -1.0 if np.linalg.det(m[:3, :3]) < 0 else 1.0   # 뒤집힌 축척은 면의 방향도 뒤집는다

    def open_edges(self):
        """면이 하나만 물고 있는 모서리 수. UV 이음매에서 갈라진 정점은 자리가 같으면 하나로 센다"""
        np = self.np
        if not len(self.tri):
            return 0
        tol = max(1e-6, float(np.ptp(self.pts, axis=0).max()) * 1e-5)
        _, same = np.unique(np.round(self.pts / tol).astype(np.int64), axis=0, return_inverse=True)
        t = same.reshape(-1)[self.idx]
        e = np.sort(np.concatenate([t[:, (0, 1)], t[:, (1, 2)], t[:, (2, 0)]]), axis=1)
        e = e[e[:, 0] != e[:, 1]]
        _, n = np.unique(e, axis=0, return_counts=True)
        return int((n == 1).sum())

    def number(self, p):
        """점 p(월드)의 감김 수. 밖 0, 닫힌 껍질 안 1, 옷까지 두 겹이면 2"""
        np = self.np
        if not len(self.tri):
            return 0.0
        return float(self.sign * _solid_angles(np, self.tri, np.array([[p[0], p[1], p[2]]], np.float64))[0])

    def inside(self, p):
        return self.number(p) > self.INSIDE

    def field(self, pts, cell):
        """점 여러 개의 감김 수를 한꺼번에. cell 은 면을 묶는 칸 크기"""
        np = self.np
        out = np.zeros(len(pts))
        if not len(self.tri) or not len(pts):
            return out
        cen = self.tri.mean(1)
        nrm = np.cross(self.tri[:, 1] - self.tri[:, 0], self.tri[:, 2] - self.tri[:, 0]) / 2.0   # 넓이를 곱한 법선
        key = np.floor((cen - cen.min(0)) / cell).astype(np.int64)
        _, box = np.unique(key, axis=0, return_inverse=True)
        box = box.reshape(-1); order = np.argsort(box, kind="stable")
        for grp in np.split(order, np.flatnonzero(np.diff(box[order])) + 1):
            c = cen[grp].mean(0); d = c - pts; r = np.sqrt((d * d).sum(1))
            reach = float(np.sqrt(((self.tri[grp] - c) ** 2).sum(-1)).max())
            near = r < max(2.5 * reach, 1e-9)
            far = ~near
            out[far] += (d[far] @ nrm[grp].sum(0)) / (4.0 * np.pi * r[far] ** 3)
            k = np.flatnonzero(near)
            for i in range(0, len(k), 512):
                out[k[i:i + 512]] += _solid_angles(np, self.tri[grp], pts[k[i:i + 512]])
        return self.sign * out


def hollow_cells(winding, voxel_inside, height, n=75):
    """껍질이 감쌌는데(감김 수 > 0.5) 복셀 부피로는 '밖'인 칸들의 중심과 칸 크기. 멀쩡한 메시면 빈 목록이다.

    열린 모서리가 아예 없으면 묻지도 않는다 — 닫힌 메시는 복셀 부피가 이미 꽉 차 있다."""
    np = winding.np
    h = height / n
    if not winding.open_edges():
        return [], h
    lo, hi = winding.pts.min(0), winding.pts.max(0)
    dims = np.maximum(1, np.ceil((hi - lo) / h).astype(int))
    if int(dims.prod()) > 400_000:
        return [], h
    g = np.stack(np.meshgrid(*[lo[i] + (np.arange(dims[i]) + 0.5) * h for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
    full = g[winding.field(g, h * 2.0) > winding.INSIDE]
    hollow = [tuple(p) for p in full.tolist() if not voxel_inside(p)]
    # 몇 칸은 겹친 껍질 사이 실틈이다. 속이 비었다고 하려면 몸속의 3% 는 넘어야 한다
    return (hollow, h) if len(hollow) > 0.03 * max(1, len(full)) else ([], h)


def fill_cells(obj, cells, h):
    """빈 칸마다 상자를 하나씩 obj 에 보탠다. 이어서 복셀 리메시를 하면 껍질과 한 덩어리로 녹아 속이 찬다"""
    if not cells:
        return
    import bmesh
    from mathutils import Matrix, Vector
    inv = obj.matrix_world.inverted()
    bm = bmesh.new(); bm.from_mesh(obj.data)
    for c in cells:
        bmesh.ops.create_cube(bm, size=h * 1.02, matrix=inv @ Matrix.Translation(Vector(c)))
    bm.to_mesh(obj.data); bm.free()
