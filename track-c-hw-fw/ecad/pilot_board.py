"""Use KiCad Python on a disposable copy made by pilot.py."""
import sys
from pathlib import Path
import pcbnew as pcb

here = Path.cwd()
path = here / 'crabby.kicad_pcb'
if here == Path(__file__).resolve().parent or not here.name.startswith('pilot-'):
    raise RuntimeError('Expected disposable pilot project')
board = pcb.LoadBoard(str(path))
if sys.argv[1] == 'drill':
    name = 'XT30UPB-M_1.90'
    fp = board.FindFootprintByReference('J4')
    old = 'Connector_AMASS:AMASS_XT30UPB-M_1x02_P5.0mm_Vertical'
    lib = pcb.FootprintLoad(str(Path(sys.argv[2]) / 'Connector_AMASS.pretty'),
                            old.split(':')[1])
    for part in (fp, lib):
        part.SetFPID(pcb.LIB_ID('CRABBY', name))
        assert len(list(part.Pads())) == 2
        for pad in part.Pads():
            assert pad.GetDrillSize().x == pcb.FromMM(1.8)
            pad.SetDrillSize(pcb.VECTOR2I_MM(1.9, 1.9))
    lib.Models()[0].m_Filename = "${KIPRJMOD}/CRABBY.3dshapes/J4_envelope.step"
    pcb.FootprintSave(str(here / 'CRABBY.pretty'), lib)
    for file in ('crabby.kicad_sch', 'bom.csv'):
        f = here / file
        data = f.read_bytes()
        assert data.count(old.encode()) == 1
        f.write_bytes(data.replace(old.encode(), ('CRABBY:' + name).encode()))
    pcb.SaveBoard(str(path), board)
elif sys.argv[1] == 'stencil':
    # Export only F.Paste from this stencil mask. No copper or drill changes.
    for ref in sys.argv[2:]:
        for pad in board.FindFootprintByReference(ref).Pads():
            layers = pad.GetLayerSet()
            layers.RemoveLayer(pcb.F_Paste)
            pad.SetLayerSet(layers)
    pcb.SaveBoard(str(here / 'stencil.kicad_pcb'), board)
