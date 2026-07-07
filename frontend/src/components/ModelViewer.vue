<template>
  <div ref="containerRef" class="model-viewer">
    <div v-if="loading" class="loading-panel">
      <el-progress :percentage="progress" :stroke-width="8" />
      <span>模型加载中</span>
    </div>
    <div v-if="!hasModel && !loading" class="empty-state">
      <span>上传 GLB 或 glTF 资源包后将在这里预览模型</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import * as THREE from 'three'
import { Box3, Vector3 } from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js'
import type { ModelMetadata, ThreeCommand } from '../types/three-command'

const THREE_VERSION = '0.179.1'
const DRACO_DECODER = 'https://www.gstatic.com/draco/versioned/decoders/1.5.7/'
const BASIS_TRANSCODER = `https://cdn.jsdelivr.net/npm/three@${THREE_VERSION}/examples/jsm/libs/basis/`

type Tween = {
  elapsed: number
  duration: number
  update: (ratio: number) => void
}

const containerRef = ref<HTMLDivElement | null>(null)
const loading = ref(false)
const progress = ref(0)
const hasModel = ref(false)

let renderer: THREE.WebGLRenderer | null = null
let scene: THREE.Scene | null = null
let camera: THREE.PerspectiveCamera | null = null
let controls: OrbitControls | null = null
let loader: GLTFLoader | null = null
let dracoLoader: DRACOLoader | null = null
let ktx2Loader: KTX2Loader | null = null
let mixer: THREE.AnimationMixer | null = null
let gltf: GLTF | null = null
let modelRoot: THREE.Object3D | null = null
let frameId = 0
let lastTime = 0
let tweens: Tween[] = []

onMounted(() => {
  initScene()
  animate(0)
  window.addEventListener('resize', resize)
})

onBeforeUnmount(() => {
  dispose()
  window.removeEventListener('resize', resize)
})

function initScene() {
  if (renderer) return
  const container = containerRef.value
  if (!container) return

  scene = new THREE.Scene()
  scene.background = new THREE.Color(0xf7fafc)

  camera = new THREE.PerspectiveCamera(45, container.clientWidth / container.clientHeight, 0.01, 1000)
  camera.position.set(2.5, 1.8, 3.2)

  renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.setSize(container.clientWidth, container.clientHeight)
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1
  container.appendChild(renderer.domElement)

  controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true

  const hemi = new THREE.HemisphereLight(0xffffff, 0x667085, 1.8)
  scene.add(hemi)
  const directional = new THREE.DirectionalLight(0xffffff, 2.4)
  directional.position.set(4, 6, 4)
  scene.add(directional)
  const grid = new THREE.GridHelper(10, 20, 0xd0d7de, 0xe5e7eb)
  scene.add(grid)

  dracoLoader = new DRACOLoader()
  dracoLoader.setDecoderPath(DRACO_DECODER)
  ktx2Loader = new KTX2Loader()
  ktx2Loader.setTranscoderPath(BASIS_TRANSCODER)
  ktx2Loader.detectSupport(renderer)

  loader = new GLTFLoader()
  loader.setDRACOLoader(dracoLoader)
  loader.setKTX2Loader(ktx2Loader)
  loader.setMeshoptDecoder(MeshoptDecoder)
}

function animate(time: number) {
  frameId = requestAnimationFrame(animate)
  const delta = lastTime ? (time - lastTime) / 1000 : 0
  lastTime = time
  updateTweens(delta)
  controls?.update()
  mixer?.update(delta)
  if (renderer && scene && camera) renderer.render(scene, camera)
}

function resize() {
  const container = containerRef.value
  if (!container || !renderer || !camera) return
  camera.aspect = container.clientWidth / container.clientHeight
  camera.updateProjectionMatrix()
  renderer.setSize(container.clientWidth, container.clientHeight)
}

