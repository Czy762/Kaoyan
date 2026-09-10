import request from '@/utils/request'

export default {
  // 登录
  login(data) {
    return request.post('/auth/login', data)
  },
  
  // 注册
  register(data) {
    return request.post('/auth/register', data)
  },
  
  // 登出
  logout() {
    return request.post('/auth/logout')
  },
  
  // 获取当前用户信息
  getMe() {
    return request.get('/auth/me')
  },
  
  // 修改密码
  changePassword(data) {
    return request.post('/auth/change-password', data)
  }
}
