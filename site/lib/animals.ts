import * as THREE from "three";

/* Animals are built from rings of points, so no model files are needed.
   Every animal is 2 units long, nose at x = 1, up is +y. */

type Stop = [x: number, top: number, bottom: number, width: number];
type Paint = (x: number, height: number, angle: number) => THREE.Color;
type Station = [s: number, lead: number, trail: number];

class Skin {
  positions: number[] = []; colors: number[] = []; index: number[] = [];

  private ring(points: THREE.Vector3[], colors: THREE.Color[], join: boolean) {
    const n = points.length, start = this.positions.length / 3;
    points.forEach((p, i) => { this.positions.push(p.x, p.y, p.z); this.colors.push(colors[i].r, colors[i].g, colors[i].b); });
    if (!join) return;
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n, a = start - n + i, b = start - n + j, c = start + i, d = start + j;
      this.index.push(a, c, b, b, c, d);
    }
  }

  body(stops: Stop[], paint: Paint, rings = 90, sides = 56) {
    const upper = new THREE.CatmullRomCurve3(stops.map(s => new THREE.Vector3(s[0], s[1], s[2])), false, "centripetal");
    const wide = new THREE.CatmullRomCurve3(stops.map(s => new THREE.Vector3(s[0], s[3], 0)), false, "centripetal");
    for (let r = 0; r <= rings; r++) {
      const a = upper.getPoint(r / rings), w = wide.getPoint(r / rings), points: THREE.Vector3[] = [], colors: THREE.Color[] = [];
      for (let k = 0; k < sides; k++) {
        const angle = (k / sides) * Math.PI * 2, s = Math.sin(angle);
        points.push(new THREE.Vector3(a.x, s > 0 ? a.y * s : -a.z * s, w.y * Math.cos(angle)));
        colors.push(paint(a.x, s, angle));
      }
      this.ring(points, colors, r > 0);
    }
    return this;
  }

  fin(root: [number, number, number], span: [number, number, number], flat: [number, number, number],
    stations: Station[], thick: number, color: THREE.Color, tip = color) {
    const o = new THREE.Vector3(...root), d = new THREE.Vector3(...span), n = new THREE.Vector3(...flat).normalize();
    const edge = new THREE.CatmullRomCurve3(stations.map(s => new THREE.Vector3(...s)), false, "centripetal");
    const flip = new THREE.Vector3(1, 0, 0).cross(n).dot(d) > 0, rings = 14, sides = 14;
    for (let r = 0; r <= rings; r++) {
      const e = edge.getPoint(r / rings), mid = (e.y + e.z) / 2, half = Math.max(0.002, (e.y - e.z) / 2);
      const centre = o.clone().addScaledVector(d, e.x), points: THREE.Vector3[] = [];
      for (let k = 0; k < sides; k++) {
        const angle = (k / sides) * Math.PI * 2 * (flip ? 1 : -1);
        points.push(centre.clone().addScaledVector(n, Math.sin(angle) * thick * (1 - 0.85 * e.x)).add(new THREE.Vector3(mid + Math.cos(angle) * half, 0, 0)));
      }
      const shade = color.clone().lerp(tip, e.x);
      this.ring(points, points.map(() => shade), r > 0);
    }
    return this;
  }

  build() {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(this.positions, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(this.colors, 3));
    g.setIndex(this.index);
    g.computeVertexNormals();
    return g;
  }
}

const smooth = THREE.MathUtils.smoothstep;

export function whaleGeometry() {
  const back = new THREE.Color("#5d97a5"), side = new THREE.Color("#a9cdd0"), belly = new THREE.Color("#f6faf6"), groove = new THREE.Color("#9fbfc0");
  const skin = new Skin().body([
    [-1, .03, -.03, .028], [-.82, .07, -.065, .06], [-.52, .16, -.16, .15], [-.16, .265, -.27, .26],
    [.2, .31, -.335, .32], [.5, .295, -.33, .315], [.75, .225, -.26, .255], [.92, .125, -.165, .165], [.985, .05, -.07, .07], [1, .008, -.012, .01],
  ], (x, h, angle) => {
    const c = back.clone().lerp(side, 1 - smooth(h, -.05, .75)).lerp(belly, 1 - smooth(h, -.5, .02));
    if (h < -.18 && x > -.05) c.lerp(groove, .75 * Math.pow(Math.abs(Math.sin(angle * 11)), 5) * smooth(x, -.05, .15) * (1 - smooth(x, .86, .97)));
    return c;
  });
  for (const z of [1, -1]) {
    skin.fin([-.965, 0, 0], [0, .05, .5 * z], [0, 1, 0], [[0, .1, -.05], [.3, .03, -.12], [.7, -.13, -.23], [1, -.33, -.35]], .028, back, side);
    skin.fin([.4, -.17, .24 * z], [-.12, -.27, .42 * z], [.1, 1, .35 * z], [[0, .1, -.1], [.35, .08, -.12], [.75, -.02, -.15], [.93, -.1, -.165], [1, -.145, -.16]], .032, back, side);
  }
  return skin.fin([-.4, .175, 0], [0, .1, 0], [0, 0, 1], [[0, .09, -.07], [.6, 0, -.08], [1, -.08, -.1]], .02, back).build();
}

export function sharkGeometry() {
  // Shades only; the live colour comes from the material, so it can heat up.
  const top = new THREE.Color(.62, .62, .62), low = new THREE.Color(1.5, 1.5, 1.5);
  const skin = new Skin().body([
    [-1, .025, -.025, .02], [-.72, .055, -.05, .045], [-.3, .125, -.115, .105], [.1, .175, -.155, .15],
    [.4, .165, -.145, .15], [.7, .105, -.1, .115], [.9, .05, -.05, .065], [1, .008, -.008, .01],
  ], (_, h) => top.clone().lerp(low, 1 - smooth(h, -.35, -.02)), 60, 36);
  skin.fin([-.96, 0, 0], [0, .38, 0], [0, 0, 1], [[0, .09, -.05], [.5, -.09, -.18], [1, -.29, -.31]], .018, top);
  skin.fin([-.96, 0, 0], [0, -.22, 0], [0, 0, 1], [[0, .08, -.05], [.5, -.04, -.12], [1, -.17, -.19]], .018, top);
  skin.fin([.12, .15, 0], [0, .27, 0], [0, 0, 1], [[0, .15, -.13], [.5, .01, -.14], [1, -.15, -.18]], .022, top);
  for (const z of [1, -1]) skin.fin([.32, -.07, .1 * z], [-.12, -.12, .38 * z], [0, 1, .2 * z], [[0, .11, -.09], [.5, .02, -.1], [1, -.13, -.15]], .018, top);
  return skin.build();
}
