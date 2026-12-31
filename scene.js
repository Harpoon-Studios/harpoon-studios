import { createDialogue } from './dialogue.js'
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { gerstnerCalls } from './waves.js'

const scene = new THREE.Scene()
scene.background = new THREE.Color().setRGB(.006, .085, .121)
const camera = new THREE.PerspectiveCamera(36, 1, .1, 170)
const renderer = new THREE.WebGLRenderer({ antialias: true })
document.body.appendChild(renderer.domElement)
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75))
renderer.shadowMap.enabled = true
renderer.shadowMap.type = THREE.PCFSoftShadowMap
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.2

const sky = new THREE.HemisphereLight(0xe2fff7, 0x917649, 1.34)
const sun = new THREE.DirectionalLight(0xffe6b5, 2.55)
sun.position.set(-6, 10, 5)
sun.castShadow = true
sun.shadow.mapSize.set(2048, 2048)
Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, far: 31 })
sun.shadow.normalBias = .035
sun.shadow.bias = -.0004
scene.add(sky, sun)

// Keep the original wave resolution near shore and stretch the outer grid.
const waterGeometry = new THREE.PlaneGeometry(48, 48, 360, 360)
const positions = waterGeometry.attributes.position
function extendOcean(value) {
  const excess = Math.max(0, Math.abs(value) - 18)
  return value + Math.sign(value) * excess ** 3 * .55
}
for (let i = 0; i < positions.count; i++) {
  positions.setXY(i, extendOcean(positions.getX(i)), extendOcean(positions.getY(i)))
}
waterGeometry.rotateX(-Math.PI / 2)
// Directional Gerstner displacement, NVIDIA GPU Gems chapter 1, equation 9.
const waterMaterial = new THREE.ShaderMaterial({
  uniforms: { uTime: { value: 0 } },
  vertexShader: `
    uniform float uTime;
    varying vec3 vWorld;
    varying vec3 vNormal;
    void gerstner(inout vec3 p, inout vec3 dx, inout vec3 dz, vec2 origin,
                  vec2 dir, float length, float amplitude, float q) {
      float k = 6.2831853 / length;
      float phase = k * dot(dir, origin) - sqrt(9.81 * k) * uTime * .44;
      float s = sin(phase), c = cos(phase);
      p += amplitude * vec3(q * dir.x * c, s, q * dir.y * c);
      vec3 slope = amplitude * k * vec3(-q * dir.x * s, c, -q * dir.y * s);
      dx += slope * dir.x;
      dz += slope * dir.y;
    }
    void main() {
      vec3 p = position;
      vec3 dx = vec3(1., 0., 0.), dz = vec3(0., 0., 1.);
      vec2 ground = p.xz;
      ${gerstnerCalls}
      vNormal = normalize(cross(dz, dx));
      vWorld = p;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.);
    }
  `,
  fragmentShader: `
    uniform float uTime;
    varying vec3 vWorld;
    varying vec3 vNormal;
    float hashCell(vec2 p) {
      vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973));
      q += dot(q, q.yzx + 33.33);
      return fract((q.x + q.y) * q.z);
    }
    float waterNoise(vec2 p) {
      vec2 cell = floor(p);
      vec2 f = fract(p);
      vec2 weight = f * f * (3. - 2. * f);
      float bottom = mix(hashCell(cell), hashCell(cell + vec2(1., 0.)), weight.x);
      float top = mix(hashCell(cell + vec2(0., 1.)), hashCell(cell + 1.), weight.x);
      // Fade detail as its cells approach pixel size in the distance.
      float detail = 1. - smoothstep(.28, .95, length(fwidth(p)));
      return mix(.5, mix(bottom, top, weight.y), detail);
    }
    float ridge(float v, float width) {
      return 1. - smoothstep(0., width, abs(v));
    }
    void main() {
      vec2 p = vWorld.xz;
      vec2 ellipse = p / vec2(5.5, 4.15);
      float a = atan(-ellipse.y, ellipse.x);
      float shore = length(ellipse) - (1. + .075*sin(3.*a+.6) + .045*cos(5.*a-.4));
      float depth = max(0., shore);
      vec3 color = mix(vec3(.062,.49,.36), vec3(.009,.28,.295), smoothstep(0., .78, depth));
      color = mix(color, vec3(.006,.085,.121), smoothstep(.53, 4.6, depth));

      vec2 drift = vec2(.045, -.028) * uTime;
      float broad = waterNoise(p * .34 + drift);
      float fine = waterNoise(vec2(p.x + p.y * .67, p.y - p.x * .41) * 1.64 - drift);
      float tint = (broad - .5) * .14 + (fine - .5) * .07;
      color *= 1. + tint;

      // Regular wave slopes read as a grid when they dominate the water color.
      float nearWater = 1. - smoothstep(.15, 2.7, depth);
      vec3 n = normalize(mix(vec3(0., 1., 0.), vNormal, mix(.19, .72, nearWater)));
      vec3 viewDir = normalize(cameraPosition - vWorld);
      float glint = pow(max(0., dot(n, normalize(viewDir + normalize(vec3(-.56,.69,.48))))), 55.);
      float light = dot(n, normalize(vec3(-.68,.38,.22))) - .36;
      color *= 1. + light * mix(.76, 1.9, nearWater);
      color += vec3(.31,.66,.59) * glint * mix(.13, .34, nearWater) * mix(.58, 1., fine);
      vec2 shimmerUV = p * 9. + vec2(broad, fine) * 2.6 + drift * 4.;
      float shimmer = waterNoise(shimmerUV);
      color += vec3(.12,.30,.22) * smoothstep(.58,.9,shimmer) * (1.-smoothstep(0.,.31,depth)) * .24;
      float wobble = .014*sin(18.*a + uTime*1.3) + .009*sin(37.*a - uTime*.9);
      float wash = ridge(shore - .021 - vWorld.y*.24 + wobble, .032);
      float incoming = 0.;
      for (int i = 0; i < 2; i++) {
        float phase = fract(uTime*.23 + float(i)*.5 + .13*sin(a-1.));
        float line = .34 - .30*phase;
        float broken = smoothstep(-.77,.65,sin(a*9.+float(i)*2.) + .36*sin(a*29.));
        incoming += ridge(shore-line+wobble, .029) * sin(phase*3.14159) * broken;
      }
      float foam = clamp(wash*.86 + incoming*.42, 0., 1.);
      color = mix(color, vec3(.76,.96,.84), foam);
      float haze = smoothstep(35., 125., length(cameraPosition - vWorld));
      color = mix(color, vec3(.006, .085, .121), haze);
      gl_FragColor = vec4(color, 1.);
      #include <colorspace_fragment>
    }
  `,
})
scene.add(new THREE.Mesh(waterGeometry, waterMaterial))

