import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { FluidMask, ScreenPass, screenMaterial } from './FluidMask';
import { buildMask, digitAtlas, RAIN } from './mask';

const PORTRAIT_ASPECT = 706 / 900;
const PLANE_H = 2.75;
const CAMERA_Z = 1 / Math.tan(THREE.MathUtils.degToRad(15)); // 2 world units fill the height

const THEMES = {
  light: { bg: '#e9eef0', line: '#b9c7cc', inkBg: '#d5dfe2', inkLine: '#0fa3ad', wire: '#0b1418' },
  dark: { bg: '#1b2b32', line: '#33505a', inkBg: '#0f1c21', inkLine: '#00e5f0', wire: '#9fe9ee' },
};
export type StageTheme = keyof typeof THEMES;

const PORTRAIT_VERT = /* glsl */ `
uniform sampler2D uDepth;
varying vec2 vUv;
void main() {
  vUv = uv;
  vec3 p = position;
  p.z += (texture2D(uDepth, uv).r - 0.55) * 0.55;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
}`;

const PORTRAIT_FRAG = /* glsl */ `
uniform sampler2D uMap, uDepth;
uniform vec2 uLight;
uniform vec3 uTint;
varying vec2 vUv;
void main() {
  vec4 t = texture2D(uMap, vUv);
  vec2 e = vec2(1.0 / 353.0, 1.0 / 450.0);
  vec2 slope = vec2(
    texture2D(uDepth, vUv + vec2(e.x, 0.0)).r - texture2D(uDepth, vUv - vec2(e.x, 0.0)).r,
    texture2D(uDepth, vUv + vec2(0.0, e.y)).r - texture2D(uDepth, vUv - vec2(0.0, e.y)).r);
  vec3 n = normalize(vec3(-slope * 14.0, 1.0));
  float rim = max(dot(n, normalize(vec3(uLight, 0.35))), 0.0);
  vec3 c = t.rgb + uTint * pow(rim, 3.0) * 0.012 + t.rgb * rim * 0.12;
  float a = t.a * (1.0 - smoothstep(0.978, 0.99, vUv.x));
  gl_FragColor = vec4(c, a);
}`;

const COMPOSITE = /* glsl */ `
varying vec2 vUv;
uniform sampler2D uPortrait, uMask, uInk, uAtlas;
uniform float uAspect, uTime, uWipe, uIntensity, uFilter, uReveal, uStill;
uniform vec2 uPointer;
uniform vec3 uBg, uLine, uInkBg, uInkLine, uDuoDark, uDuoLight;

${RAIN}
void main() {
  vec4 face = texture2D(uPortrait, vUv);
  vec4 suit = texture2D(uMask, vUv);
  suit.rgb = suit.rgb / (1.0 + max(suit.rgb - 0.8, 0.0)); // soft shoulder on highlights

  if (uStill > 0.5) { // transparent stills: 1 = suited portrait, 2 = helmet alone
    vec4 s = uStill > 1.5 ? suit : vec4(face.rgb * (1.0 - suit.a) + suit.rgb, face.a + suit.a * (1.0 - face.a));
    gl_FragColor = vec4(s.a > 0.0 ? s.rgb / s.a : vec3(0.0), s.a);
    gl_FragColor = linearToOutputTexel(gl_FragColor);
    return;
  }

  // Quiet binary rain behind the portrait; it brightens near the pointer and inside the fluid.
  vec2 p = vec2(vUv.x * uAspect, vUv.y);
  float near = exp(-dot(p - uPointer, p - uPointer) * 5.0);
  float cells = max(26.0, 40.0 / max(uAspect, 0.8));
  vec2 rain = binaryRain(uAtlas, p, vec2(cells * 1.35, cells), uTime);

  // Liquid edge: threshold the ink, anti-aliased in screen space.
  float ink = texture2D(uInk, vUv).r;
  float aa = max(fwidth(ink), 0.004);
  float liquid = smoothstep(0.34 - aa, 0.34 + aa, ink);
  float edge = liquid * (1.0 - smoothstep(0.34 + aa, 0.34 + aa * 3.0, ink));
  liquid *= uIntensity;
  float front = vUv.y + sin(vUv.x * 3.14159) * sin(uWipe * 3.14159) * 0.2;
  float wipe = smoothstep(-0.002, 0.002, uWipe * 1.02 - (1.0 - front)) * step(0.001, uWipe);
  float show = max(liquid, wipe);

  vec3 bg = mix(uBg, uLine, rain.x * (0.75 + near) * uReveal);
  vec3 bgInk = mix(uInkBg, uInkLine, min(rain.x * (0.5 + 0.5 * rain.y + near * 0.3), 1.0));
  bg = mix(bg, bgInk, show);

  vec3 base = bg * (1.0 - face.a) + face.rgb;
  vec3 suited = base * (1.0 - suit.a) + suit.rgb;
  vec3 c = mix(base, suited, show);
  c = mix(c, uInkLine, edge * uIntensity * 0.65 * (1.0 - wipe));

  // Duotone used while the hero folds into a framed picture.
  float l = pow(dot(c, vec3(0.2126, 0.7152, 0.0722)), 0.6);
  c = mix(c, mix(uDuoDark, uDuoLight, l), uFilter);
  gl_FragColor = vec4(c, 1.0);
  gl_FragColor = linearToOutputTexel(gl_FragColor);
}`;

