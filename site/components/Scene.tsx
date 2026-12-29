"use client";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Bloom, EffectComposer, Vignette } from "@react-three/postprocessing";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { sharkGeometry, whaleGeometry } from "@/lib/animals";
import { COMMITTED, type Day, LAST, META, type Run, at, clamp, mix, peak, signed } from "@/lib/replay";
import { FOG, backdrop, dots, line, rays, sea, seabed, swimmer, wake } from "@/lib/shaders";
import { useReplay } from "./ReplayProvider";

const DX = 0.15;                        // scene units per recorded frame
const SY = 0.062;                       // scene units per price tick
const FRAMES_PER_SECOND = 8;
const ROOM = 3.7;                       // tallest price range before the view zooms out
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Free GPU memory when a geometry or material is replaced. */
function useDisposable<T extends { dispose(): void }>(make: () => T, deps: unknown[]) {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const thing = useMemo(make, deps);
  useEffect(() => () => thing.dispose(), [thing]);
  return thing;
}
function cloud(points: number[], sizes: number[]) {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  g.setAttribute("aSize", new THREE.Float32BufferAttribute(sizes, 1));
  return g;
}
/** Repeatable scatter, so the same day always looks the same. */
function random(seed: number) {
  return () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
}

function Water() {
  const back = useDisposable(backdrop, []), floor = useDisposable(seabed, []);
  const beams = useMemo(() => [-9, -4.5, 0, 5, 9.5].map((x, i) => {
    const m = rays(); m.uniforms.uSeed.value = i * 1.7;
    return { x, m, w: 2.6 + (i % 3) * 1.4, z: -7 + (i % 2) * 4 };
  }), []);
  useEffect(() => () => beams.forEach(b => b.m.dispose()), [beams]);
  return <>
    <mesh material={back} frustumCulled={false} renderOrder={-10}><planeGeometry args={[2, 2]} /></mesh>
    <mesh material={floor} rotation-x={-Math.PI / 2} position={[0, -7.4, -9]}><planeGeometry args={[90, 40, 150, 70]} /></mesh>
    {beams.map((b, i) => <mesh key={i} material={b.m} position={[b.x, 3, b.z]} rotation-z={-0.24} renderOrder={-5}><planeGeometry args={[b.w, 22]} /></mesh>)}
  </>;
}

