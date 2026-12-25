import * as THREE from 'three';

/**
 * Small GPU fluid solver (stable fluids: advect, splat, project) that carries
 * an "ink" field. The ink is thresholded in the composite pass, so the pointer
 * leaves a liquid shape that decides where the helmet replaces the portrait.
 */

const VERT = /* glsl */ `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

const ADVECT = /* glsl */ `
varying vec2 vUv;
uniform sampler2D uSource, uVelocity;
uniform float uDt, uKeep, uAspect;
void main() {
  vec2 v = texture2D(uVelocity, vUv).xy;
  vec2 from = vUv - uDt * v / vec2(uAspect, 1.0);
  gl_FragColor = texture2D(uSource, from) * uKeep;
}`;

// Splats along the segment travelled since the last frame, so fast moves stay continuous.
const SPLAT = /* glsl */ `
varying vec2 vUv;
uniform sampler2D uSource;
uniform vec2 uFrom, uTo;
uniform vec3 uValue;
uniform float uRadius, uAspect, uCap;
void main() {
  vec2 s = vec2(uAspect, 1.0);
  vec2 p = (vUv - uFrom) * s, d = (uTo - uFrom) * s;
  float t = clamp(dot(p, d) / max(dot(d, d), 1e-6), 0.0, 1.0);
  float r = length(p - d * t) / uRadius;
  vec3 next = texture2D(uSource, vUv).xyz + uValue * exp(-r * r);
  gl_FragColor = vec4(uCap > 0.0 ? min(next, vec3(uCap)) : next, 1.0);
}`;

const DIVERGENCE = /* glsl */ `
varying vec2 vUv;
uniform sampler2D uVelocity;
uniform vec2 uPx;
void main() {
  float l = texture2D(uVelocity, vUv - vec2(uPx.x, 0.0)).x;
  float r = texture2D(uVelocity, vUv + vec2(uPx.x, 0.0)).x;
  float b = texture2D(uVelocity, vUv - vec2(0.0, uPx.y)).y;
  float t = texture2D(uVelocity, vUv + vec2(0.0, uPx.y)).y;
  gl_FragColor = vec4(0.5 * (r - l + t - b), 0.0, 0.0, 1.0);
}`;

const PRESSURE = /* glsl */ `
varying vec2 vUv;
uniform sampler2D uPressure, uDivergence;
uniform vec2 uPx;
void main() {
  float l = texture2D(uPressure, vUv - vec2(uPx.x, 0.0)).x;
  float r = texture2D(uPressure, vUv + vec2(uPx.x, 0.0)).x;
  float b = texture2D(uPressure, vUv - vec2(0.0, uPx.y)).x;
  float t = texture2D(uPressure, vUv + vec2(0.0, uPx.y)).x;
  gl_FragColor = vec4((l + r + b + t - texture2D(uDivergence, vUv).x) * 0.25, 0.0, 0.0, 1.0);
}`;

const PROJECT = /* glsl */ `
varying vec2 vUv;
uniform sampler2D uPressure, uVelocity;
uniform vec2 uPx;
void main() {
  float l = texture2D(uPressure, vUv - vec2(uPx.x, 0.0)).x;
  float r = texture2D(uPressure, vUv + vec2(uPx.x, 0.0)).x;
  float b = texture2D(uPressure, vUv - vec2(0.0, uPx.y)).x;
  float t = texture2D(uPressure, vUv + vec2(0.0, uPx.y)).x;
  gl_FragColor = vec4(texture2D(uVelocity, vUv).xy - 0.5 * vec2(r - l, t - b), 0.0, 1.0);
}`;

class PingPong {
  read: THREE.WebGLRenderTarget;
  write: THREE.WebGLRenderTarget;
  constructor(w: number, h: number) {
    const make = () =>
      new THREE.WebGLRenderTarget(w, h, {
        type: THREE.HalfFloatType,
        minFilter: THREE.LinearFilter,
        magFilter: THREE.LinearFilter,
        depthBuffer: false,
      });
    this.read = make();
    this.write = make();
  }
  swap() {
    [this.read, this.write] = [this.write, this.read];
  }
  resize(w: number, h: number) {
    this.read.setSize(w, h);
    this.write.setSize(w, h);
  }
  dispose() {
    this.read.dispose();
    this.write.dispose();
  }
}

/** Renders one fullscreen fragment shader into a target. Shared by every pass. */
export class ScreenPass {
  private scene = new THREE.Scene();
  private camera = new THREE.Camera();
  private quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
  constructor(private renderer: THREE.WebGLRenderer) {
    this.quad.frustumCulled = false;
    this.scene.add(this.quad);
  }
  run(material: THREE.ShaderMaterial, target: THREE.WebGLRenderTarget | null) {
    this.quad.material = material;
    this.renderer.setRenderTarget(target);
    this.renderer.render(this.scene, this.camera);
  }
  dispose() {
    this.quad.geometry.dispose();
  }
}

export const screenMaterial = (fragmentShader: string, uniforms: Record<string, THREE.IUniform>) =>
  new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader, uniforms, depthTest: false, depthWrite: false });

const CELLS = 112; // simulation rows; columns follow the aspect ratio
const PRESSURE_STEPS = 6;

export class FluidMask {
  private velocity = new PingPong(2, 2);
  private pressure = new PingPong(2, 2);
  private ink = new PingPong(2, 2);
  private divergence = new PingPong(2, 2);
  private aspect = 1;
  private px = new THREE.Vector2();
  private last: THREE.Vector2 | null = null;

  private advect = screenMaterial(ADVECT, {
    uSource: { value: null }, uVelocity: { value: null }, uDt: { value: 0 }, uKeep: { value: 1 }, uAspect: { value: 1 },
  });
  private splat = screenMaterial(SPLAT, {
    uSource: { value: null }, uFrom: { value: new THREE.Vector2() }, uTo: { value: new THREE.Vector2() },
    uValue: { value: new THREE.Vector3() }, uRadius: { value: 0.1 }, uAspect: { value: 1 }, uCap: { value: 0 },
  });
  private diverge = screenMaterial(DIVERGENCE, { uVelocity: { value: null }, uPx: { value: this.px } });
  private jacobi = screenMaterial(PRESSURE, {
    uPressure: { value: null }, uDivergence: { value: null }, uPx: { value: this.px },
  });
  private project = screenMaterial(PROJECT, {
    uPressure: { value: null }, uVelocity: { value: null }, uPx: { value: this.px },
  });

  constructor(private pass: ScreenPass) {}

  get texture() {
    return this.ink.read.texture;
  }

  resize(aspect: number) {
    this.aspect = aspect;
    const w = Math.round(CELLS * aspect);
    this.px.set(1 / w, 1 / CELLS);
    [this.velocity, this.pressure, this.divergence].forEach((t) => t.resize(w, CELLS));
    this.ink.resize(w * 2, CELLS * 2);
    this.last = null;
  }

  /** Lifts the brush so the next stroke does not connect to the previous one. */
  lift() {
    this.last = null;
  }

  private apply(field: PingPong, material: THREE.ShaderMaterial) {
    this.pass.run(material, field.write);
    field.swap();
  }

  /** `pointer` is in 0..1 with y up, or null when nothing drives the fluid. */
  step(pointer: THREE.Vector2 | null, dt: number) {
    const a = this.advect.uniforms;
    a.uAspect.value = this.aspect;
    a.uDt.value = dt;
    a.uVelocity.value = this.velocity.read.texture;
    a.uSource.value = this.velocity.read.texture;
    a.uKeep.value = Math.exp(-1.5 * dt);
    this.apply(this.velocity, this.advect);
    a.uVelocity.value = this.velocity.read.texture;
    a.uSource.value = this.ink.read.texture;
    a.uKeep.value = Math.exp(-1.15 * dt);
    this.apply(this.ink, this.advect);

    if (pointer) {
      const from = this.last ?? pointer;
      const dx = (pointer.x - from.x) * this.aspect;
      const dy = pointer.y - from.y;
      const speed = Math.min(Math.hypot(dx, dy) / Math.max(dt, 1e-3), 6);
      if (speed > 0.01) {
        const s = this.splat.uniforms;
        s.uAspect.value = this.aspect;
        s.uFrom.value.copy(from);
        s.uTo.value.copy(pointer);
        s.uRadius.value = 0.09;
        s.uCap.value = 0;
        s.uValue.value.set(dx / dt, dy / dt, 0).multiplyScalar(0.3).clampLength(0, 1.6);
        s.uSource.value = this.velocity.read.texture;
        this.apply(this.velocity, this.splat);
        s.uRadius.value = 0.085 + 0.05 * Math.min(speed / 2, 1);
        s.uCap.value = 1.3;
        s.uValue.value.setScalar(Math.min(0.12 + speed * 0.5, 1));
        s.uSource.value = this.ink.read.texture;
        this.apply(this.ink, this.splat);
      }
      this.last = (this.last ?? new THREE.Vector2()).copy(pointer);
    }

    this.diverge.uniforms.uVelocity.value = this.velocity.read.texture;
    this.apply(this.divergence, this.diverge);
    this.jacobi.uniforms.uDivergence.value = this.divergence.read.texture;
    for (let i = 0; i < PRESSURE_STEPS; i++) {
      this.jacobi.uniforms.uPressure.value = this.pressure.read.texture;
      this.apply(this.pressure, this.jacobi);
    }
    this.project.uniforms.uPressure.value = this.pressure.read.texture;
    this.project.uniforms.uVelocity.value = this.velocity.read.texture;
    this.apply(this.velocity, this.project);
  }

  dispose() {
    [this.velocity, this.pressure, this.ink, this.divergence].forEach((t) => t.dispose());
    [this.advect, this.splat, this.diverge, this.jacobi, this.project].forEach((m) => m.dispose());
  }
}
