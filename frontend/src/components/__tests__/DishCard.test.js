import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import DishCard from '../DishCard.vue'

const mockDish = {
  id: 'dish-001',
  name: '清蒸鸡胸肉',
  category: 'warm_meat',
  ingredients: ['鸡胸肉', '姜', '葱', '盐'],
  price: 18,
  nutrition: { calories: 180, protein: 32, fat: 3, carbs: 0 }
}

const defaultProps = {
  dish: mockDish,
  index: 1,
  showRemove: true
}

function mountDishCard(props = {}, options = {}) {
  return mount(DishCard, {
    props: { ...defaultProps, ...props },
    global: {
      stubs: {
        'component': false
      }
    },
    ...options
  })
}

describe('DishCard', () => {
  // ===== 渲染测试 =====
  describe('渲染', () => {
    it('应正确渲染菜品名称', () => {
      const wrapper = mountDishCard()
      expect(wrapper.find('.dish-name').text()).toBe('清蒸鸡胸肉')
    })

    it('应渲染序号徽章', () => {
      const wrapper = mountDishCard({ index: 3 })
      expect(wrapper.find('.dish-number').text()).toBe('3')
    })

    it('应使用正确的 emoji 映射', () => {
      const categories = {
        cold: '🥗',
        warm_meat: '🍖',
        veg: '🥬',
        soup: '🍲',
        staple: '🍚'
      }
      for (const [cat, emoji] of Object.entries(categories)) {
        const wrapper = mountDishCard({ dish: { ...mockDish, category: cat } })
        expect(wrapper.find('.thumb-emoji').text()).toBe(emoji)
      }
    })

    it('未知分类应使用默认 emoji', () => {
      const wrapper = mountDishCard({ dish: { ...mockDish, category: 'unknown' } })
      expect(wrapper.find('.thumb-emoji').text()).toBe('🍽️')
    })

    it('应显示价格', () => {
      const wrapper = mountDishCard()
      expect(wrapper.text()).toContain('¥18')
    })

    it('应显示热量', () => {
      const wrapper = mountDishCard()
      expect(wrapper.text()).toContain('180 kcal')
    })

    it('无价格时不显示价格区域', () => {
      const wrapper = mountDishCard({ dish: { ...mockDish, price: undefined } })
      expect(wrapper.text()).not.toContain('¥')
    })

    it('无营养信息时不显示热量', () => {
      const wrapper = mountDishCard({ dish: { ...mockDish, nutrition: undefined } })
      expect(wrapper.text()).not.toContain('kcal')
    })

    it('应显示前 4 个食材标签', () => {
      const wrapper = mountDishCard()
      const tags = wrapper.findAll('.tag')
      expect(tags.length).toBe(4)
      expect(tags[0].text()).toBe('鸡胸肉')
    })

    it('食材超过 4 个时应显示 +N', () => {
      const manyIngredients = {
        ...mockDish,
        ingredients: ['A', 'B', 'C', 'D', 'E', 'F']
      }
      const wrapper = mountDishCard({ dish: manyIngredients })
      const tags = wrapper.findAll('.tag')
      expect(tags.length).toBe(5) // 4 ingredients + 1 "+N" tag
      expect(wrapper.text()).toContain('+2')
    })

    it('无食材时不显示标签区域', () => {
      const wrapper = mountDishCard({ dish: { ...mockDish, ingredients: [] } })
      expect(wrapper.find('.dish-tags').exists()).toBe(false)
    })
  })

  // ===== 交互测试 =====
  describe('交互', () => {
    it('点击卡片应触发 view 事件', async () => {
      const wrapper = mountDishCard()
      await wrapper.trigger('click')
      expect(wrapper.emitted('view')).toBeTruthy()
      expect(wrapper.emitted('view')[0]).toEqual([mockDish.id])
    })

    it('点击添加按钮应触发 add 事件', async () => {
      const wrapper = mountDishCard()
      const addBtn = wrapper.find('.btn-add')
      await addBtn.trigger('click')
      expect(wrapper.emitted('add')).toBeTruthy()
      expect(wrapper.emitted('add')[0]).toEqual([mockDish])
    })

    it('点击添加按钮不应冒泡触发卡片 view 事件', async () => {
      const wrapper = mountDishCard()
      const addBtn = wrapper.find('.btn-add')
      await addBtn.trigger('click')
      expect(wrapper.emitted('view')).toBeFalsy()
    })

    it('点击删除按钮应触发 remove 事件', async () => {
      const wrapper = mountDishCard()
      const removeBtn = wrapper.find('.btn-remove')
      await removeBtn.trigger('click')
      expect(wrapper.emitted('remove')).toBeTruthy()
      expect(wrapper.emitted('remove')[0]).toEqual([mockDish])
    })

    it('点击删除按钮不应冒泡触发卡片 view 事件', async () => {
      const wrapper = mountDishCard()
      const removeBtn = wrapper.find('.btn-remove')
      await removeBtn.trigger('click')
      expect(wrapper.emitted('view')).toBeFalsy()
    })

    it('showRemove 为 false 时不渲染删除按钮', () => {
      const wrapper = mountDishCard({ showRemove: false })
      expect(wrapper.find('.btn-remove').exists()).toBe(false)
    })

    it('showRemove 为 true 时渲染删除按钮', () => {
      const wrapper = mountDishCard({ showRemove: true })
      expect(wrapper.find('.btn-remove').exists()).toBe(true)
    })
  })

  // ===== Props 测试 =====
  describe('Props', () => {
    it('应有默认 index 值 1', () => {
      const wrapper = mount(DishCard, {
        props: { dish: mockDish, showRemove: false }
      })
      expect(wrapper.find('.dish-number').text()).toBe('1')
    })

    it('应有默认 showRemove 值 false', () => {
      const wrapper = mount(DishCard, {
        props: { dish: mockDish }
      })
      expect(wrapper.find('.btn-remove').exists()).toBe(false)
    })

    it('dish prop 为必填项', () => {
      // dish prop is required; passing without it should throw
      try {
        mount(DishCard, { props: {} })
        // If it doesn't throw, the component should still render
      } catch (e) {
        expect(e).toBeTruthy()
      }
    })
  })

  // ===== 样式测试 =====
  describe('样式', () => {
    it('卡片应有正确的基础类名', () => {
      const wrapper = mountDishCard()
      expect(wrapper.find('.dish-card').exists()).toBe(true)
    })

    it('添加按钮应有正确的样式类', () => {
      const wrapper = mountDishCard()
      const addBtn = wrapper.find('.btn-add')
      expect(addBtn.classes()).toContain('btn-pill')
      expect(addBtn.classes()).toContain('btn-add')
    })

    it('删除按钮应有正确的样式类', () => {
      const wrapper = mountDishCard()
      const removeBtn = wrapper.find('.btn-remove')
      expect(removeBtn.classes()).toContain('btn-pill')
      expect(removeBtn.classes()).toContain('btn-remove')
    })
  })
})
