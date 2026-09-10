import request, { postSse } from './request'

const upload = (path, file, fields = {}, onUploadProgress) => {
  const form = new FormData()
  form.append('file', file)
  Object.entries(fields).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') form.append(key, String(value))
  })
  return request.post(path, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress
  })
}

export default {
  listConversations(params) {
    return request.get('/conversations', { params })
  },
  getConversation(conversationId) {
    return request.get(`/conversations/${conversationId}`)
  },
  streamTurn(conversationId, data, options) {
    return postSse(`/conversations/${conversationId}/turns`, data, options)
  },
  transcribe(file, onUploadProgress) {
    return upload('/uploads/transcriptions', file, { kind: 'audio' }, onUploadProgress)
  },
  uploadAttachment(file, kind, profileId, onUploadProgress) {
    return upload('/uploads', file, { kind, profile_id: profileId }, onUploadProgress)
  },
  deleteConversation(conversationId) {
    return request.delete(`/conversations/${conversationId}`)
  },
  listConversations(params) {
    return request.get('/conversations', { params })
  }
}
