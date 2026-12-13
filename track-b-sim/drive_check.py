"""Screen the CAD triangle meshes of distinct links on recorded simulation frames."""
import json
from itertools import combinations

import fcl
import mujoco as mj
import numpy as np
from drive import OUT
from drive_eval import repertoire
from walk import CAD


def main():
    m = mj.MjModel.from_xml_path(str(CAD/"crabby.xml"))
    d = mj.MjData(m)
    parts = []
    for i, mesh in enumerate(m.geom_dataid):
        if m.geom_type[i] != mj.mjtGeom.mjGEOM_MESH:
            continue
        a, b = m.mesh_vertadr[mesh], m.mesh_faceadr[mesh]
        v = m.mesh_vert[a:a+m.mesh_vertnum[mesh]].astype(float)*1000
        faces = m.mesh_face[b:b+m.mesh_facenum[mesh]]
        obj = fcl.BVHModel()
        obj.beginModel(len(faces),len(v))
        obj.addSubModel(v,faces)
        obj.endModel()
        parts.append((i,fcl.CollisionObject(obj),v.mean(0),abs(v-v.mean(0)).max(0)))
    ids, objects, center, radius = zip(*parts)
    pairs = np.array([(i,j) for i,j in combinations(range(len(parts)),2)
                      if m.geom_bodyid[ids[i]] != m.geom_bodyid[ids[j]]])
    a,b = pairs.T
    hits, count = {}, 0
    for name in repertoire():
        for f,q in enumerate(np.load(OUT/f"{name}.npz")["qpos"]):
            d.qpos[:] = q
            mj.mj_forward(m,d)
            rot = d.geom_xmat[list(ids)].reshape(-1,3,3)
            pos = d.geom_xpos[list(ids)]*1000
            c = np.einsum("ijk,ik->ij",rot,center)+pos
            r = np.einsum("ijk,ik->ij",abs(rot),radius)
            near = pairs[np.all(abs(c[a]-c[b]) <= r[a]+r[b],axis=1)]
            for i in np.unique(near):
                objects[i].setTransform(fcl.Transform(rot[i],pos[i]))
            for i,j in near:
                if fcl.collide(objects[i],objects[j],fcl.CollisionRequest(),fcl.CollisionResult()):
                    pair = " / ".join(m.body(m.geom_bodyid[ids[k]]).name for k in (i,j))
                    hits.setdefault(pair,[name,f])
            count += 1
    print(count,hits)
    (OUT/"cad_check.json").write_text(json.dumps(dict(frames=count,hits=hits),indent=2))


if __name__ == "__main__":
    main()
