<template>
  <div class="chat-container">
    <!-- 侧边栏 -->
    <aside class="sidebar">
      <div class="sidebar-header">
        <h2>历史会话</h2>
        <button class="btn-icon" @click="newChat" title="新建会话">
          <svg viewBox="0 0 24 24" width="20" height="20"><path fill="currentColor" d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z"/></svg>
        </button>
      </div>
      <div class="session-list">
        <div
          v-for="(session, idx) in sessions"
          :key="idx"
          class="session-item"
          :class="{ active: idx === currentSessionIdx }"
          @click="switchSession(idx)"
        >
          <div class="session-title">{{ session.title || '新会话' }}</div>
          <div class="session-time">{{ session.time }}</div>
        </div>
      </div>
      <div v-if="sessions.length === 0" class="sidebar-empty">
        暂无历史会话
      </div>
    </aside>

    <!-- 主聊天区域 -->
    <main class="main-area">
      <!-- 顶部栏 -->
      <header class="topbar">
        <h1 class="topbar-title">AI 知识问答</h1>
        <div class="topbar-status">
          <span class="status-dot" :class="apiStatus"></span>
          <span class="status-text">{{ apiStatusText }}</span>
        </div>
      </header>

      <!-- 消息列表 -->
      <div class="messages" ref="messagesRef" @scroll="onScroll">
        <div v-if="messages.length === 0" class="welcome">
          <div class="welcome-icon">
            <svg viewBox="0 0 24 24" width="48" height="48"><path fill="currentColor" d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>
          </div>
          <h2>欢迎使用 AI 知识问答</h2>
          <p>基于知识库的智能问答系统，请输入您的问题开始对话</p>
        </div>

        <div v-for="(msg, idx) in messages" :key="idx" class="message" :class="msg.role">
          <div class="message-avatar">
            <span v-if="msg.role === 'user'">👤</span>
            <span v-else>🤖</span>
          </div>
          <div class="message-content">
            <div class="message-bubble" v-html="renderMarkdown(msg.content)"></div>
            <div v-if="msg.sources && msg.sources.length" class="message-sources">
              <span class="sources-toggle" @click="msg.showSources = !msg.showSources">
                📚 知识来源 ({{ msg.sources.length }})
                <svg :class="{ rotated: msg.showSources }" viewBox="0 0 24 24" width="14" height="14"><path fill="currentColor" d="M7.41 8.59L12 13.17l4.59-4.58L18 10l-6 6-6-6 1.41-1.41z"/></svg>
              </span>
              <div v-if="msg.showSources" class="sources-list">
                <div v-for="(src, si) in msg.sources" :key="si" class="source-item">
                  <span class="source-name">{{ src.source }}</span>
                  <span class="source-score">{{ (src.score * 100).toFixed(1) }}%</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 加载指示器 -->
        <div v-if="loading" class="message assistant">
          <div class="message-avatar"><span>🤖</span></div>
          <div class="message-content">
            <div class="message-bubble loading-dots">
              <span></span><span></span><span></span>
            </div>
          </div>
        </div>
      </div>

      <!-- 输入区域 -->
      <div class="input-area">
        <div class="input-wrapper">
          <textarea
            ref="inputRef"
            v-model="inputText"
            @keydown.enter.exact="sendMessage"
            @input="autoResize"
            placeholder="输入您的问题..."
            rows="1"
            :disabled="loading"
          ></textarea>
          <button
            class="btn-send"
            @click="sendMessage"
            :disabled="!inputText.trim() || loading"
            title="发送"
          >
            <svg viewBox="0 0 24 24" width="22" height="22"><path fill="currentColor" d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>
          </button>
        </div>
        <p class="input-hint">按 Enter 发送，Shift+Enter 换行</p>
      </div>
    </main>
  </div>
</template>

<script>
import { ref, reactive, computed, nextTick, onMounted, watch } from 'vue'