function clearModel() {
  if (!modelRoot || !scene) return
  mixer?.stopAllAction()
  scene.remove(modelRoot)
  const disposedTextures = new Set<string>()
  modelRoot.traverse((object) => {
    const mesh = object as THREE.Mesh
    if (mesh.geometry) mesh.geometry.dispose()
    const material = mesh.material
    if (Array.isArray(material)) material.forEach((item) => disposeMaterial(item, disposedTextures))
    else if (material) disposeMaterial(material, disposedTextures)
  })
  tweens = []
  mixer = null
  gltf = null
  modelRoot = null
  hasModel.value = false
}

function disposeMaterial(material: THREE.Material, disposedTextures: Set<string>) {
  for (const value of Object.values(material)) {
    if (value && typeof value === 'object' && 'isTexture' in value) {
      const texture = value as THREE.Texture
      if (!disposedTextures.has(texture.uuid)) {
        texture.dispose()
        disposedTextures.add(texture.uuid)
      }
    }
  }
  material.dispose()
}

function normalizeLoadError(error: unknown) {
  const message = error instanceof Error ? error.message : String(error)
  if (message.includes('Invalid typed array length') || message.includes('Unexpected token')) {
    return '模型文件内容无效或上传后为空/损坏。请确认 GLB 文件不是 0 字节，并重新导出后上传。'
  }
  return message || '模型加载失败。'
}

async function loadModel(url: string) {
  if (!loader) initScene()
  if (!loader || !scene) throw new Error('3D 场景尚未初始化。')
  loading.value = true
  progress.value = 0
  clearModel()
  try {
    gltf = await loader.loadAsync(url, (event) => {
      if (event.total) progress.value = Math.round((event.loaded / event.total) * 100)
    })
    modelRoot = gltf.scene
    scene.add(modelRoot)
    mixer = new THREE.AnimationMixer(modelRoot)
    fitCamera()
    hasModel.value = true
  } catch (error) {
    throw new Error(normalizeLoadError(error))
  } finally {
    loading.value = false
    progress.value = 100
  }
}

function fitCamera() {
  if (!modelRoot || !camera || !controls) return
  const box = new Box3().setFromObject(modelRoot)
  const size = box.getSize(new Vector3())
  const center = box.getCenter(new Vector3())
  const maxSize = Math.max(size.x, size.y, size.z) || 1
  const distance = maxSize / (2 * Math.tan((camera.fov * Math.PI) / 360))
  const direction = new Vector3(0.8, 0.45, 1).normalize()
  camera.position.copy(center).add(direction.multiplyScalar(distance * 1.6))
  camera.near = Math.max(distance / 100, 0.01)
  camera.far = distance * 100
  camera.updateProjectionMatrix()
  controls.target.copy(center)
  controls.update()
}

function extractMetadata(): ModelMetadata {
  const nodes: ModelMetadata['nodes'] = []
  const meshes: ModelMetadata['meshes'] = []
  const materials = new Map<string, { name: string; type: string }>()
  const cameras: ModelMetadata['cameras'] = []
  let vertices = 0
  let triangles = 0
  let textures = 0

  modelRoot?.traverse((object) => {
    nodes.push({ name: object.name || object.type, type: object.type, visible: object.visible })
    if ((object as THREE.Camera).isCamera) {
      cameras.push({ name: object.name || object.type, type: object.type })
    }
    const mesh = object as THREE.Mesh
    if (mesh.isMesh && mesh.geometry) {
      const count = mesh.geometry.getAttribute('position')?.count ?? 0
      const tri = mesh.geometry.index ? mesh.geometry.index.count / 3 : count / 3
      vertices += count
      triangles += Math.round(tri)
      const materialName = Array.isArray(mesh.material)
        ? mesh.material.map((m) => m.name || m.type).join(', ')
        : mesh.material?.name || mesh.material?.type
      meshes.push({ name: mesh.name || mesh.type, vertices: count, triangles: Math.round(tri), material: materialName })
      const materialList = Array.isArray(mesh.material) ? mesh.material : [mesh.material]
      for (const material of materialList) {
        if (!material) continue
        materials.set(material.uuid, { name: material.name || material.type, type: material.type })
        for (const value of Object.values(material)) {
          if (value && typeof value === 'object' && 'isTexture' in value) textures += 1
        }
      }
    }
  })

  const box = modelRoot ? new Box3().setFromObject(modelRoot) : new Box3()
  const size = box.getSize(new Vector3())
  return {
    nodes,
    meshes,
    materials: Array.from(materials.values()),
    animations: (gltf?.animations ?? []).map((clip) => ({ name: clip.name || 'Animation', duration: clip.duration })),
    cameras,
    bounding_box: {
      min: [box.min.x, box.min.y, box.min.z],
      max: [box.max.x, box.max.y, box.max.z],
      size: [size.x, size.y, size.z],
    },
    stats: { vertices, triangles, textures },
  }
}

