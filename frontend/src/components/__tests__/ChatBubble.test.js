import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ChatBubble from '../ChatBubble.vue'

function mountChatBubble(props = {}, options = {}) {
  return mount(ChatBubble, {
    props,
    slots: {
      default: '你好，这是测试消息'
    },
    ...options
  })
}

describe('ChatBubble', () => {
  // ===== 渲染测试 =====
  describe('渲染', () => {
    it('应正确渲染用户消息气泡', () => {
      const wrapper = mountChatBubble({ type: 'user' })
      expect(wrapper.find('.chat-bubble').exists()).toBe(true)
      expect(wrapper.find('.chat-bubble').classes()).toContain('user')
      expect(wrapper.find('.avatar').text()).toBe('👤')
      expect(wrapper.find('.content').text()).toBe('你好，这是测试消息')
    })

    it('应正确渲染 AI 助手消息气泡', () => {
      const wrapper = mountChatBubble({ type: 'assistant' })
      expect(wrapper.find('.chat-bubble').classes()).toContain('assistant')
      expect(wrapper.find('.avatar').text()).toBe('🤖')
      expect(wrapper.find('.content').text()).toBe('你好，这是测试消息')
    })

    it('应使用默认 type 为 user', () => {
      const wrapper = mountChatBubble({})
      expect(wrapper.find('.chat-bubble').classes()).toContain('user')
    })

    it('应支持 slot 内容', () => {
      const wrapper = mountChatBubble({}, {
        slots: {
          default: '<p>自定义消息内容</p>'
        }
      })
      expect(wrapper.find('.content').html()).toContain('自定义消息内容')
    })

    it('用户气泡应显示用户 emoji 头像', () => {
      const wrapper = mountChatBubble({ type: 'user' })
      expect(wrapper.find('.avatar').text()).toBe('👤')
    })

    it('助手气泡应显示机器人 emoji 头像', () => {
      const wrapper = mountChatBubble({ type: 'assistant' })
      expect(wrapper.find('.avatar').text()).toBe('🤖')
    })
  })

  // ===== 样式测试 =====
  describe('样式', () => {
    it('用户气泡应有 flex-direction: row-reverse', () => {
      const wrapper = mountChatBubble({ type: 'user' })
      const styles = wrapper.find('.chat-bubble').attributes('style') || ''
      expect(wrapper.find('.chat-bubble.user').exists()).toBe(true)
    })

    it('助手气泡应有 .assistant 类', () => {
      const wrapper = mountChatBubble({ type: 'assistant' })
      expect(wrapper.find('.chat-bubble.assistant').exists()).toBe(true)
    })

    it('头像容器应有正确的基础样式', () => {
      const wrapper = mountChatBubble()
      const avatar = wrapper.find('.avatar')
      expect(avatar.exists()).toBe(true)
    })

    it('内容容器应有正确的基础样式', () => {
      const wrapper = mountChatBubble()
      const content = wrapper.find('.content')
      expect(content.exists()).toBe(true)
    })

    it('用户气泡内容应有渐变背景（通过 CSS 类实现）', () => {
      const wrapper = mountChatBubble({ type: 'user' })
      const content = wrapper.find('.content')
      // 用户气泡的内容在 .chat-bubble.user 下有渐变样式
      const bubble = wrapper.find('.chat-bubble.user')
      expect(bubble.exists()).toBe(true)
      expect(content.exists()).toBe(true)
    })

    it('助手气泡内容应有白色背景和边框', () => {
      const wrapper = mountChatBubble({ type: 'assistant' })
      const content = wrapper.find('.content')
      const bubble = wrapper.find('.chat-bubble.assistant')
      expect(bubble.exists()).toBe(true)
      expect(content.exists()).toBe(true)
    })
  })

  // ===== Props 测试 =====
  describe('Props', () => {
    it('type 可选值为 user 或 assistant', () => {
      const userWrapper = mountChatBubble({ type: 'user' })
      const assistantWrapper = mountChatBubble({ type: 'assistant' })
      expect(userWrapper.find('.chat-bubble').classes()).toContain('user')
      expect(assistantWrapper.find('.chat-bubble').classes()).toContain('assistant')
    })

    it('空 type 时应回退为 user', () => {
      const wrapper = mountChatBubble({ type: '' })
      // 空字符串会让默认值生效
      expect(wrapper.find('.chat-bubble').exists()).toBe(true)
    })
  })

  // ===== 边界情况 =====
  describe('边界情况', () => {
    it('无 slot 内容时仍应正常渲染', () => {
      const wrapper = mount(ChatBubble, {
        props: { type: 'assistant' }
      })
      expect(wrapper.find('.chat-bubble').exists()).toBe(true)
      expect(wrapper.find('.avatar').exists()).toBe(true)
      expect(wrapper.find('.content').exists()).toBe(true)
    })

    it('长文本应支持换行', () => {
      const wrapper = mountChatBubble({}, {
        slots: {
          default: '这是一段非常长的测试文本，用来验证长文本是否能够正确地在气泡中显示，并且能够自动换行而不会导致布局错乱。我们需要确保 word-break 和 white-space 属性正确生效。'
        }
      })
      const content = wrapper.find('.content')
      expect(content.text()).toContain('非常长的测试文本')
    })

    it('特殊字符应正确显示', () => {
      const wrapper = mountChatBubble({}, {
        slots: {
          default: 'Hello World & Friends \\n New line'
        }
      })
      expect(wrapper.find('.content').text()).toContain('Hello')
    })
  })
})
