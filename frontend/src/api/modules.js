import request from './request'

export const authAPI = {
  login: (data) => request.post('/auth/login', data),
  register: (data) => request.post('/auth/register', data),
  getMe: () => request.get('/auth/me'),
  changePassword: (data) => request.post('/auth/change-password', data),
  logout: () => request.post('/auth/logout'),
  // 忘记密码：先提交申请，管理员发一次性重置码，再用码改密
  requestPasswordReset: (data) => request.post('/auth/password-reset/request', data),
  confirmPasswordReset: (data) => request.post('/auth/password-reset/confirm', data),
}
