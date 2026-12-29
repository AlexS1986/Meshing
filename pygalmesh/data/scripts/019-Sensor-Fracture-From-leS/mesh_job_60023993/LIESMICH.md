# Textausgaben von Job 60023993 (`mesh-les-frac`, Netz `medium` der Probe JM-25-77, 29.12.2026)

Zustand laut `sacct`: COMPLETED, Exit 0:0, Laufzeit 00:13:39, 32 Kerne auf `mpqc0001` (Partition
`mem`), Konto `p0023647`, 7,3 Kernstunden. Fehlerdatei `mesh-les-frac.err.60023993`: 0 Bytes.

Skript und Config unverändert aus 016 (`ONLY_MESH=1 submit_fracture_pipeline_CLUSTER.sh
config-fracture-JM-25-77-medium.json`, Stand `83c21bd`).

## Netz (bleibt auf dem Cluster, nicht im Repo)

`$HPC_SCRATCH/pygalmesh/data/resources/generated_meshes/JM-25-77/leS-reduce-4/JM-25-77_les_fracture_medium_segmented/`

| Datei | Bytes | SHA-256 |
|---|---|---|
| `subvolume_x0_y0/dlfx_mesh.h5` | 99 520 000 | `69bf94f91c43b3addb0560b6d1543c778e8cbabea4f47219b8031205e5d38e99` |
| `subvolume_x0_y0/dlfx_mesh.xdmf` | 584 | `975bef1df4439fef14a0ca4263e2eb5433f6b9ecabe4219b09e40ee87f15ab8b` |
| `config.json` | 11 847 | `9646a94d0c13cf2fc645d2de7d446ccdf77018aff9bd4221522d0cddcbc98e60` |

628 521 Knoten, 2 638 437 Tetraeder. Quader x −23,714…23,781, y −0,401…20,240, z −0,401…15,164 mm.
Der Scratch wird nach einigen Wochen geleert; das Netz dann mit demselben Job neu erzeugen und die
Prüfsumme vergleichen.

## Dateien hier

Kopiert am 29.12.2026 mit `rsync` vom Scratch. Umbenannt, weil das Repo die Namen der Pipeline
ignoriert (`mesh*.txt`, `volume*.txt`, `*.quality.txt`, `*.topology.txt`, `metadata.json`).

| hier | auf dem Cluster |
|---|---|
| `job_mesh-les-frac.out.60023993.txt` | `016-Fracture-From-leS/mesh-les-frac.out.60023993` |
| `config_archiv.json` | `config.json` im Netzarchiv |
| `metadata_pipeline.json`, `segmented_3D_volume.json` | `016-…/JM-25-77_les_fracture_medium_segmented/metadata.json`, `…_3D/segmented_3D_volume.json` |
| `reports/bericht_mesh_quality.txt` | `…/subvolume_x0_y0/mesh.quality.txt` |
| `reports/bericht_mesh_topology.txt` | `…/mesh.topology.txt` |
| `reports/bericht_mesh_sdf_surface_topology.txt` | `…/mesh_sdf_surface.topology.txt` |
| `reports/bericht_mesh_snap_boundary.txt` | `…/mesh.snap_boundary.txt` |
| `reports/bericht_mesh_tetgen_log.txt` | `…/mesh.tetgen.log` |
| `reports/bericht_volume_*.txt` | `…/volume_topology.txt`, `volume_external_shell.txt`, `volume_mirrored_x1.txt` |
| `netzpruefung_60023993.json`, `netzpruefung_60023993.stdout.txt` | Ausgabe von `../check_mesh_h.py <dlfx_mesh.h5> --eps 1.03206` (Stand `b52413d`), gerechnet im Cluster-Container auf dem Login-Knoten |
