<template>
  <div class="chat-panel">
    <div class="chat-header">
      <span class="chat-title">Graph Agent</span>
      <span class="chat-status" :class="{ sending }">{{ sending ? '思考中...' : '在线' }}</span>
    </div>

    <div class="chat-messages" ref="messagesContainer">
      <div v-if="messages.length === 0" class="chat-empty">
        <p>你好！我是图谱构建助手。</p>
        <p>上传文档后，我可以帮你分析内容并构建知识图谱。你也可以直接告诉我要添加什么实体或关系。</p>
      </div>
      <div
        v-for="(msg, idx) in messages"
        :key="idx"
        class="chat-message"
        :class="msg.role"
      >
        <div class="msg-role">{{ msg.role === 'user' ? 'You' : 'Agent' }}</div>
        <div class="msg-content" v-html="renderMarkdown(msg.content)"></div>
      </div>
      <div v-if="sending" class="chat-message assistant">
        <div class="msg-role">Agent</div>
        <div class="msg-content typing">
          <span class="dot"></span><span class="dot"></span><span class="dot"></span>
        </div>
      </div>
    </div>

    <div class="chat-input-area">
      <input
        v-model="inputText"
        class="chat-input"
        placeholder="输入消息..."
        @keydown.enter.prevent="sendMessage"
        :disabled="sending"
      />
      <button class="send-btn" @click="sendMessage" :disabled="sending || !inputText.trim()">
        &#x2191;
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { chatWithGraphAgent, getGraphAgentHistory } from '../api/graph'

const props = defineProps({
  projectId: { type: String, required: true }
})

const emit = defineEmits(['graph-changed'])

const messages = ref([])
const inputText = ref('')
const sending = ref(false)
const messagesContainer = ref(null)

const scrollToBottom = () => {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

const renderMarkdown = (text) => {
  if (!text) return ''
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\n/g, '<br>')
}

const sendMessage = async () => {
  const text = inputText.value.trim()
  if (!text || sending.value) return

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  sending.value = true
  scrollToBottom()

  try {
    const res = await chatWithGraphAgent({
      project_id: props.projectId,
      message: text
    })

    if (res.success && res.data) {
      messages.value.push({ role: 'assistant', content: res.data.response })
      const editTools = ['add_entity', 'update_entity', 'delete_entity', 'add_relationship', 'delete_relationship']
      const usedEditTool = (res.data.tool_calls || []).some(tc => editTools.includes(tc.name))
      if (usedEditTool) {
        emit('graph-changed')
      }
    } else {
      messages.value.push({ role: 'assistant', content: `错误: ${res.error || '未知错误'}` })
    }
  } catch (err) {
    messages.value.push({ role: 'assistant', content: `请求失败: ${err.message}` })
  } finally {
    sending.value = false
    scrollToBottom()
  }
}

const loadHistory = async () => {
  try {
    const res = await getGraphAgentHistory(props.projectId)
    if (res.success && res.data?.history) {
      messages.value = res.data.history
      scrollToBottom()
    }
  } catch (err) {
    console.warn('加载对话历史失败:', err)
  }
}

onMounted(() => {
  loadHistory()
})
</script>

<style scoped>
.chat-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #FFF;
  border-left: 1px solid #EAEAEA;
}

.chat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-bottom: 1px solid #EAEAEA;
  background: #FAFAFA;
}

.chat-title {
  font-weight: 600;
  font-size: 13px;
  font-family: 'JetBrains Mono', monospace;
}

.chat-status {
  font-size: 10px;
  color: #4CAF50;
  font-weight: 600;
}

.chat-status.sending {
  color: #FF9800;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.chat-empty {
  color: #999;
  font-size: 12px;
  line-height: 1.6;
  padding: 20px 0;
}

.chat-empty p { margin: 0 0 8px 0; }

.chat-message {
  max-width: 90%;
}

.chat-message.user {
  align-self: flex-end;
}

.chat-message.assistant {
  align-self: flex-start;
}

.msg-role {
  font-size: 9px;
  color: #AAA;
  font-weight: 600;
  text-transform: uppercase;
  margin-bottom: 4px;
}

.chat-message.user .msg-role { text-align: right; }

.msg-content {
  font-size: 13px;
  line-height: 1.6;
  padding: 10px 14px;
  border-radius: 8px;
  word-break: break-word;
}

.chat-message.user .msg-content {
  background: #000;
  color: #FFF;
  border-radius: 8px 8px 2px 8px;
}

.chat-message.assistant .msg-content {
  background: #F5F5F5;
  color: #333;
  border-radius: 8px 8px 8px 2px;
}

.msg-content :deep(code) {
  background: rgba(0,0,0,0.06);
  padding: 1px 4px;
  border-radius: 3px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
}

.chat-message.user .msg-content :deep(code) {
  background: rgba(255,255,255,0.15);
}

/* Typing indicator */
.typing {
  display: flex;
  gap: 4px;
  align-items: center;
  padding: 12px 16px;
}

.typing .dot {
  width: 6px;
  height: 6px;
  background: #999;
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out both;
}

.typing .dot:nth-child(1) { animation-delay: -0.32s; }
.typing .dot:nth-child(2) { animation-delay: -0.16s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1.0); }
}

/* Input area */
.chat-input-area {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid #EAEAEA;
  background: #FAFAFA;
}

.chat-input {
  flex: 1;
  border: 1px solid #E0E0E0;
  border-radius: 6px;
  padding: 10px 12px;
  font-size: 13px;
  outline: none;
  transition: border-color 0.2s;
}

.chat-input:focus {
  border-color: #000;
}

.chat-input:disabled {
  background: #F5F5F5;
}

.send-btn {
  width: 36px;
  height: 36px;
  border-radius: 6px;
  border: none;
  background: #000;
  color: #FFF;
  font-size: 16px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: opacity 0.2s;
}

.send-btn:hover:not(:disabled) { opacity: 0.8; }
.send-btn:disabled { background: #CCC; cursor: not-allowed; }
</style>
