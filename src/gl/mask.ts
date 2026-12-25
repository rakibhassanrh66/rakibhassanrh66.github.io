import * as THREE from 'three';

/**
 * Security face shield: a curved black visor with binary code falling inside it.
 * Units match the portrait plane, with the origin at the middle of the face.
 */
const HALF_W = 0.383;
const HALF_H = 0.472;
const RINGS = 48;
const SEGMENTS = 192;

/** Outline in unit space: broad at the brow, tapering to a cut chin. */
function outline(a: number) {
  const c = Math.cos(a), s = Math.sin(a);
  const r = Math.pow(Math.pow(Math.abs(c), 3.4) + Math.pow(Math.abs(s), 3.4), -1 / 3.4);
  const y = r * s;
  const taper = y < 0 ? 1 - 0.4 * Math.pow(-y, 1.7) : 1 - 0.1 * y * y;
  return new THREE.Vector2(r * c * taper, y);
}

/** Wraps the flat outline around the face. The centre ridge gives it a planed look. */
function wrap(x: number, y: number, lift = 0) {
  const px = x * HALF_W, py = y * HALF_H;
  const ridge = 0.022 * (1 - Math.min(1, Math.abs(x) * 2.4)) * (y < 0.1 ? 1 : Math.max(0, 1 - (y - 0.1) * 2));
  return new THREE.Vector3(px, py, 0.15 - 0.26 * x * x - 0.07 * y * y + ridge + lift);
}

