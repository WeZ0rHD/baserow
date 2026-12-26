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
    async streamMessage({
      baseUrl,
      token,
      chatUuid,
      message,
      model,
      onEvent,
      signal,
    }) {
      const payload = { message }
      if (model) {
        payload.model = model
      }

      let response
      try {
        response = await fetch(
          `${baseUrl.replace(/\/$/, '')}/api/assistant/chat/${chatUuid}/messages/`,
          {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              Authorization: `JWT ${token}`,
            },
            body: JSON.stringify(payload),
            signal,
          }
        )
      } catch (error) {
        const wrapped = new Error(error.message || 'Network error')
        wrapped.assistantStage = 'pre'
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
    },
    delete(chatUuid) {
      return client.delete(`/assistant/chat/${chatUuid}/messages/`)
    },
  }
}