export class PortraitStage {
  /** Values animated from outside by GSAP. */
  readonly state = { wipe: 0, intensity: 1, filter: 0, reveal: 0 };
  readonly canvas: HTMLCanvasElement;
  private renderer: THREE.WebGLRenderer;
  private pass: ScreenPass;
  private fluid: FluidMask;
  private camera = new THREE.PerspectiveCamera(30, 1, 0.1, 20);
  private faceScene = new THREE.Scene();
  private suitScene = new THREE.Scene();
  private rigs = [new THREE.Group(), new THREE.Group()];
  private atlas = digitAtlas();
  private mask = buildMask(this.atlas);
  private portrait: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  private faceTarget: THREE.WebGLRenderTarget;
  private suitTarget: THREE.WebGLRenderTarget;
  private env: THREE.WebGLRenderTarget;
  private composite: THREE.ShaderMaterial;
  private pointer = new THREE.Vector2(0.5, 0.5);
  private look = new THREE.Vector2();
  private lastInput = -Infinity;
  private idling = false;
  private visible = true;
  private frame = 0;
  private clock = 0;
  private then = 0;
  private slow = 0;
  private dpr: number;
  private observer: IntersectionObserver;
  private resizer: ResizeObserver;

  static async create(host: HTMLElement, theme: StageTheme, reduced: boolean) {
    const loader = new THREE.TextureLoader();
    const [map, depth] = await Promise.all([
      loader.loadAsync('/images/portrait-cut.webp'),
      loader.loadAsync('/images/portrait-depth.webp'),
    ]);
    map.colorSpace = THREE.SRGBColorSpace;
    return new PortraitStage(host, map, depth, theme, reduced);
  }

