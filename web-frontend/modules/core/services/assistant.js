async function streamEvents({ baseUrl, token, path, payload, onEvent, signal }) {
  let response
  try {
    response = await fetch(`${baseUrl.replace(/\/$/, '')}${path}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `JWT ${token}`,
      },
      body: JSON.stringify(payload || {}),
      signal,
    })
  } catch (error) {
    const wrapped = new Error(error.message || 'Network error')
    wrapped.assistantStage = 'pre'
    wrapped.name = error.name || 'Error'
    wrapped.handler = {
      code: 'ERROR_ASSISTANT_UNAVAILABLE',
      response: { status: 0, data: {} },
    }
    throw wrapped
  }

  if (!response.ok) {
    let data = {}
    try {
      data = await response.json()
    } catch (e) {
      data = {}
    }
    const wrapped = new Error(data.detail || data.error || 'Request failed')
    wrapped.assistantStage = 'pre'
    wrapped.handler = {
      code: data.error || 'ERROR_ASSISTANT_PROVIDER_ERROR',
      response: { status: response.status, data },
    }
    throw wrapped
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  const processBlock = (block) => {
    const dataLines = block
      .split('\n')
      .filter((line) => line.startsWith('data: '))
      .map((line) => line.slice(6))
    if (!dataLines.length) {
      return
    }
    let event
    try {
      event = JSON.parse(dataLines.join('\n'))
    } catch (e) {
      return
    }
    if (event.type === 'error') {
      const error = new Error('Assistant stream error')
      error.assistantStage = 'stream'
      error.handler = {
        code: event.code || 'ERROR_ASSISTANT_PROVIDER_ERROR',
        response: { status: 500, data: event },
      }
      throw error
    }
    onEvent(event)
  }

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) {
        break
      }
      buffer += decoder.decode(value, { stream: true })
      buffer = buffer.replace(/\r\n/g, '\n')
      const blocks = buffer.split('\n\n')
      buffer = blocks.pop()
      for (const block of blocks) {
        processBlock(block)
      }
    }
    buffer += decoder.decode()
    if (buffer.trim()) {
      processBlock(buffer.replace(/\r\n/g, '\n'))
    }
  } finally {
    try {
      reader.releaseLock()
    } catch (e) {
      // The reader is already closed.
    }
  }
}

export function extractFilenameFromDisposition(disposition, fallback) {
  if (!disposition || typeof disposition !== 'string') {
    return fallback
  }
  const utf8Match = /filename\*\s*=\s*(?:UTF-8'')?([^;]+)/i.exec(disposition)
  if (utf8Match) {
    const candidate = utf8Match[1].trim().replace(/^"|"$/g, '')
    try {
      const decoded = decodeURIComponent(candidate)
      if (decoded) {
        return decoded
      }
    } catch (e) {
      if (candidate) {
        return candidate
      }
    }
  }
  const match = /filename\s*=\s*"?([^";]+)"?/i.exec(disposition)
  if (match && match[1].trim()) {
    return match[1].trim()
  }
  return fallback
}

export function triggerBlobDownload(blob, filename) {
  if (typeof document === 'undefined' || typeof URL === 'undefined') {
    return
  }
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.style.display = 'none'
  document.body.appendChild(link)
  try {
    link.click()
  } finally {
    document.body.removeChild(link)
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
}

export async function resolveAssistantErrorDetail(error) {
  const data = error?.response?.data
  let payload = data
  if (data && typeof data === 'object' && typeof data.text === 'function') {
    // Blob error bodies (blob exports) must be read as text before parsing.
    try {
      const text = await data.text()
      payload = text ? JSON.parse(text) : null
    } catch (e) {
      payload = null
    }
  }
  if (payload && typeof payload === 'object') {
    if (typeof payload.error === 'string' && payload.error) {
      return payload.error
    }
    if (typeof payload.detail === 'string' && payload.detail) {
      return payload.detail
    }
  }
  if (error?.handler?.code) {
    return String(error.handler.code)
  }
  if (error?.response?.status) {
    return `HTTP ${error.response.status}`
  }
  return ''
}

export default (client) => {
  return {
    fetchAll(workspaceId) {
      return client.get('/assistant/chat/', {
        params: { workspace_id: workspaceId },
      })
    },
    fetchModels(workspaceId) {
      return client.get('/assistant/models/', {
        params: { workspace_id: workspaceId },
      })
    },
    create(workspaceId, title = '') {
      return client.post('/assistant/chat/', {
        workspace_id: workspaceId,
        title,
      })
    },
    fetchMessages(chatUuid) {
      return client.get(`/assistant/chat/${chatUuid}/messages/`)
    },
    streamMessage({ baseUrl, token, chatUuid, message, model, onEvent, signal }) {
      const payload = { message }
      if (model) {
        payload.model = model
      }
      return streamEvents({
        baseUrl,
        token,
        path: `/api/assistant/chat/${chatUuid}/messages/`,
        payload,
        onEvent,
        signal,
      })
    },
    regenerate({ baseUrl, token, chatUuid, model, onEvent, signal }) {
      const payload = {}
      if (model) {
        payload.model = model
      }
      return streamEvents({
        baseUrl,
        token,
        path: `/api/assistant/chat/${chatUuid}/regenerate/`,
        payload,
        onEvent,
        signal,
      })
    },
    cancel(chatUuid) {
      return client.post(`/assistant/chat/${chatUuid}/cancel/`)
    },
    confirmAction(chatUuid, actionId) {
      return client.post(
        `/assistant/chat/${chatUuid}/actions/${actionId}/confirm/`
      )
    },
    rejectAction(chatUuid, actionId) {
      return client.post(
        `/assistant/chat/${chatUuid}/actions/${actionId}/reject/`
      )
    },
    undoAction(chatUuid, actionId) {
      return client.post(
        `/assistant/chat/${chatUuid}/actions/${actionId}/undo/`
      )
    },
    sendFeedback(chatUuid, messageId, feedback) {
      return client.post(
        `/assistant/chat/${chatUuid}/messages/${messageId}/feedback/`,
        { feedback }
      )
    },
    delete(chatUuid) {
      return client.delete(`/assistant/chat/${chatUuid}/messages/`)
    },
    fetchSchedules(workspaceId) {
      return client.get('/assistant/schedules/', {
        params: { workspace_id: workspaceId },
      })
    },
    createSchedule(workspaceId, payload) {
      return client.post('/assistant/schedules/', {
        workspace_id: workspaceId,
        ...payload,
      })
    },
    updateSchedule(scheduleId, payload) {
      return client.patch(`/assistant/schedules/${scheduleId}/`, payload)
    },
    deleteSchedule(scheduleId) {
      return client.delete(`/assistant/schedules/${scheduleId}/`)
    },
    runSchedule(scheduleId) {
      return client.post(`/assistant/schedules/${scheduleId}/run/`)
    },
    fetchMemory(workspaceId) {
      return client.get('/assistant/memory/', {
        params: { workspace_id: workspaceId },
      })
    },
    createMemory(workspaceId, content) {
      return client.post('/assistant/memory/', {
        workspace_id: workspaceId,
        content,
      })
    },
    deleteMemory(memoryId) {
      return client.delete(`/assistant/memory/${memoryId}/`)
    },
    fetchDocuments(workspaceId) {
      return client.get('/assistant/documents/', {
        params: { workspace_id: workspaceId },
      })
    },
    uploadDocument(workspaceId, file) {
      const formData = new FormData()
      formData.append('workspace_id', workspaceId)
      formData.append('file', file)
      // Override the client's JSON default content type so axios sends
      // multipart/form-data with the boundary expected by DRF.
      return client.post('/assistant/documents/', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      })
    },
    deleteDocument(documentId) {
      return client.delete(`/assistant/documents/${documentId}/`)
    },
    fetchUsage(workspaceId) {
      return client.get('/assistant/usage/', {
        params: { workspace_id: workspaceId },
      })
    },
    exportChat(chatUuid, format) {
      return client.get(`/assistant/chat/${chatUuid}/export/`, {
        params: { format },
        headers: { Accept: '*/*' },
        responseType: 'blob',
      })
    },
    exportWorkspace(workspaceId) {
      return client.get('/assistant/export/', {
        params: { workspace_id: workspaceId },
        headers: { Accept: '*/*' },
        responseType: 'blob',
      })
    },
  }
}