function targetObject(name: string): THREE.Object3D | null {
  if (!modelRoot) return null
  if (!name || name === 'model') return modelRoot
  return modelRoot.getObjectByName(name) ?? modelRoot
}

function easeOutCubic(value: number) {
  return 1 - Math.pow(1 - value, 3)
}

function tweenVector(
  durationMs: number | undefined,
  start: Vector3,
  end: Vector3,
  apply: (value: Vector3) => void,
) {
  const duration = Math.max((durationMs ?? 0) / 1000, 0)
  if (!duration) {
    apply(end)
    return
  }
  tweens.push({
    elapsed: 0,
    duration,
    update: (ratio) => apply(start.clone().lerp(end, easeOutCubic(ratio))),
  })
}

function updateTweens(delta: number) {
  if (!tweens.length) return
  tweens = tweens.filter((tween) => {
    tween.elapsed += delta
    const ratio = Math.min(tween.elapsed / tween.duration, 1)
    tween.update(ratio)
    return ratio < 1
  })
}

function applyCommand(command: ThreeCommand) {
  if (command.type === 'camera') {
    if (command.action === 'fit' || command.action === 'reset') fitCamera()
    return
  }

  if (command.type === 'animation') {
    if (!mixer || !gltf?.animations.length) return
    if (command.action === 'pause') {
      mixer.timeScale = 0
      return
    }
    if (command.action === 'stop') {
      mixer.stopAllAction()
      mixer.timeScale = 1
      return
    }
    mixer.timeScale = 1
    const clip = gltf.animations.find((item) => item.name === command.clip) ?? gltf.animations[0]
    mixer.clipAction(clip).reset().play()
    return
  }

  const object = targetObject(command.target)
  if (!object) return

  if (command.type === 'rotate') {
    const start = new Vector3(object.rotation.x, object.rotation.y, object.rotation.z)
    const end = start.clone()
    end[command.axis] += THREE.MathUtils.degToRad(command.value)
    tweenVector(command.durationMs, start, end, (value) => object.rotation.set(value.x, value.y, value.z))
  }

  if (command.type === 'scale') {
    const start = object.scale.clone()
    const end = Array.isArray(command.value)
      ? new Vector3(command.value[0], command.value[1], command.value[2])
      : new Vector3(command.value, command.value, command.value)
    tweenVector(command.durationMs, start, end, (value) => object.scale.copy(value))
  }

  if (command.type === 'translate') {
    const start = object.position.clone()
    const end = start.clone().add(new Vector3(command.offset[0], command.offset[1], command.offset[2]))
    tweenVector(command.durationMs, start, end, (value) => object.position.copy(value))
  }
}

function dispose() {
  cancelAnimationFrame(frameId)
  clearModel()
  controls?.dispose()
  dracoLoader?.dispose()
  ktx2Loader?.dispose()
  renderer?.dispose()
  renderer?.domElement.remove()
  controls = null
  dracoLoader = null
  ktx2Loader = null
  loader = null
  renderer = null
  scene = null
  camera = null
}

defineExpose({ loadModel, extractMetadata, applyCommand, dispose })
</script>

<style scoped>
.model-viewer {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  background: #f7fafc;
}

.loading-panel,
.empty-state {
  position: absolute;
  inset: auto 18px 18px 18px;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 13px;
  color: #475467;
  background: rgba(255, 255, 255, 0.94);
  border: 1px solid #e5e7eb;
  border-radius: 8px;
}

.loading-panel :deep(.el-progress) {
  flex: 1;
}
</style>