function plate(rings: number, segments: number, from = 0, to = 1, lift = 0) {
  const pos: number[] = [], uv: number[] = [], index: number[] = [];
  for (let r = 0; r <= rings; r++)
    for (let s = 0; s <= segments; s++) {
      const o = outline((s / segments) * Math.PI * 2).multiplyScalar(from + (to - from) * (r / rings));
      pos.push(...wrap(o.x, o.y, lift).toArray());
      uv.push(o.x * 0.5 + 0.5, o.y * 0.5 + 0.5);
    }
  const w = segments + 1;
  for (let r = 0; r < rings; r++)
    for (let s = 0; s < segments; s++) {
      const a = r * w + s;
      index.push(a, a + w, a + 1, a + 1, a + w, a + w + 1);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(index);
  g.computeVertexNormals();
  return g;
}

/** Two-glyph atlas, "0" on the left half and "1" on the right. Shared with the background rain. */
export function digitAtlas() {
  const c = Object.assign(document.createElement('canvas'), { width: 128, height: 64 });
  const x = c.getContext('2d')!;
  x.fillStyle = '#000'; x.fillRect(0, 0, 128, 64);
  x.fillStyle = '#fff'; x.textAlign = 'center'; x.textBaseline = 'middle';
  x.font = '700 58px Consolas, "Courier New", monospace';
  x.fillText('0', 32, 35); x.fillText('1', 96, 35);
  const t = new THREE.CanvasTexture(c);
  t.generateMipmaps = false;
  t.minFilter = THREE.LinearFilter;
  return t;
}

/** Status text on the glass, drawn once. */
function readout() {
  const c = Object.assign(document.createElement('canvas'), { width: 1024, height: 1280 });
  const x = c.getContext('2d')!;
  x.fillStyle = '#000'; x.fillRect(0, 0, 1024, 1280);
  x.fillStyle = x.strokeStyle = '#fff'; x.textAlign = 'center';
  x.font = '700 40px Consolas, monospace';
  x.fillText('ZERO TRUST', 512, 250);
  x.font = '700 26px Consolas, monospace';
  x.fillText('DEFAULT DENY', 512, 288);
  x.lineWidth = 5;
  for (const side of [-1, 1]) {
    x.beginPath(); x.moveTo(512 + side * 330, 470); x.lineTo(512 + side * 390, 470); x.lineTo(512 + side * 390, 540); x.stroke();
    x.beginPath(); x.moveTo(512 + side * 390, 690); x.lineTo(512 + side * 390, 760); x.lineTo(512 + side * 330, 760); x.stroke();
  }
  return new THREE.CanvasTexture(c);
}

export const RAIN = /* glsl */ `
float rainHash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
/* x: brightness of the digit, y: 1 near the head of a drop */
vec2 binaryRain(sampler2D atlas, vec2 uv, vec2 grid, float t) {
  vec2 cell = floor(uv * grid), f = fract(uv * grid);
  float seed = rainHash(vec2(cell.x, 7.0));
  float fall = fract(cell.y / grid.y * (0.7 + seed * 0.8) + t * (0.10 + 0.16 * seed) + seed * 9.0);
  float trail = pow(fall, 3.2);
  float digit = step(0.5, rainHash(cell + floor(t * (1.0 + 5.0 * rainHash(cell)))));
  float ink = texture2D(atlas, vec2((f.x * 0.8 + 0.1 + digit) * 0.5, f.y)).r;
  return vec2(ink * trail, smoothstep(0.93, 1.0, fall));
}`;

export function buildMask(atlas: THREE.Texture) {
  const group = new THREE.Group();
  const hud = readout();
  const time = { value: 0 };

  const glass = new THREE.MeshPhysicalMaterial({
    color: '#04090b', roughness: 0.13, metalness: 0.35, clearcoat: 1, clearcoatRoughness: 0.04, side: THREE.DoubleSide, envMapIntensity: 0.9,
  });
  glass.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { uTime: time, uAtlas: { value: atlas }, uHud: { value: hud } });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vP;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvP = uv;');
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec2 vP; uniform float uTime; uniform sampler2D uAtlas, uHud;\n${RAIN}`)
      .replace('#include <emissivemap_fragment>', /* glsl */ `
        vec3 cyan = vec3(0.0, 0.78, 0.87);
        vec2 near = binaryRain(uAtlas, vP, vec2(34.0, 30.0), uTime);
        vec2 far = binaryRain(uAtlas, vP + 0.37, vec2(62.0, 54.0), uTime * 0.7);
        float eyes = exp(-pow((vP.y - 0.56) / 0.1, 2.0));
        vec3 glow = cyan * near.x * 1.5 + vec3(0.75, 1.0, 1.0) * near.x * near.y * 1.6 + cyan * far.x * 0.3;
        glow *= 1.0 - 0.72 * eyes;
        glow *= 1.0 - 0.9 * smoothstep(0.05, 0.02, abs(vP.y - 0.79)) * smoothstep(0.17, 0.13, abs(vP.x - 0.5));
        float sweep = 0.56 + 0.3 * sin(uTime * 0.8);
        glow += cyan * (exp(-pow((vP.y - sweep) / 0.004, 2.0)) * 1.5 + exp(-pow((vP.y - sweep) / 0.04, 2.0)) * 0.12) * smoothstep(0.0, 0.2, vP.x) * smoothstep(1.0, 0.8, vP.x);
        glow += cyan * texture2D(uHud, vP).r * 1.3;
        totalEmissiveRadiance += glow;`);
  };
  group.add(new THREE.Mesh(plate(RINGS, SEGMENTS), glass));

  const frame = new THREE.MeshStandardMaterial({ color: '#20292d', metalness: 0.9, roughness: 0.36, side: THREE.DoubleSide });
  const light = new THREE.MeshBasicMaterial({ color: '#00d5e2' });
  const edge = (k: number, lift: number) =>
    new THREE.CatmullRomCurve3([...Array(128).keys()].map((i) => { const o = outline((i / 128) * Math.PI * 2).multiplyScalar(k); return wrap(o.x, o.y, lift); }), true);
  group.add(new THREE.Mesh(new THREE.TubeGeometry(edge(1.005, 0), 320, 0.017, 12, true), frame));
  group.add(new THREE.Mesh(new THREE.TubeGeometry(edge(0.965, 0.006), 320, 0.0028, 6, true), light));

  // Temple modules with status lights, and filter slots at the jaw.
  for (const side of [-1, 1]) {
    const pod = new THREE.Mesh(new THREE.BoxGeometry(0.036, 0.17, 0.15), frame);
    pod.position.set(side * 0.392, 0.05, -0.14);
    const led = new THREE.Mesh(new THREE.BoxGeometry(0.005, 0.09, 0.012), light);
    led.position.set(side * 0.412, 0.05, -0.09);
    group.add(pod, led);
    for (let i = 0; i < 4; i++) {
      const at = wrap(side * (0.24 + i * 0.075), -0.72 + i * 0.05, 0.004);
      const slot = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.075, 0.012), frame);
      slot.position.copy(at);
      slot.rotation.z = side * -0.35;
      group.add(slot);
    }
  }

  // Scanning outline shown while the mask itself is hidden.
  const wireMaterial = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { uTime: time, uOpacity: { value: 1 }, uColor: { value: new THREE.Color() } },
    vertexShader: `varying vec3 vP; void main() { vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `varying vec3 vP; uniform float uTime, uOpacity; uniform vec3 uColor;
      void main() { float scan = pow(fract(-vP.y * 0.8 - uTime * 0.25), 9.0); gl_FragColor = vec4(uColor, scan * 0.5 * uOpacity); }`,
  });
  const cage = plate(12, 40, 0.12, 1.02, 0.01);
  const wire = new THREE.LineSegments(new THREE.WireframeGeometry(cage), wireMaterial);
  cage.dispose();

  const dispose = () => {
    group.traverse((o) => o instanceof THREE.Mesh && o.geometry.dispose());
    [glass, frame, light, wireMaterial].forEach((m) => m.dispose());
    wire.geometry.dispose();
    hud.dispose();
  };
  return { group, wire, wireMaterial, time, dispose };
}
