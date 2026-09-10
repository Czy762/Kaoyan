import request from './request'

export default {
  create(data) {
    return request.post('/period-plans', data)
  },
  get(planId) {
    return request.get(`/period-plans/${planId}`)
  },
  replan(planId, data) {
    return request.post(`/period-plans/${planId}/replan`, data)
  },
  updateLocks(planId, data) {
    return request.post(`/period-plans/${planId}/locks`, data)
  },
  checkin(planId, data) {
    return request.post(`/period-plans/${planId}/checkins`, data)
  },
  nutrition(planId) {
    return request.get(`/period-plans/${planId}/nutrition`)
  }
}