function Track({ run, day, rich }: { run: Run; day: Day; rich: boolean }) {
  const y = (p: number) => (p - run.arrival) * SY;

  const price = useDisposable(() => new THREE.TubeGeometry(
    new THREE.CatmullRomCurve3(run.mid.map((p, i) => new THREE.Vector3(i * DX, y(p), 0)), false, "centripetal"), 1600, 0.024, 6), [run]);
  const quiet = useDisposable(() => {
    const points: number[] = [], sizes: number[] = [];
    for (let t = 0; t <= LAST; t += 1.5) { points.push(t * DX, y(at(day.quiet, t)), 0); sizes.push(0.085); }
    return cloud(points, sizes);
  }, [run, day]);
  const sheet = useDisposable(() => {
    const rows = 10, position: number[] = [], v: number[] = [], index: number[] = [];
    run.mid.forEach((p, i) => {
      for (let r = 0; r <= rows; r++) { position.push(i * DX, mix(y(day.quiet[i]), y(p), r / rows), 0); v.push(r / rows); }
      if (i) for (let r = 0; r < rows; r++) { const a = (i - 1) * (rows + 1) + r, b = a + rows + 1; index.push(a, b, a + 1, a + 1, b, b + 1); }
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
    g.setAttribute("aV", new THREE.Float32BufferAttribute(v, 1));
    g.setIndex(index);
    return g;
  }, [run, day]);
  /* One speck for a fixed number of waiting lots, at its true price. */
  const orders = useDisposable(() => {
    const next = random(day.seed), points: number[] = [], sizes: number[] = [], lotsPerSpeck = rich ? 9 : 20;
    run.mid.forEach((p, i) => {
      for (const [side, bins] of [[1, run.asks[i]], [-1, run.bids[i]]] as const) bins.forEach((lots, b) => {
        const n = Math.floor(lots / lotsPerSpeck + next());
        for (let k = 0; k < n; k++) {
          points.push((i + next()) * DX, y(p + side * (b + next()) * META.binWidth), (next() + next() - 1) * 2.3);
          sizes.push(0.03 + next() * 0.035);
        }
      });
    });
    return cloud(points, sizes);
  }, [run, day, rich]);

  const priceSkin = useDisposable(() => line("#ffffff", 1.25), []), quietSkin = useDisposable(() => dots("#eafff8", 0.95), []);
  const sheetSkin = useDisposable(wake, []), orderSkin = useDisposable(() => dots("#8ff0dc", 0.62, 0.12), []);
  return <>
    <points geometry={orders} material={orderSkin} frustumCulled={false} renderOrder={1} />
    <mesh geometry={sheet} material={sheetSkin} frustumCulled={false} renderOrder={2} />
    <points geometry={quiet} material={quietSkin} frustumCulled={false} renderOrder={3} />
    <mesh geometry={price} material={priceSkin} frustumCulled={false} renderOrder={4} />
    <Pearls run={run} />
  </>;
}

/** Each of the whale's trades. Volume grows with the number of lots. */
function Pearls({ run }: { run: Run }) {
  const { clock } = useReplay(), mesh = useRef<THREE.InstancedMesh>(null), dummy = useMemo(() => new THREE.Object3D(), []);
  useFrame(() => {
    run.fills.forEach(([tick, lots, price], i) => {
      const age = clock.current - tick / META.step, span = sea.uSpan.value / DX;
      const grow = age < 0 ? 0 : (1 - Math.pow(1 - clamp(age / 2.5, 0, 1), 3)) * (1 + 0.7 * Math.exp(-age * 0.9)) * clamp((span - age) / (span * 0.4), 0, 1);
      dummy.position.set((tick / META.step) * DX, (price - run.arrival) * SY, 0.03);
      dummy.scale.setScalar(Math.max(1e-4, clamp(Math.cbrt(lots) * 0.031, 0.045, 0.2) * grow));
      dummy.scale.y /= mesh.current?.parent?.scale.y || 1;   // stay round when the view is squeezed
      dummy.updateMatrix(); mesh.current?.setMatrixAt(i, dummy.matrix);
    });
    if (mesh.current) mesh.current.instanceMatrix.needsUpdate = true;
  });
  return <instancedMesh key={run.fills.length} ref={mesh} args={[undefined, undefined, run.fills.length]} frustumCulled={false}>
    <sphereGeometry args={[1, 18, 14]} />
    <meshStandardMaterial color="#ffffff" emissive="#c8fff2" emissiveIntensity={0.55} roughness={0.25} />
  </instancedMesh>;
}

const CALM = new THREE.Color("#7fb3b8"), WARY = new THREE.Color("#e0a08c"), HOT = new THREE.Color("#ff5b3a");
function Shark({ n, run, whale }: { n: number; run: Run; whale: React.RefObject<THREE.Group | null> }) {
  const { clock, playing } = useReplay(), ref = useRef<THREE.Group>(null), near = useRef(0), heading = useRef(new THREE.Vector3(1, 0, 0));
  const geometry = useDisposable(sharkGeometry, []), skin = useDisposable(() => swimmer("z", 0.17, 6.2, { roughness: 0.5 }), []);
  const goal = useMemo(() => new THREE.Vector3(), []);
  useFrame((_, dt) => {
    if (!ref.current || !whale.current || !run.suspicion || !run.hunters) return;
    const i = clamp(Math.round(clock.current), 0, LAST), held = run.hunters[i][n] * run.side, on = held >= COMMITTED;
    const level = clamp(Math.abs(run.suspicion[i][n]) / run.scale, 0, 1), time = sea.uTime.value;
    near.current += ((on ? 1 : level * 0.72) - near.current) * (playing ? 1 - Math.exp(-dt * 1.8) : 1);
    const k = near.current, angle = time * (0.24 + 0.3 * k) + n * 2.1, wide = mix(1.5, 2.1, k);
    goal.set(
      whale.current.position.x - mix(8.2, 2.3, k) + Math.cos(angle) * wide - n * 0.5,
      whale.current.position.y + [-1.5, 1.05, -2.15][n] * mix(1.1, 0.8, k) + Math.sin(angle * 1.3) * 0.25,
      Math.sin(angle) * wide * 0.9 + 0.5);
    // Face along the loop, but always mostly forwards: the sea is moving past.
    heading.current.set(2.2, Math.cos(angle * 1.3) * 0.2, Math.cos(angle) * wide * 0.55).normalize();
    ref.current.position.lerp(goal, playing ? 1 - Math.exp(-dt * 3) : 1);
    ref.current.rotation.set(0, -Math.atan2(heading.current.z, heading.current.x), Math.asin(heading.current.y));
    skin.color.lerp(on ? HOT : level > 0.6 ? WARY : CALM, playing ? 1 - Math.exp(-dt * 4) : 1);
    skin.emissive.copy(skin.color).multiplyScalar(on ? 0.22 : 0.05);
  });
  return <group ref={ref} position={[-9, -1, 0]} scale={0.86}>
    <mesh geometry={geometry} material={skin} />
    {[1, -1].map(z => <mesh key={z} position={[0.72, 0.025, 0.1 * z]}><sphereGeometry args={[0.022, 12, 10]} /><meshStandardMaterial color="#04161c" roughness={0.15} /></mesh>)}
  </group>;
}

function Whale({ whale }: { whale: React.RefObject<THREE.Group | null> }) {
  const geometry = useDisposable(whaleGeometry, []), skin = useDisposable(() => swimmer("y", 0.13, 2.1, { roughness: 0.6 }), []);
  return <group ref={whale}>
    <mesh geometry={geometry} material={skin} />
    {[1, -1].map(z => <mesh key={z} position={[0.7, -0.035, 0.262 * z]}><sphereGeometry args={[0.022, 14, 12]} /><meshStandardMaterial color="#04161c" roughness={0.1} /></mesh>)}
  </group>;
}

interface Overlay { label: React.RefObject<HTMLDivElement | null>; tip: React.RefObject<HTMLDivElement | null> }

function World({ label, tip }: Overlay) {
  const { run, data, hunt, playing, speed, clock, finish } = useReplay();
  const { camera, size, gl, scene } = useThree(), wideView = size.width > 760;
  const track = useRef<THREE.Group>(null), whale = useRef<THREE.Group>(null), level = useRef<number | null>(null), zoom = useRef(1);
  const spot = useMemo(() => new THREE.Vector3(), []), hover = useRef<{ x: number; y: number } | null>(null);
  const ray = useMemo(() => ({ caster: new THREE.Raycaster(), point: new THREE.Vector2(), plane: new THREE.Plane(new THREE.Vector3(0, 0, 1), 0) }), []);

  useEffect(() => { level.current = null; }, [run]);
  useEffect(() => {
    sea.uDot.value = (gl.domElement.height / 2) / Math.tan(THREE.MathUtils.degToRad(18));
    sea.uSpan.value = wideView ? 17 : 8.5;
    // Haze starts behind the action however far back the camera sits.
    if (scene.fog instanceof THREE.Fog) { scene.fog.near = wideView ? 15 : 26; scene.fog.far = wideView ? 36 : 47; }
  }, [gl, scene, size, wideView]);
  // Centre the action in the open space between the title and the dock.
  useEffect(() => {
    const open = gl.domElement.closest("header")?.querySelector(".gap");
    if (!open || !(camera instanceof THREE.PerspectiveCamera)) return;
    const place = () => {
      const box = gl.domElement.getBoundingClientRect(), gap = open.getBoundingClientRect();
      const centre = gap.top + gap.height / 2 - box.top;
      camera.setViewOffset(size.width, size.height, 0, size.height / 2 - centre, size.width, size.height);
    };
    const watch = new ResizeObserver(place);
    watch.observe(open); place();
    return () => watch.disconnect();
  }, [gl, camera, size]);
  useEffect(() => {
    const host = gl.domElement.closest("header");
    if (!host) return;
    const move = (e: PointerEvent) => {
      const box = gl.domElement.getBoundingClientRect(), over = (e.target as Element).closest("[data-panel]");
      hover.current = over ? null : { x: (e.clientX - box.left) / box.width, y: (e.clientY - box.top) / box.height };
    };
    const leave = () => { hover.current = null; };
    host.addEventListener("pointermove", move); host.addEventListener("pointerleave", leave);
    return () => { host.removeEventListener("pointermove", move); host.removeEventListener("pointerleave", leave); };
  }, [gl]);

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.1);
    if (playing || !still()) sea.uTime.value += dt;
    if (playing && run) {
      clock.current = Math.min(LAST, clock.current + dt * FRAMES_PER_SECOND * speed);
      if (clock.current >= LAST) finish();
    }
    const t = clock.current, aim = hover.current;
    sea.uNow.value = t * DX;

    // The camera leans gently towards the pointer.
    const lean = aim && playing ? { x: aim.x - 0.5, y: aim.y - 0.5 } : { x: 0, y: 0 }, ease = 1 - Math.exp(-dt * 2);
    const home = wideView ? { x: 3.4, y: 1.5, z: 16.4 } : { x: 2.6, y: 1.6, z: 27 };
    camera.position.x += (home.x + lean.x * 1.8 - camera.position.x) * ease;
    camera.position.y += (home.y - lean.y * 1.1 - camera.position.y) * ease;
    camera.position.z += (home.z - camera.position.z) * ease;
    camera.lookAt(wideView ? -2.1 : 0.9, 0, 0);
    if (!run || !data || !track.current || !whale.current) return;

    const y = (p: number) => (p - run.arrival) * SY, now = y(at(run.mid, t)), calm = y(at(data.quiet, t));
    let low = Math.min(now, calm), high = Math.max(now, calm);
    for (let i = Math.max(0, Math.ceil(t - sea.uSpan.value / DX * 0.85)); i < t; i++) {
      low = Math.min(low, y(run.mid[i]), y(data.quiet[i])); high = Math.max(high, y(run.mid[i]), y(data.quiet[i]));
    }
    const fit = Math.min(1, ROOM / (high - low)), middle = (low + high) / 2, jump = level.current === null || !playing;
    const follow = jump ? 1 : 1 - Math.exp(-dt * 2.2);
    zoom.current += (fit - zoom.current) * follow;
    level.current = level.current === null ? middle : level.current + (middle - level.current) * follow;
    const k = zoom.current, screen = (v: number) => (v - level.current!) * k;
    track.current.scale.y = k;
    track.current.position.set(-t * DX, -level.current * k, 0);

    // The whale shrinks as it gets rid of its block.
    const length = 2.25 * (0.42 + 0.58 * Math.sqrt(at(run.left, t) / run.total)), slope = (k * (now - y(at(run.mid, Math.max(0, t - 8))))) / (8 * DX);
    const target = screen(now) + Math.sin(sea.uTime.value * 0.9) * 0.07;
    whale.current.scale.setScalar(length);
    whale.current.position.set(length * 0.97, playing ? mix(whale.current.position.y, target, 1 - Math.exp(-dt * 7)) : target, 0);
    whale.current.rotation.set(0.3 + Math.sin(sea.uTime.value * 0.5) * 0.06, -0.3, clamp(Math.atan(slope) * 0.4, -0.3, 0.3));

    if (label.current) {
      spot.set(0.25, screen(calm), 0).project(camera);
      const gap = Math.abs(calm - now) * k, show = gap > length * 0.42;
      label.current.style.opacity = show ? "1" : "0";
      label.current.style.transform = `translate(${(spot.x * 0.5 + 0.5) * size.width}px, ${(-spot.y * 0.5 + 0.5) * size.height}px) translateY(-50%)`;
    }
    if (tip.current) {
      let shown = false;
      if (aim) {
        ray.caster.setFromCamera(ray.point.set(aim.x * 2 - 1, 1 - aim.y * 2), camera);
        const hit = ray.caster.ray.intersectPlane(ray.plane, spot), i = hit ? Math.round(t + hit.x / DX) : -1;
        const near = hit && Math.abs(hit.y - screen(y(run.mid[clamp(i, 0, LAST)]))) < 3;
        if (hit && near && hit.x < 0 && i >= 0 && hit.x > -sea.uSpan.value) {
          shown = true;
          const rows = [["Price", (run.mid[i] / 100).toFixed(2)], ["Without the whale", (data.quiet[i] / 100).toFixed(2)],
            ["Whale moved it", `${signed(run.side * (run.mid[i] - data.quiet[i]))} bp`], ["Left to trade", `${run.left[i].toLocaleString("en")} lots`]];
          if (run.suspicion) rows.push(["Suspicion", `${Math.round(100 * Math.min(1, peak(run.suspicion[i]) / run.scale))}%`]);
          tip.current.replaceChildren(...rows.map(([name, value]) => {
            const row = document.createElement("div"), b = document.createElement("b");
            b.textContent = value; row.append(name, b); return row;
          }));
          const px = aim.x * size.width, py = aim.y * size.height, w = tip.current.offsetWidth;
          tip.current.style.transform = `translate(${px + w + 24 > size.width ? px - w - 16 : px + 16}px, ${Math.max(8, py - tip.current.offsetHeight - 14)}px)`;
        }
      }
      tip.current.style.opacity = shown ? "1" : "0";
    }
  });

  return <>
    <Water />
    <group ref={track}>{run && data && <Track run={run} day={data} rich={wideView} />}</group>
    {run && <Whale whale={whale} />}
    {run && hunt && run.suspicion && [0, 1, 2].map(n => <Shark key={n} n={n} run={run} whale={whale} />)}
    {wideView && <EffectComposer multisampling={4}>
      <Bloom mipmapBlur intensity={0.42} luminanceThreshold={0.88} luminanceSmoothing={0.2} radius={0.6} />
      <Vignette offset={0.28} darkness={0.5} />
    </EffectComposer>}
  </>;
}

export default function Scene({ visible, ...overlay }: Overlay & { visible: boolean }) {
  return <Canvas flat dpr={[1, 1.75]} frameloop={visible ? "always" : "never"} gl={{ antialias: true, powerPreference: "high-performance" }}
    camera={{ fov: 36, near: 0.1, far: 80, position: [3.4, 1.5, 16.4] }}>
    <fog attach="fog" args={[FOG, 15, 36]} />
    <hemisphereLight args={["#e6fffa", "#4fa6aa", 2.3]} />
    <directionalLight position={[4, 7, 9]} intensity={2.3} color="#f4fff9" />
    <directionalLight position={[-6, 2, -4]} intensity={0.6} color="#6fe0d4" />
    <World {...overlay} />
  </Canvas>;
}
