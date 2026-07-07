import type { ModelMetadata, ModelUploadResponse } from './types/three-command'

async function errorMessage(response: Response) {
  const text = await response.text()
  try {
    const data = JSON.parse(text)
    return data.detail ?? text
  } catch {
    return text
  }
}

export async function uploadModel(files: File[]): Promise<ModelUploadResponse> {
  const data = new FormData()
  for (const file of files) {
    const relativePath = (file as File & { webkitRelativePath?: string }).webkitRelativePath
    data.append('files', file, relativePath || file.name)
  }

  const response = await fetch('/api/models/upload', {
    method: 'POST',
    body: data,
  })
  if (!response.ok) {
    throw new Error(await errorMessage(response))
  }
  return response.json()
}

export async function saveMetadata(modelId: string, metadata: ModelMetadata) {
  const response = await fetch(`/api/models/${modelId}/metadata`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(metadata),
  })
  if (!response.ok) {
    throw new Error(await errorMessage(response))
  }
  return response.json()
}
