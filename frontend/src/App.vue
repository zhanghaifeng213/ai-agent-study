<template>
  <el-container class="app-shell">
    <el-header class="topbar">
      <div class="brand">
        <h1>AI Agent 3D Model Studio</h1>
        <p>上传 glTF 模型，提取模型知识，并通过自然语言控制 3D 场景。</p>
      </div>
      <el-tag type="success" effect="plain">Vue3 + Three.js + Agent/RAG</el-tag>
    </el-header>

    <el-main class="main-grid">
      <section class="viewer-panel">
        <ModelViewer ref="viewerRef" />
      </section>

      <aside class="side-panel">
        <el-card shadow="never" class="panel-card upload-card">
          <template #header>
            <div class="card-header">
              <span>模型上传</span>
              <el-tag v-if="currentModel" size="small">{{ currentModel.format }}</el-tag>
            </div>
          </template>

          <el-upload
            v-model:file-list="uploadFiles"
            drag
            multiple
            :auto-upload="false"
            :show-file-list="true"
            :on-change="onFileChange"
            :on-remove="onFileRemove"
          >
            <el-icon class="upload-icon"><UploadFilled /></el-icon>
            <div class="el-upload__text">拖入 GLB、GLTF 资源或 ZIP，或点击选择</div>
          </el-upload>

          <div v-if="selectedFileInfos.length" class="file-summary">
            <div v-for="file in selectedFileInfos" :key="file.name" :class="{ invalid: file.empty }">
              <span class="file-name">{{ file.name }}</span>
              <span class="file-size">{{ file.size }}</span>
            </div>
          </div>

          <el-alert
            v-if="rejectedFiles.length"
            class="file-alert"
            type="error"
            :closable="false"
            show-icon
          >
            <template #title>
              已移除 {{ rejectedFiles.length }} 个 0B 文件，请重新选择原始模型文件。
            </template>
          </el-alert>

          <div class="actions">
            <el-button type="primary" :icon="UploadFilled" :loading="uploading" @click="submitUpload">
              上传并加载
            </el-button>
            <el-button :icon="View" :disabled="!currentModel" @click="fitCamera">适配视角</el-button>
          </div>
        </el-card>

        <el-card shadow="never" class="panel-card chat-card">
          <template #header>
            <div class="card-header">
              <span>Agent 对话控制</span>
              <el-tag v-if="metadata" size="small" effect="plain">{{ metadata.animations.length }} 动画</el-tag>
            </div>
          </template>

          <div class="messages">
            <div v-for="item in visibleMessages" :key="item.id" :class="['message', item.role]">
              <span>{{ item.content }}</span>
            </div>
          </div>

          <el-input
            v-model="chatText"
            type="textarea"
            :rows="4"
            resize="none"
            placeholder="例如：把模型绕 Y 轴旋转 45 度，然后播放动画"
            @keydown.enter.exact.prevent="sendChat"
          />

          <div class="actions">
            <el-button
              type="primary"
              :icon="ChatDotRound"
              :loading="chatting"
              :disabled="!currentModel"
              @click="sendChat"
            >
              发送
            </el-button>
            <el-button :icon="VideoPlay" @click="quickCommand('播放第一个动画')">播放动画</el-button>
            <el-button :icon="VideoPause" @click="quickCommand('暂停动画')">暂停</el-button>
          </div>
        </el-card>
      </aside>
    </el-main>
  </el-container>
</template>

<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { ElMessage, type UploadFile, type UploadUserFile } from 'element-plus'
import { ChatDotRound, UploadFilled, VideoPause, VideoPlay, View } from '@element-plus/icons-vue'
import ModelViewer from './components/ModelViewer.vue'
import { saveMetadata, uploadModel } from './api'
import { streamChat } from './sse'
import type { ModelMetadata, ModelUploadResponse, ThreeCommand } from './types/three-command'

type ChatMessage = { id: string; role: 'user' | 'assistant'; content: string }

const SUPPORTED_EXTENSIONS = new Set(['glb', 'gltf', 'bin', 'png', 'jpg', 'jpeg', 'webp', 'ktx2', 'basis', 'zip'])

