<template>
  <div v-if="visible" class="dialog-overlay" @click.self="close">
    <div class="dialog-box">
      <div class="dialog-header">
        <span class="dialog-title">{{ title }}</span>
        <button class="dialog-close" @click="close">&times;</button>
      </div>
      <div class="dialog-body">
        <!-- Add/Edit Node -->
        <template v-if="mode === 'add-node' || mode === 'edit-node'">
          <div class="field">
            <label>名称</label>
            <input v-model="form.name" placeholder="实体名称" />
          </div>
          <div class="field">
            <label>类型</label>
            <input v-model="form.entity_type" placeholder="如 Person, Organization" />
          </div>
          <div class="field">
            <label>描述</label>
            <textarea v-model="form.description" placeholder="实体描述（可选）" rows="3"></textarea>
          </div>
        </template>

        <!-- Add Edge -->
        <template v-if="mode === 'add-edge'">
          <div class="field">
            <label>源节点</label>
            <select v-model="form.source_node_uuid">
              <option value="">选择源节点</option>
              <option v-for="n in nodes" :key="n.uuid_" :value="n.uuid_">{{ n.name }}</option>
            </select>
          </div>
          <div class="field">
            <label>目标节点</label>
            <select v-model="form.target_node_uuid">
              <option value="">选择目标节点</option>
              <option v-for="n in nodes" :key="n.uuid_" :value="n.uuid_">{{ n.name }}</option>
            </select>
          </div>
          <div class="field">
            <label>关系类型</label>
            <input v-model="form.edge_type" placeholder="如 KNOWS, WORKS_AT" />
          </div>
          <div class="field">
            <label>描述</label>
            <textarea v-model="form.description" placeholder="关系描述（可选）" rows="2"></textarea>
          </div>
        </template>
      </div>
      <div class="dialog-footer">
        <button class="btn-cancel" @click="close">取消</button>
        <button class="btn-confirm" @click="confirm" :disabled="!isValid">
          {{ mode.startsWith('edit') ? '保存' : '添加' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  visible: Boolean,
  mode: { type: String, default: 'add-node' },
  title: { type: String, default: '' },
  initialData: { type: Object, default: () => ({}) },
  nodes: { type: Array, default: () => [] },
})

const emit = defineEmits(['close', 'confirm'])

const form = ref({})

watch(() => props.visible, (val) => {
  if (val) {
    if (props.mode === 'edit-node') {
      form.value = {
        name: props.initialData.name || '',
        entity_type: (props.initialData.labels || ['Entity'])[0],
        description: props.initialData.summary || '',
      }
    } else if (props.mode === 'add-edge') {
      form.value = {
        source_node_uuid: props.initialData.source_node_uuid || '',
        target_node_uuid: props.initialData.target_node_uuid || '',
        edge_type: '',
        description: '',
      }
    } else {
      form.value = { name: '', entity_type: 'Entity', description: '' }
    }
  }
})

const isValid = computed(() => {
  if (props.mode === 'add-node' || props.mode === 'edit-node') {
    return !!form.value.name?.trim()
  }
  if (props.mode === 'add-edge') {
    return form.value.source_node_uuid && form.value.target_node_uuid && form.value.edge_type?.trim()
  }
  return false
})

const close = () => emit('close')
const confirm = () => {
  if (isValid.value) {
    emit('confirm', { ...form.value })
  }
}
</script>

<style scoped>
.dialog-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.dialog-box {
  background: #FFF;
  border-radius: 8px;
  width: 400px;
  max-width: 90vw;
  box-shadow: 0 8px 32px rgba(0,0,0,0.12);
}

.dialog-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid #EAEAEA;
}

.dialog-title {
  font-weight: 600;
  font-size: 14px;
}

.dialog-close {
  background: none;
  border: none;
  font-size: 20px;
  color: #999;
  cursor: pointer;
}

.dialog-close:hover { color: #333; }

.dialog-body {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.field label {
  display: block;
  font-size: 11px;
  font-weight: 600;
  color: #666;
  margin-bottom: 6px;
  text-transform: uppercase;
}

.field input,
.field textarea,
.field select {
  width: 100%;
  border: 1px solid #E0E0E0;
  border-radius: 4px;
  padding: 8px 10px;
  font-size: 13px;
  outline: none;
  font-family: inherit;
  box-sizing: border-box;
}

.field input:focus,
.field textarea:focus,
.field select:focus {
  border-color: #000;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding: 16px 20px;
  border-top: 1px solid #EAEAEA;
}

.btn-cancel {
  padding: 8px 16px;
  border: 1px solid #E0E0E0;
  border-radius: 4px;
  background: #FFF;
  font-size: 12px;
  cursor: pointer;
}

.btn-cancel:hover { background: #F5F5F5; }

.btn-confirm {
  padding: 8px 16px;
  border: none;
  border-radius: 4px;
  background: #000;
  color: #FFF;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.btn-confirm:hover:not(:disabled) { opacity: 0.8; }
.btn-confirm:disabled { background: #CCC; cursor: not-allowed; }
</style>