const overview = new THREE.Vector3()
const target = new THREE.Vector3(0, 1, 0)
function resize() {
  camera.aspect = innerWidth / innerHeight
  const distance = Math.max(1, .87 / camera.aspect)
  overview.set(7, 8, 17).multiplyScalar(distance)
  overview.y += 1
  camera.lookAt(target)
  camera.updateProjectionMatrix()
  renderer.setSize(innerWidth, innerHeight)
}
window.addEventListener('resize', resize)
resize()

const { scene: island } = await new GLTFLoader().loadAsync('./island.glb')
island.traverse(mesh => {
  if (!mesh.isMesh) return
  mesh.castShadow = mesh.receiveShadow = true
  mesh.material.side = THREE.DoubleSide
})
scene.add(island)
const { scene: pescha } = await new GLTFLoader().loadAsync('./pescha.glb')
pescha.position.set(1.25, .87, 5.25)
pescha.rotation.y = .45
pescha.traverse(mesh => {
  if (mesh.isMesh && !mesh.material.transparent) mesh.castShadow = mesh.receiveShadow = true
})
scene.add(pescha)
const waveEnabled = false
const arm = waveEnabled ? pescha.getObjectByName('Wave') : null

const face = pescha.position.clone().add(new THREE.Vector3(0, 1.56, 0))
const closeup = face.clone().add(new THREE.Vector3(1.45, .32, 3))
const projected = new THREE.Vector3()
let talking = false
let zoom = 0
let lastFrame = 0
const talk = createDialogue(open => { talking = open })

renderer.setAnimationLoop(time => {
  const step = Math.min(1, (time - lastFrame) / 650)
  lastFrame = time
  zoom = THREE.MathUtils.clamp(zoom + (talking ? step : -step), 0, 1)
  const blend = THREE.MathUtils.smoothstep(zoom, 0, 1)
  camera.position.lerpVectors(overview, closeup, blend)
  camera.lookAt(projected.lerpVectors(target, face, blend))
  const stacked = innerWidth <= 720 || camera.aspect <= 1
  camera.setViewOffset(innerWidth, innerHeight, blend * innerWidth * (stacked ? 0 : .22),
    blend * innerHeight * (stacked ? .29 : 0), innerWidth, innerHeight)
  camera.updateMatrixWorld()
  if (!talking) {
    projected.copy(face).project(camera)
    const size = Math.max(48, innerHeight * 1.2 / camera.position.distanceTo(face))
    talk.style.left = (projected.x + 1) * innerWidth / 2 + 'px'
    talk.style.top = (1 - projected.y) * innerHeight / 2 + size * .3 + 'px'
    talk.style.width = size + 'px'
    talk.style.height = size * 1.65 + 'px'
  }
  if (arm) arm.rotation.z = .87 + .32 * Math.sin(time * .006)
  waterMaterial.uniforms.uTime.value = time / 1000
  renderer.render(scene, camera)
})