export default {
  name: 'App',
  setup() {
    const messagesRef = ref(null)
    const inputRef = ref(null)
    const inputText = ref('')
    const loading = ref(false)
    const apiStatus = ref('checking')
    const apiStatusText = ref('检查中...')

    // 会话管理
    const sessions = reactive([])
    const currentSessionIdx = ref(-1)
    const messages = reactive([])

    // 检查 API 状态
    async function checkStatus() {
      try {
        const res = await fetch('/status')
        if (res.ok) {
          apiStatus.value = 'ready'
          apiStatusText.value = '就绪'
        } else {
          apiStatus.value = 'error'
          apiStatusText.value = '无法连接'
        }
      } catch {
        apiStatus.value = 'error'
        apiStatusText.value = '无法连接'
      }
    }

    // 保存当前会话
    function saveSession() {
      if (messages.length === 0) return
      const firstMsg = messages.find(m => m.role === 'user')
      const title = firstMsg ? firstMsg.content.slice(0, 30) + (firstMsg.content.length > 30 ? '...' : '') : '新会话'
      const now = new Date()
      const time = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`
      if (currentSessionIdx.value >= 0) {
        sessions[currentSessionIdx.value] = {
          title,
          time,
          messages: JSON.parse(JSON.stringify(messages))
        }
      } else {
        sessions.unshift({ title, time, messages: JSON.parse(JSON.stringify(messages)) })
        currentSessionIdx.value = 0
      }
    }

    // 新建会话
    function newChat() {
      saveSession()
      messages.length = 0
      currentSessionIdx.value = -1
      inputText.value = ''
    }

    // 切换会话
    function switchSession(idx) {
      saveSession()
      messages.length = 0
      const session = sessions[idx]
      if (session && session.messages) {
        session.messages.forEach(m => messages.push(m))
      }
      currentSessionIdx.value = idx
      scrollToBottom()
    }

    // 发送消息
    async function sendMessage() {
      const text = inputText.value.trim()
      if (!text || loading.value) return

      // 添加用户消息
      messages.push({ role: 'user', content: text })
      inputText.value = ''
      loading.value = true
      scrollToBottom()

      try {
        const response = await fetch('/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: text })
        })

        if (!response.ok) throw new Error(`HTTP ${response.status}`)

        // 收到第一个 token 时，移除加载指示器，创建 AI 消息
        let aiMsg = null
        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''

        while (true) {
          const { done, value } = await reader.read()
          if (done) break

          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split('\n')
          buffer = lines.pop() || ''

          for (const line of lines) {
            if (!line.startsWith('data: ')) continue
            const data = line.slice(6).trim()
            if (data === '[DONE]') continue

            try {
              const parsed = JSON.parse(data)
              if (parsed.type === 'token') {
                // 首次收到 token，创建 AI 消息并隐藏加载指示器
                if (!aiMsg) {
                  aiMsg = reactive({
                    role: 'assistant',
                    content: '',
                    sources: [],
                    showSources: false
                  })
                  messages.push(aiMsg)
                  loading.value = false
                }
                aiMsg.content += parsed.content
                scrollToBottom()
              } else if (parsed.type === 'sources') {
                if (aiMsg) aiMsg.sources = parsed.sources
              } else if (parsed.type === 'done') {
                scrollToBottom()
              } else if (parsed.type === 'error') {
                // 出错时创建 AI 消息显示错误
                if (!aiMsg) {
                  aiMsg = reactive({
                    role: 'assistant',
                    content: '',
                    sources: [],
                    showSources: false
                  })
                  messages.push(aiMsg)
                  loading.value = false
                }
                aiMsg.content = `❌ ${parsed.message}`
                scrollToBottom()
              }
            } catch (e) {
              console.warn('Parse error:', e)
            }
          }
        }

        // 如果流结束都没有任何 token（空响应），创建一条空消息
        if (!aiMsg) {
          aiMsg = reactive({
            role: 'assistant',
            content: '（无响应内容）',
            sources: [],
            showSources: false
          })
          messages.push(aiMsg)
          loading.value = false
          scrollToBottom()
        }
      } catch (err) {
        // 请求失败时创建 AI 消息显示错误
        const aiMsg = reactive({
          role: 'assistant',
          content: `❌ 请求失败: ${err.message}`,
          sources: [],
          showSources: false
        })
        messages.push(aiMsg)
        loading.value = false
        scrollToBottom()
      }
    }

    // Markdown 渲染（简易版）
    function renderMarkdown(text) {
      if (!text) return ''
      let html = text
        // 代码块
        .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code class="language-$1">$2</code></pre>')
        // 行内代码
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        // 加粗
        .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
        // 斜体
        .replace(/\*([^*]+)\*/g, '<em>$1</em>')
        // 换行
        .replace(/\n/g, '<br>')
      return html
    }

    // 自动滚动到底部
    function scrollToBottom() {
      nextTick(() => {
        if (messagesRef.value) {
          messagesRef.value.scrollTop = messagesRef.value.scrollHeight
        }
      })
    }

    // 自动调整输入框高度
    function autoResize() {
      const el = inputRef.value
      if (el) {
        el.style.height = 'auto'
        el.style.height = Math.min(el.scrollHeight, 200) + 'px'
      }
    }

    // 滚动时检查是否在底部
    function onScroll() {
      // 可添加自动加载历史等
    }

    onMounted(() => {
      checkStatus()
    })

    return {
      messagesRef,
      inputRef,
      inputText,
      loading,
      apiStatus,
      apiStatusText,
      sessions,
      currentSessionIdx,
      messages,
      sendMessage,
      newChat,
      switchSession,
      renderMarkdown,
      autoResize,
      onScroll
    }
  }
}
</script>

<style>
/* ===== 全局重置 ===== */
*, *::before, *::after {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

:root {
  --bg-primary: #1a1a2e;
  --bg-secondary: #16213e;
  --bg-tertiary: #0f3460;
  --bg-card: #1e2a4a;
  --text-primary: #e8e8e8;
  --text-secondary: #a0a0b0;
  --text-muted: #6b7280;
  --accent: #4f8cff;
  --accent-hover: #3a7bff;
  --user-bubble: #2b3a67;
  --ai-bubble: #1e2a4a;
  --border: #2a3a5c;
  --success: #22c55e;
  --warning: #f59e0b;
  --error: #ef4444;
  --shadow: 0 2px 12px rgba(0,0,0,0.3);
  --radius: 12px;
  --radius-sm: 8px;
}

html, body {
  height: 100%;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: var(--bg-primary);
  color: var(--text-primary);
  overflow: hidden;
}

#app {
  height: 100%;
}

/* ===== 布局 ===== */
.chat-container {
  display: flex;
  height: 100vh;
  background: var(--bg-primary);
}

/* ===== 侧边栏 ===== */
.sidebar {
  width: 280px;
  background: var(--bg-secondary);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px;
  border-bottom: 1px solid var(--border);
}

.sidebar-header h2 {
  font-size: 16px;
  font-weight: 600;
}

.session-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

.session-item {
  padding: 12px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  margin-bottom: 4px;
  transition: background 0.2s;
}

.session-item:hover {
  background: var(--bg-card);
}

.session-item.active {
  background: var(--bg-tertiary);
}

.session-title {
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.session-time {
  font-size: 12px;
  color: var(--text-muted);
}

.sidebar-empty {
  padding: 24px;
  text-align: center;
  color: var(--text-muted);
  font-size: 14px;
}

/* ===== 主区域 ===== */
.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

/* ===== 顶部栏 ===== */
.topbar {
  display: flex;
  align-items: center;
  padding: 12px 20px;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border);
  gap: 12px;
}

.topbar-title {
  font-size: 18px;
  font-weight: 600;
  flex: 1;
}

.topbar-status {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-secondary);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.status-dot.ready { background: var(--success); }
.status-dot.error { background: var(--error); }
.status-dot.checking { background: var(--text-muted); animation: pulse 1.5s infinite; }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

/* ===== 按钮 ===== */
.btn-icon {
  background: none;
  border: none;
  color: var(--text-secondary);
  cursor: pointer;
  padding: 6px;
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.btn-icon:hover {
  background: var(--bg-card);
  color: var(--text-primary);
}

/* ===== 消息列表 ===== */
.messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  scroll-behavior: smooth;
}

.messages::-webkit-scrollbar {
  width: 6px;
}

.messages::-webkit-scrollbar-track {
  background: transparent;
}

.messages::-webkit-scrollbar-thumb {
  background: var(--border);
  border-radius: 3px;
}

/* ===== 欢迎页 ===== */
.welcome {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  text-align: center;
  color: var(--text-secondary);
}

.welcome-icon {
  width: 80px;
  height: 80px;
  background: var(--bg-card);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 20px;
  color: var(--accent);
}

.welcome h2 {
  font-size: 22px;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.welcome p {
  font-size: 14px;
  max-width: 400px;
  line-height: 1.6;
}

/* ===== 消息气泡 ===== */
.message {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

.message-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--bg-card);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
}

.message-content {
  flex: 1;
  min-width: 0;
}

.message-bubble {
  padding: 12px 16px;
  border-radius: var(--radius);
  line-height: 1.6;
  font-size: 15px;
  word-wrap: break-word;
  overflow-wrap: break-word;
}

.message.user {
  flex-direction: row-reverse;
}

.message.user .message-bubble {
  background: var(--user-bubble);
  border-bottom-right-radius: 4px;
}

.message.assistant .message-bubble {
  background: var(--bg-card);
  border-bottom-left-radius: 4px;
}

.message-bubble pre {
  background: var(--bg-primary);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 12px;
  overflow-x: auto;
  margin: 8px 0;
  font-size: 13px;
  line-height: 1.5;
}

.message-bubble code {
  font-family: 'Fira Code', 'Consolas', monospace;
  font-size: 13px;
}

.message-bubble p {
  margin-bottom: 8px;
}

.message-bubble p:last-child {
  margin-bottom: 0;
}

.message-bubble strong {
  color: var(--accent);
}

/* ===== 知识来源 ===== */
.message-sources {
  margin-top: 8px;
}

.sources-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--accent);
  cursor: pointer;
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  transition: background 0.2s;
}

.sources-toggle:hover {
  background: var(--bg-card);
}

.sources-toggle svg {
  transition: transform 0.2s;
}

.sources-toggle svg.rotated {
  transform: rotate(180deg);
}

.sources-list {
  margin-top: 6px;
  padding: 8px;
  background: var(--bg-primary);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
}

.source-item {
  display: flex;
  justify-content: space-between;
  padding: 4px 0;
  font-size: 13px;
}

.source-item + .source-item {
  border-top: 1px solid var(--border);
}

.source-name {
  color: var(--text-secondary);
  flex: 1;
  margin-right: 12px;
  word-break: break-all;
}

.source-score {
  color: var(--accent);
  font-weight: 500;
  white-space: nowrap;
}

/* ===== 加载动画 ===== */
.loading-dots {
  display: flex;
  gap: 6px;
  padding: 16px 20px !important;
  align-items: center;
}

.loading-dots span {
  width: 8px;
  height: 8px;
  background: var(--text-muted);
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out both;
}

.loading-dots span:nth-child(1) { animation-delay: -0.32s; }
.loading-dots span:nth-child(2) { animation-delay: -0.16s; }
.loading-dots span:nth-child(3) { animation-delay: 0s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1); }
}

/* ===== 输入区域 ===== */
.input-area {
  padding: 16px 20px 20px;
  background: var(--bg-secondary);
  border-top: 1px solid var(--border);
}

.input-wrapper {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 8px 12px;
  transition: border-color 0.2s;
}

.input-wrapper:focus-within {
  border-color: var(--accent);
}

.input-wrapper textarea {
  flex: 1;
  background: none;
  border: none;
  outline: none;
  color: var(--text-primary);
  font-size: 15px;
  font-family: inherit;
  resize: none;
  max-height: 200px;
  line-height: 1.5;
}

.input-wrapper textarea::placeholder {
  color: var(--text-muted);
}

.btn-send {
  background: var(--accent);
  border: none;
  color: white;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
  flex-shrink: 0;
}

.btn-send:hover:not(:disabled) {
  background: var(--accent-hover);
  transform: scale(1.05);
}

.btn-send:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.input-hint {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 6px;
  text-align: center;
}

@media (max-width: 768px) {
  .topbar-title {
    font-size: 16px;
  }

  .messages {
    padding: 12px;
  }

  .input-area {
    padding: 12px;
  }
}
</style>
