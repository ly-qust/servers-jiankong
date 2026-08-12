import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AsyncState from '@/components/AsyncState.vue'

describe('AsyncState', () => {
  it('renders explicit collection failure and emits retry', async () => {
    const wrapper = mount(AsyncState, {
      props: { state: 'error', message: '采集器不可用' },
      global: {
        stubs: {
          'el-tooltip': { template: '<div><slot /></div>' },
          'el-button': { template: '<button><slot /></button>' },
        },
      },
    })
    expect(wrapper.text()).toContain('采集器不可用')
    await wrapper.get('button').trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)
  })

  it('renders the ready slot only when data is ready', () => {
    const wrapper = mount(AsyncState, {
      props: { state: 'ready' },
      slots: { default: '<div>真实指标</div>' },
    })
    expect(wrapper.text()).toContain('真实指标')
  })
})
