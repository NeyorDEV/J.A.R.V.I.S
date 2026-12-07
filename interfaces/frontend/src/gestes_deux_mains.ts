// Geste à deux mains pincées, commun aux vues 3D (échecs, maison, cortex, explorateur) : le centre des mains déplace le groupe,
// leur écartement le met à l'échelle, leur angle le fait tourner (autour de Y puis de X).
import * as THREE from "three";

export interface LimitesGeste {
  echelle: [min: number, max: number];
  pitch: [min: number, max: number];   // rotation autour de X, en radians
  apresZoom?: () => void;              // appelé après chaque changement d'échelle (la vue resynchronise sa cible de position)
}

/** Angle écoulé entre deux directions, ramené dans [-π, π]. */
function ecartAngle(avant: number, apres: number): number {
  let d = apres - avant;
  if (d > Math.PI) d -= Math.PI * 2;
  if (d < -Math.PI) d += Math.PI * 2;
  return d;
}

/** Applique au groupe le mouvement des deux mains entre l'image précédente (`avant0`, `avant1`, `ecartAvant`) et l'image courante (`p0`, `p1`). */
export function geste2Mains(groupe: THREE.Object3D, avant0: THREE.Vector3, avant1: THREE.Vector3, ecartAvant: number | null,
                            p0: THREE.Vector3, p1: THREE.Vector3, lim: LimitesGeste): void {
  // Translation de toute la scène avec le déplacement du point central
  const centreAvant = avant0.clone().add(avant1).multiplyScalar(0.5);
  const centre = p0.clone().add(p1).multiplyScalar(0.5);
  groupe.position.add(centre.sub(centreAvant));

  // Zoom / mise à l'échelle via la distance entre les mains
  if (ecartAvant && ecartAvant > 0.001) {
    groupe.scale.multiplyScalar(p0.distanceTo(p1) / ecartAvant);
    const s = THREE.MathUtils.clamp(groupe.scale.x, lim.echelle[0], lim.echelle[1]);
    groupe.scale.set(s, s, s);
    lim.apresZoom?.();
  }

  // Rotation horizontale (autour de Y, angle XZ) et verticale (autour de X, angle XY)
  const vAvant = avant1.clone().sub(avant0);
  const v = p1.clone().sub(p0);
  groupe.rotation.y += ecartAngle(Math.atan2(vAvant.z, vAvant.x), Math.atan2(v.z, v.x)) * 1.5;
  groupe.rotation.x -= ecartAngle(Math.atan2(vAvant.y, vAvant.x), Math.atan2(v.y, v.x)) * 1.2;
  groupe.rotation.x = THREE.MathUtils.clamp(groupe.rotation.x, lim.pitch[0], lim.pitch[1]);
}
