import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { ElLoading } from 'element-plus'
// 服务式组件样式（message/messageBox/loading/notification；模板组件样式由 unplugin 按需注入）
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import 'element-plus/es/components/loading/style/css'
import 'element-plus/es/components/notification/style/css'
import App from './App.vue'
import router from './router'
import '@/styles/global.scss'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(ElLoading) // 注册 v-loading 指令（按需）
app.mount('#app')
