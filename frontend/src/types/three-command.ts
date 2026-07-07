export type Axis = 'x' | 'y' | 'z'

export type ThreeCommand =
  | { type: 'rotate'; target: string; axis: Axis; value: number; durationMs?: number }
  | { type: 'scale'; target: string; value: number | [number, number, number]; durationMs?: number }
  | { type: 'translate'; target: string; offset: [number, number, number]; durationMs?: number }
  | { type: 'animation'; action: 'play' | 'pause' | 'stop'; clip?: string }
  | { type: 'camera'; action: 'fit' | 'reset' }

export interface ModelUploadResponse {
  model_id: string
  name: string
  entry_file: string
  format: 'glb' | 'gltf'
  status: string
}

export interface ModelMetadata {
  nodes: Array<{ name: string; type: string; visible: boolean }>
  meshes: Array<{ name: string; vertices: number; triangles: number; material?: string }>
  materials: Array<{ name: string; type: string }>
  animations: Array<{ name: string; duration: number }>
  cameras: Array<{ name: string; type: string }>
  bounding_box: { min: [number, number, number]; max: [number, number, number]; size: [number, number, number] }
  stats: { vertices: number; triangles: number; textures: number }
}