const viewerRef = ref<InstanceType<typeof ModelViewer> | null>(null)
const uploadFiles = ref<UploadUserFile[]>([])
const selectedFiles = ref<File[]>([])
const rejectedFiles = ref<string[]>([])
const currentModel = ref<ModelUploadResponse | null>(null)
const metadata = ref<ModelMetadata | null>(null)
const uploading = ref(false)
const chatting = ref(false)
const chatText = ref('')
const messages = ref<ChatMessage[]>([
  {
    id: crypto.randomUUID(),
    role: 'assistant',
    content: '上传模型后，我可以根据模型资料回答问题，也可以控制旋转、缩放、平移和动画。',
  },
])

const visibleMessages = computed(() => messages.value.slice(-6))

const selectedFileInfos = computed(() =>
  selectedFiles.value.map((file) => ({
    name: file.name,
    size: formatFileSize(file.size),
    empty: file.size <= 0,
  })),
)

function formatFileSize(bytes: number) {
  if (bytes <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let value = bytes
  let index = 0
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024
    index += 1
  }
  return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`
}

function extractRawFiles(files: UploadFile[]) {
  return files.map((item) => item.raw).filter(Boolean) as File[]
}

function onFileChange(_file: UploadFile, files: UploadFile[]) {
  const validFiles = files.filter((item) => item.raw && item.raw.size > 0)
  const emptyFiles = files.filter((item) => item.raw && item.raw.size <= 0)
  rejectedFiles.value = emptyFiles.map((item) => item.name)
  if (emptyFiles.length) {
    uploadFiles.value = validFiles
    ElMessage.warning('已移除 0B 文件，请重新选择原始模型文件。')
  }
  selectedFiles.value = extractRawFiles(validFiles)
}

function onFileRemove(_file: UploadFile, files: UploadFile[]) {
  const validFiles = files.filter((item) => item.raw && item.raw.size > 0)
  selectedFiles.value = extractRawFiles(validFiles)
  if (!files.some((item) => item.raw && item.raw.size <= 0)) rejectedFiles.value = []
}

function validateFiles(files: File[]) {
  const entries = files.filter((file) => /\.(glb|gltf)$/i.test(file.name))
  if (!entries.length) {
    throw new Error('缺少 .glb 或 .gltf 入口文件。')
  }

  for (const file of files) {
    const extension = file.name.split('.').pop()?.toLowerCase() ?? ''
    if (!SUPPORTED_EXTENSIONS.has(extension)) {
      throw new Error(`不支持的文件格式: ${file.name}`)
    }
    if (file.size <= 0) {
      throw new Error(`浏览器读取到 0B 文件，请重新选择原始模型文件: ${file.name}`)
    }
  }
}

async function submitUpload() {
  if (!selectedFiles.value.length) {
    ElMessage.warning('请先选择模型文件。')
    return
  }

  try {
    validateFiles(selectedFiles.value)
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '模型文件无效。')
    return
  }

  uploading.value = true
  try {
    const model = await uploadModel(selectedFiles.value)
    currentModel.value = model
    await nextTick()
    await viewerRef.value?.loadModel(model.entry_file)
    const extracted = viewerRef.value?.extractMetadata()
    if (!extracted) throw new Error('模型资料提取失败。')
    metadata.value = extracted
    await saveMetadata(model.model_id, extracted)
    messages.value.push({
      id: crypto.randomUUID(),
      role: 'assistant',
      content: `模型 ${model.name} 已加载，资料已写入 RAG 知识库。`,
    })
    ElMessage.success('模型上传并入库完成。')
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '上传失败')
  } finally {
    uploading.value = false
  }
}

function fitCamera() {
  viewerRef.value?.applyCommand({ type: 'camera', action: 'fit' })
}

function quickCommand(text: string) {
  chatText.value = text
  void sendChat()
}

async function sendChat() {
  if (!currentModel.value) {
    ElMessage.warning('请先上传并加载模型。')
    return
  }
  const text = chatText.value.trim()
  if (!text) return

  chatText.value = ''
  chatting.value = true
  messages.value.push({ id: crypto.randomUUID(), role: 'user', content: text })
  const assistant: ChatMessage = { id: crypto.randomUUID(), role: 'assistant', content: '' }
  messages.value.push(assistant)

  try {
    await streamChat(
      {
        model_id: currentModel.value.model_id,
        message: text,
        scene_state: {
          selected_node: 'model',
          active_animation: null,
          transform: {},
        },
      },
      (event) => {
        if (event.type === 'token') assistant.content += event.text
        if (event.type === 'command') applyCommands(event.commands)
      },
    )
  } catch (error) {
    assistant.content = error instanceof Error ? error.message : '对话请求失败。'
  } finally {
    chatting.value = false
  }
}

function applyCommands(commands: ThreeCommand[]) {
  for (const command of commands) {
    viewerRef.value?.applyCommand(command)
  }
}
</script>

<style scoped>
.app-shell {
  height: 100dvh;
  display: grid;
  grid-template-rows: 64px minmax(0, 1fr);
  overflow: hidden;
}

.topbar {
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 18px;
  background: #ffffff;
  border-bottom: 1px solid #d9e2ec;
}

.brand {
  min-width: 0;
}

.topbar h1 {
  margin: 0;
  font-size: 19px;
  font-weight: 700;
}

.topbar p {
  margin: 3px 0 0;
  color: #667085;
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.main-grid {
  min-height: 0;
  height: calc(100dvh - 64px);
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(430px, 480px);
  gap: 12px;
  padding: 12px;
  overflow: hidden;
}

.viewer-panel {
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  border: 1px solid #d9e2ec;
  border-radius: 8px;
  background: #fff;
}

.side-panel {
  min-width: 0;
  min-height: 0;
  height: 100%;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 10px;
  overflow: hidden;
}

.panel-card {
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  border-radius: 8px;
}

.panel-card :deep(.el-card__header) {
  min-height: 36px;
  padding: 8px 12px;
  font-size: 14px;
  font-weight: 600;
}

.panel-card :deep(.el-card__body) {
  padding: 9px 12px;
}

.upload-card :deep(.el-upload-dragger) {
  height: 66px;
  padding: 7px 10px;
}

.upload-card :deep(.el-upload-list) {
  display: none;
}

.upload-card :deep(.el-upload__text) {
  line-height: 1.35;
}

.upload-card :deep(.el-alert__title) {
  line-height: 1.4;
}

.chat-card {
  min-height: 0;
  height: 100%;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
}

.chat-card :deep(.el-card__body) {
  height: auto;
  min-height: 0;
  overflow: hidden;
  display: grid;
  grid-template-rows: minmax(0, 1fr) 112px 36px;
  gap: 10px;
}

.card-header,
.actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.actions {
  justify-content: flex-start;
  flex-wrap: wrap;
  margin-top: 0;
}

.upload-card .actions {
  margin-top: 9px;
}

.upload-icon {
  font-size: 24px;
  color: #64748b;
}

.file-summary {
  display: grid;
  gap: 5px;
  margin-top: 8px;
}

.file-summary div {
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 7px 9px;
  color: #475467;
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
}

.file-summary .invalid {
  color: #b42318;
  background: #fff1f0;
  border-color: #fecdca;
}

.file-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-size {
  flex: 0 0 auto;
  font-variant-numeric: tabular-nums;
}

.file-alert {
  margin-top: 8px;
}

.messages {
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  gap: 9px;
  padding: 10px;
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
}

.message {
  min-width: 0;
  display: flex;
}

.message span {
  max-width: 94%;
  max-height: 112px;
  overflow: hidden;
  padding: 9px 11px;
  border-radius: 8px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.message.user {
  justify-content: flex-end;
}

.message.user span {
  color: #fff;
  background: #2563eb;
}

.message.assistant span {
  background: #fff;
  border: 1px solid #e5e7eb;
}

@media (max-width: 1100px) {
  .main-grid {
    grid-template-columns: minmax(0, 1fr) minmax(380px, 420px);
  }
}
</style>
