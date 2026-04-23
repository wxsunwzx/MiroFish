<template>
  <nav class="workflow-nav" aria-label="工作流步骤导航">
    <button
      v-for="step in workflowSteps"
      :key="step.index"
      class="workflow-nav-item"
      :class="{
        active: step.index === currentStep,
        reached: step.index < currentStep,
        disabled: !step.enabled
      }"
      :disabled="!step.enabled"
      :aria-current="step.index === currentStep ? 'step' : undefined"
      :title="step.enabled ? `跳转到 ${step.label}` : step.disabledReason"
      @click="goToStep(step)"
    >
      <span class="step-index">{{ step.index }}</span>
      <span class="step-label">{{ step.label }}</span>
    </button>
  </nav>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps({
  currentStep: {
    type: Number,
    required: true
  },
  projectId: {
    type: [String, Number],
    default: ''
  },
  simulationId: {
    type: [String, Number],
    default: ''
  },
  reportId: {
    type: [String, Number],
    default: ''
  }
})

const router = useRouter()

const hasValue = (value) => value !== null && value !== undefined && String(value).length > 0

const workflowSteps = computed(() => [
  {
    index: 1,
    label: '图谱构建',
    routeName: 'Process',
    params: { projectId: props.projectId },
    enabled: hasValue(props.projectId),
    disabledReason: '项目加载后可跳转'
  },
  {
    index: 2,
    label: '环境搭建',
    routeName: 'Simulation',
    params: { simulationId: props.simulationId },
    enabled: hasValue(props.simulationId),
    disabledReason: '模拟环境创建后可跳转'
  },
  {
    index: 3,
    label: '开始模拟',
    routeName: 'SimulationRun',
    params: { simulationId: props.simulationId },
    enabled: hasValue(props.simulationId),
    disabledReason: '模拟环境创建后可跳转'
  },
  {
    index: 4,
    label: '报告生成',
    routeName: 'Report',
    params: { reportId: props.reportId },
    enabled: hasValue(props.reportId),
    disabledReason: '报告任务创建后可跳转'
  },
  {
    index: 5,
    label: '深度互动',
    routeName: 'Interaction',
    params: { reportId: props.reportId },
    enabled: hasValue(props.reportId),
    disabledReason: '报告任务创建后可跳转'
  }
])

const goToStep = (step) => {
  if (!step.enabled || step.index === props.currentStep) return
  router.push({ name: step.routeName, params: step.params })
}
</script>

<style scoped>
.workflow-nav {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 24px;
  border-bottom: 1px solid #EAEAEA;
  background: #FAFAFA;
  overflow-x: auto;
}

.workflow-nav-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 1px solid #E0E0E0;
  border-radius: 999px;
  background: #FFF;
  color: #666;
  padding: 6px 12px 6px 8px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.2s ease;
}

.workflow-nav-item:not(.disabled):hover {
  border-color: #000;
  color: #000;
  transform: translateY(-1px);
}

.workflow-nav-item.active {
  border-color: #000;
  background: #000;
  color: #FFF;
  cursor: default;
}

.workflow-nav-item.reached:not(.active) {
  border-color: #BDBDBD;
  color: #222;
}

.workflow-nav-item.disabled {
  opacity: 0.38;
  cursor: not-allowed;
}

.step-index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: currentColor;
  color: #FFF;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
}

.workflow-nav-item.active .step-index {
  background: #FFF;
  color: #000;
}

.step-label {
  line-height: 1;
}
</style>