  private constructor(private host: HTMLElement, map: THREE.Texture, depth: THREE.Texture, theme: StageTheme, private reduced: boolean) {
    this.renderer = new THREE.WebGLRenderer({ alpha: true, antialias: false, premultipliedAlpha: false, powerPreference: 'high-performance' });
    this.renderer.setClearColor(0x000000, 0);
    this.canvas = this.renderer.domElement;
    this.dpr = Math.min(devicePixelRatio, 2);
    this.pass = new ScreenPass(this.renderer);
    this.fluid = new FluidMask(this.pass);
    const target = () => new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, samples: 4 });
    this.faceTarget = target();
    this.suitTarget = target();

    this.portrait = new THREE.Mesh(
      new THREE.PlaneGeometry(PLANE_H * PORTRAIT_ASPECT, PLANE_H, 110, 140),
      new THREE.ShaderMaterial({
        transparent: true, vertexShader: PORTRAIT_VERT, fragmentShader: PORTRAIT_FRAG,
        uniforms: { uMap: { value: map }, uDepth: { value: depth }, uLight: { value: this.look }, uTint: { value: new THREE.Color('#00e5f0') } },
      }),
    );
    this.portrait.position.x = 0.05 * PLANE_H * PORTRAIT_ASPECT;
    this.rigs[0].add(this.portrait, this.mask.wire);
    this.rigs[1].add(this.mask.group);
    this.faceScene.add(this.rigs[0]);
    this.suitScene.add(this.rigs[1]);

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    const room = new RoomEnvironment();
    this.env = pmrem.fromScene(room, 0.03);
    room.dispose();
    pmrem.dispose();
    this.suitScene.environment = this.env.texture;
    this.suitScene.environmentIntensity = 0.55;
    const key = new THREE.DirectionalLight('#ffffff', 2.2);
    key.position.set(-2, 2.5, 3);
    const rim = new THREE.DirectionalLight('#00e5f0', 2.4);
    rim.position.set(3, 0.5, -1);
    this.suitScene.add(key, rim);

    this.composite = screenMaterial(COMPOSITE, {
      uPortrait: { value: this.faceTarget.texture }, uMask: { value: this.suitTarget.texture }, uInk: { value: null }, uAtlas: { value: this.atlas },
      uAspect: { value: 1 }, uTime: { value: 0 }, uWipe: { value: 0 }, uIntensity: { value: 1 }, uFilter: { value: 0 },
      uReveal: { value: 0 }, uStill: { value: 0 }, uPointer: { value: new THREE.Vector2() },
      uBg: { value: new THREE.Color() }, uLine: { value: new THREE.Color() }, uInkBg: { value: new THREE.Color() },
      uInkLine: { value: new THREE.Color() }, uDuoDark: { value: new THREE.Color('#0b1418') }, uDuoLight: { value: new THREE.Color('#a9bcc2') },
    });
    this.setTheme(theme);

    host.appendChild(this.canvas);
    this.resizer = new ResizeObserver(() => this.resize());
    this.resizer.observe(host);
    this.observer = new IntersectionObserver(([e]) => {
      this.visible = e.isIntersecting;
      if (this.visible) this.start();
    });
    this.observer.observe(host);
    addEventListener('pointermove', this.onPointer, { passive: true });
    addEventListener('touchmove', this.onTouch, { passive: true });
    document.addEventListener('visibilitychange', this.start);
    this.resize();
    this.start();
  }

  setTheme(theme: StageTheme) {
    const t = THEMES[theme], u = this.composite.uniforms;
    u.uBg.value.set(t.bg);
    u.uLine.value.set(t.line);
    u.uInkBg.value.set(t.inkBg);
    u.uInkLine.value.set(t.inkLine);
    this.mask.wireMaterial.uniforms.uColor.value.set(t.wire);
  }

  private moveTo(x: number, y: number) {
    const r = this.host.getBoundingClientRect();
    this.pointer.set((x - r.left) / r.width, 1 - (y - r.top) / r.height);
    if (this.idling) this.fluid.lift();
    this.idling = false;
    this.lastInput = performance.now();
  }
  private onPointer = (e: PointerEvent) => this.moveTo(e.clientX, e.clientY);
  private onTouch = (e: TouchEvent) => this.moveTo(e.touches[0].clientX, e.touches[0].clientY);

  private resize() {
    const w = this.host.clientWidth, h = this.host.clientHeight;
    if (!w || !h) return;
    const aspect = w / h;
    this.renderer.setPixelRatio(this.dpr);
    this.renderer.setSize(w, h, false);
    const size = this.renderer.getDrawingBufferSize(new THREE.Vector2());
    this.faceTarget.setSize(size.x, size.y);
    this.suitTarget.setSize(size.x, size.y);
    this.fluid.resize(aspect);
    this.camera.aspect = aspect;
    this.camera.updateProjectionMatrix();
    this.composite.uniforms.uAspect.value = aspect;

    // Narrow screens scale the bust down and keep its lower edge just out of frame.
    // The hair starts below the title on upright phones and tablets, and near the top elsewhere.
    const upright = w < 900 && aspect < 1;
    const s = Math.min(1, aspect / 0.8);
    const y = Math.min(-1.06 + (PLANE_H * s) / 2, (upright ? 0.4 : 0.76) - 1.03 * s);
    for (const rig of this.rigs) {
      rig.scale.setScalar(s);
      rig.position.y = y;
    }
    // Middle of the face in the photo is about (311, 375) of 706 x 900.
    const unit = PLANE_H / 900;
    for (const o of [this.mask.group, this.mask.wire]) {
      o.position.set((311 - 353) * unit + this.portrait.position.x, (450 - 375) * unit, 0.02);
      o.rotation.order = 'YXZ';
    }
  }

  private start = () => {
    if (this.frame || !this.visible || document.hidden) return;
    this.then = performance.now();
    this.frame = requestAnimationFrame(this.tick);
  };

  private tick = (now: number) => {
    this.frame = 0;
    if (!this.visible || document.hidden) return;
    const raw = (now - this.then) / 1000;
    this.then = now;
    this.adapt(raw);
    this.render(Math.min(Math.max(raw, 0.001), 1 / 30), now);
    this.frame = requestAnimationFrame(this.tick);
  };

  /** Drops resolution once if the device cannot hold about 40 fps. */
  private adapt(raw: number) {
    this.slow = raw > 0.025 && raw < 0.25 ? this.slow + 1 : Math.max(0, this.slow - 2);
    if (this.slow > 50 && this.dpr > 0.8) {
      this.dpr = Math.max(0.75, this.dpr * 0.7);
      this.slow = 0;
      this.resize();
    }
  }

  private render(dt: number, now: number) {
    this.clock += this.reduced ? 0 : dt;
    // With no input for a while, a ghost pointer sweeps the head.
    if (!this.reduced && now - this.lastInput > 2600) {
      if (!this.idling) this.fluid.lift();
      this.idling = true;
      const t = this.clock;
      const reach = Math.min(0.24, 0.17 / this.camera.aspect + 0.08);
      this.pointer.set(0.5 + Math.sin(t * 1.5) * reach, 0.62 + Math.sin(t * 0.83) * 0.17);
    }
    this.fluid.step(this.state.intensity > 0.01 ? this.pointer : null, dt);

    const ease = 1 - Math.exp(-4 * dt);
    this.look.x += (THREE.MathUtils.clamp(this.pointer.x * 2 - 1, -1, 1) - this.look.x) * ease;
    this.look.y += (THREE.MathUtils.clamp(this.pointer.y * 2 - 1, -1, 1) - this.look.y) * ease;
    const sway = this.reduced ? 0 : 1;
    this.camera.position.set(this.look.x * 0.2 * sway, this.look.y * 0.1 * sway, CAMERA_Z + this.state.filter * 0.5);
    this.camera.lookAt(0, 0, 0);
    for (const o of [this.mask.group, this.mask.wire]) o.rotation.set(0.04 - this.look.y * 0.03, -0.2 + this.look.x * 0.05, 0.05);

    const wire = this.mask.wireMaterial.uniforms;
    this.mask.time.value = this.clock;
    wire.uOpacity.value = this.state.intensity * this.state.reveal;
    this.draw(this.faceScene, this.faceTarget);
    this.draw(this.suitScene, this.suitTarget);

    const u = this.composite.uniforms;
    u.uInk.value = this.fluid.texture;
    u.uTime.value = this.clock;
    u.uWipe.value = this.state.wipe;
    u.uIntensity.value = this.state.intensity;
    u.uFilter.value = this.state.filter;
    u.uReveal.value = this.state.reveal;
    u.uPointer.value.set(this.pointer.x * this.camera.aspect, this.pointer.y);
    this.pass.run(this.composite, null);
  }

  private draw(scene: THREE.Scene, target: THREE.WebGLRenderTarget) {
    this.renderer.setRenderTarget(target);
    this.renderer.clear();
    this.renderer.render(scene, this.camera);
  }

  /** Transparent PNG of the suited portrait (1) or the mask alone (2). Used to bake site images. */
  still(mode: 1 | 2, yaw = -0.3) {
    this.camera.position.set(0, 0, CAMERA_Z);
    this.camera.lookAt(0, 0, 0);
    this.mask.group.rotation.set(0.04, yaw, 0.05);
    this.mask.wireMaterial.uniforms.uOpacity.value = 0;
    this.draw(this.faceScene, this.faceTarget);
    this.draw(this.suitScene, this.suitTarget);
    this.composite.uniforms.uStill.value = mode;
    this.pass.run(this.composite, null);
    const url = this.canvas.toDataURL('image/png');
    this.composite.uniforms.uStill.value = 0;
    return url;
  }

  dispose() {
    cancelAnimationFrame(this.frame);
    this.visible = false;
    this.observer.disconnect();
    this.resizer.disconnect();
    removeEventListener('pointermove', this.onPointer);
    removeEventListener('touchmove', this.onTouch);
    document.removeEventListener('visibilitychange', this.start);
    this.fluid.dispose();
    this.pass.dispose();
    this.atlas.dispose();
    this.mask.dispose();
    this.portrait.geometry.dispose();
    (this.portrait.material.uniforms.uMap.value as THREE.Texture).dispose();
    (this.portrait.material.uniforms.uDepth.value as THREE.Texture).dispose();
    this.portrait.material.dispose();
    this.composite.dispose();
    [this.faceTarget, this.suitTarget, this.env].forEach((t) => t.dispose());
    this.renderer.dispose();
    this.canvas.remove();
  }
}
