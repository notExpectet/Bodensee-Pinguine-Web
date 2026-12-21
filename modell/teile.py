"""Zerlegt das Pinguin-Modell aus dem Taktik-Labor in Bauteile für die Website.

Das Labor-Modell (taktik-labor/quelltext/inhalt/roboter/pinguin/modell.glb) ist nach Material gruppiert.
Für die Explosionsansicht trennt dieses Skript zusammenhängende Teile und benennt sie nach Baugruppen.

    python3 modell/teile.py <pfad>/modell.glb modell/Roboter.glb
"""
import json
import struct
import sys

import numpy as np


def lade(pfad):
    b = open(pfad, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    binoff = 20 + n + 8

    def acc(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a['componentType']]
        k = {'SCALAR': 1, 'VEC3': 3}[a['type']]
        off = binoff + v.get('byteOffset', 0) + a.get('byteOffset', 0)
        x = np.frombuffer(b, dt, a['count'] * k, off)
        return x.reshape(-1, 3) if k == 3 else x.astype(np.uint32)

    teile = []
    for nd in j['nodes']:
        p = j['meshes'][nd['mesh']]['primitives'][0]
        teile.append((nd['name'], acc(p['attributes']['POSITION']), acc(p['indices']), p['material']))
    return j['materials'], teile


def komponenten(P, I):
    """Dreiecke nach zusammenhängenden Teilen (Ecken auf 0,01 mm verschweißt)."""
    _, inv = np.unique(np.round(P * 1e5).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    eltern = np.arange(inv.max() + 1)

    def wurzel(x):
        while eltern[x] != x:
            eltern[x] = eltern[eltern[x]]
            x = eltern[x]
        return x
    T = inv[I].reshape(-1, 3)
    for a, b, c in T:
        ra, rb, rc = wurzel(a), wurzel(b), wurzel(c)
        eltern[rb] = ra
        eltern[wurzel(rc)] = ra
    return np.array([wurzel(t[0]) for t in T])


def baugruppe(name, lo, hi):
    """Name des Bauteils aus Material und Lage (cm, z nach oben)."""
    if name == 'druck':
        if hi[2] > 17: return 'henkel'            # Tragegriff über dem Mainboard
        if lo[2] > 8 and hi[2] < 13: return 'deck'  # Ebene mit den Ultraschall-Haltern
        return 'unterbau'
    if name == 'platinen':
        if hi[2] < 8.5: return 'ir_platine'
        if lo[2] > 12: return 'mainboard'
        return 'ultraschall_platine'
    if name == 'klein':
        if hi[2] - lo[2] > 3: return 'gewindestange'
        if lo[2] < 12: return 'ultraschall_schraube'
        if lo[2] < 14: return 'mainboard_mutter'
        return 'henkel_mutter'
    return {'dioden': 'ir_dioden', 'wandler': 'ultraschall_wandler', 'metall': 'motor'}.get(name, name)


def main(quelle, ziel):
    materialien, teile = lade(quelle)
    aus = {}   # neuer Name -> (Material, [(P, I)])
    for name, P, I, mat in teile:
        if name not in ('druck', 'platinen', 'klein', 'dioden', 'wandler', 'metall'):
            aus.setdefault(name, (mat, []))[1].append((P, I))
            continue
        tc = komponenten(P, I)
        T = I.reshape(-1, 3)
        for r in np.unique(tc):
            tri = T[tc == r]
            q = P[np.unique(tri)] * 100
            neu = baugruppe(name, q.min(0), q.max(0))
            aus.setdefault(neu, (mat, []))[1].append((P, tri.ravel()))

    acc, views, meshes, nodes, blob = [], [], [], [], bytearray()

    def puffer(arr, ziel_typ):
        while len(blob) % 4: blob.append(0)
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': arr.nbytes, 'target': ziel_typ})
        blob.extend(arr.tobytes())
        return len(views) - 1

    for neu, (mat, stuecke) in aus.items():
        Ps, Is, n = [], [], 0
        for P, I in stuecke:
            used = np.unique(I)
            umbenennen = np.zeros(len(P), np.uint32)
            umbenennen[used] = np.arange(len(used)) + n
            Ps.append(P[used]); Is.append(umbenennen[I]); n += len(used)
        P = np.ascontiguousarray(np.concatenate(Ps), np.float32)
        I = np.ascontiguousarray(np.concatenate(Is), np.uint32)
        acc.append({'bufferView': puffer(P, 34962), 'componentType': 5126, 'count': len(P), 'type': 'VEC3',
                    'min': P.min(0).tolist(), 'max': P.max(0).tolist()})
        acc.append({'bufferView': puffer(I, 34963), 'componentType': 5125, 'count': len(I), 'type': 'SCALAR'})
        meshes.append({'name': neu, 'primitives': [{'attributes': {'POSITION': len(acc) - 2}, 'indices': len(acc) - 1, 'material': mat, 'mode': 4}]})
        nodes.append({'name': neu, 'mesh': len(meshes) - 1})

    while len(blob) % 4: blob.append(0)
    j = {'asset': {'version': '2.0', 'generator': 'modell/teile.py'}, 'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}],
         'nodes': nodes, 'meshes': meshes, 'materials': materialien, 'accessors': acc, 'bufferViews': views,
         'buffers': [{'byteLength': len(blob)}]}
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    out = struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(blob)) + struct.pack('<II', len(js), 0x4E4F534A) + js \
        + struct.pack('<II', len(blob), 0x004E4942) + bytes(blob)
    open(ziel, 'wb').write(out)
    for neu, (_, stuecke) in aus.items():
        print(f'{neu:22} {sum(len(I) // 3 for _, I in stuecke):7} Dreiecke')
    # Selbstprüfung: keine Dreiecke verloren
    assert sum(len(I) for _, I in sum((s for _, s in aus.values()), [])) == sum(len(I) for _, _, I, _ in teile)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
