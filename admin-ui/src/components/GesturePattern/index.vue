<template>
  <div
    ref="containerRef"
    class="gesture-pattern"
    :class="{ 'is-readonly': readonly, 'is-disabled': disabled }"
    @pointermove.prevent="handlePointerMove"
    @pointerup="handlePointerEnd"
    @pointercancel="handlePointerEnd"
    @pointerleave="handlePointerLeave"
  >
    <svg class="gesture-pattern__svg" viewBox="0 0 100 100" preserveAspectRatio="none">
      <polyline
        v-if="linePoints"
        :points="linePoints"
        class="gesture-pattern__line"
      />
      <line
        v-if="active && tailPoint && selectedNodePoints.length"
        class="gesture-pattern__line gesture-pattern__line--tail"
        :x1="selectedNodePoints[selectedNodePoints.length - 1].x"
        :y1="selectedNodePoints[selectedNodePoints.length - 1].y"
        :x2="tailPoint.x"
        :y2="tailPoint.y"
      />
    </svg>

    <button
      v-for="node in nodes"
      :key="node.id"
      type="button"
      class="gesture-pattern__node"
      :class="{ 'is-active': currentPath.includes(node.id) }"
      :style="{ left: `${node.x}%`, top: `${node.y}%` }"
      :disabled="readonly || disabled"
      @pointerdown.prevent="handleNodePointerDown($event, node.id)"
    >
      <span class="gesture-pattern__dot" />
    </button>
  </div>
</template>

<script setup>
const props = defineProps({
  modelValue: {
    type: String,
    default: "",
  },
  readonly: {
    type: Boolean,
    default: false,
  },
  disabled: {
    type: Boolean,
    default: false,
  },
});

const emit = defineEmits(["update:modelValue", "complete"]);

const containerRef = ref(null);
const active = ref(false);
const tailPoint = ref(null);
const currentPath = ref([]);

const nodes = [
  { id: 1, x: 16.67, y: 16.67 },
  { id: 2, x: 50, y: 16.67 },
  { id: 3, x: 83.33, y: 16.67 },
  { id: 4, x: 16.67, y: 50 },
  { id: 5, x: 50, y: 50 },
  { id: 6, x: 83.33, y: 50 },
  { id: 7, x: 16.67, y: 83.33 },
  { id: 8, x: 50, y: 83.33 },
  { id: 9, x: 83.33, y: 83.33 },
];

const nodeMap = Object.fromEntries(nodes.map((node) => [node.id, node]));

const selectedNodePoints = computed(() =>
  currentPath.value.map((id) => nodeMap[id]).filter(Boolean)
);

const linePoints = computed(() =>
  selectedNodePoints.value.length
    ? selectedNodePoints.value.map((point) => `${point.x},${point.y}`).join(" ")
    : ""
);

function normalizeGestureValue(value) {
  const normalized = [];
  String(value || "")
    .split("")
    .forEach((char) => {
      const id = Number(char);
      if (nodeMap[id] && !normalized.includes(id)) {
        normalized.push(id);
      }
    });
  return normalized;
}

watch(
  () => props.modelValue,
  (value) => {
    if (active.value) {
      return;
    }
    currentPath.value = normalizeGestureValue(value);
  },
  { immediate: true }
);

function updateValue() {
  emit("update:modelValue", currentPath.value.join(""));
}

function getRelativePoint(event) {
  if (!containerRef.value) {
    return null;
  }
  const rect = containerRef.value.getBoundingClientRect();
  if (!rect.width || !rect.height) {
    return null;
  }
  return {
    x: ((event.clientX - rect.left) / rect.width) * 100,
    y: ((event.clientY - rect.top) / rect.height) * 100,
  };
}

function findNodeIdByPoint(point) {
  if (!point) {
    return null;
  }

  const threshold = 12;
  let match = null;
  let minDistance = Number.POSITIVE_INFINITY;

  nodes.forEach((node) => {
    const dx = point.x - node.x;
    const dy = point.y - node.y;
    const distance = Math.sqrt(dx * dx + dy * dy);
    if (distance <= threshold && distance < minDistance) {
      minDistance = distance;
      match = node.id;
    }
  });

  return match;
}

function appendNode(nodeId) {
  if (!nodeId || currentPath.value.includes(nodeId)) {
    return;
  }
  currentPath.value = [...currentPath.value, nodeId];
  updateValue();
}

function startGesture(event, nodeId) {
  if (props.readonly || props.disabled) {
    return;
  }

  active.value = true;
  currentPath.value = [];
  appendNode(nodeId);
  tailPoint.value = getRelativePoint(event);
}

function handleNodePointerDown(event, nodeId) {
  startGesture(event, nodeId);
}

function handlePointerMove(event) {
  if (!active.value || props.readonly || props.disabled) {
    return;
  }

  const point = getRelativePoint(event);
  tailPoint.value = point;
  appendNode(findNodeIdByPoint(point));
}

function handlePointerEnd() {
  if (!active.value) {
    return;
  }
  active.value = false;
  tailPoint.value = null;
  updateValue();
  emit("complete", currentPath.value.join(""));
}

function handlePointerLeave(event) {
  if (!active.value || !containerRef.value) {
    return;
  }

  const rect = containerRef.value.getBoundingClientRect();
  const inside = (
    event.clientX >= rect.left
    && event.clientX <= rect.right
    && event.clientY >= rect.top
    && event.clientY <= rect.bottom
  );
  if (!inside) {
    handlePointerEnd();
  }
}
</script>

<style scoped>
.gesture-pattern {
  position: relative;
  width: 240px;
  aspect-ratio: 1;
  border-radius: 20px;
  background: linear-gradient(180deg, #f8fbff 0%, #eef5ff 100%);
  border: 1px solid #dbe7ff;
  user-select: none;
  touch-action: none;
}

.gesture-pattern.is-readonly {
  background: linear-gradient(180deg, #f9fafb 0%, #f3f4f6 100%);
}

.gesture-pattern.is-disabled {
  opacity: 0.65;
}

.gesture-pattern__svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  overflow: visible;
}

.gesture-pattern__line {
  fill: none;
  stroke: #409eff;
  stroke-width: 3.2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.gesture-pattern__line--tail {
  stroke-dasharray: 4 6;
}

.gesture-pattern__node {
  position: absolute;
  width: 24%;
  aspect-ratio: 1;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  border: 2px solid #bfd5ff;
  background: rgba(255, 255, 255, 0.92);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
}

.gesture-pattern__node.is-active {
  border-color: #409eff;
  background: rgba(64, 158, 255, 0.14);
  box-shadow: 0 0 0 6px rgba(64, 158, 255, 0.12);
}

.gesture-pattern__node:disabled {
  cursor: default;
}

.gesture-pattern__dot {
  width: 20%;
  aspect-ratio: 1;
  border-radius: 50%;
  background: #9bbcf7;
}

.gesture-pattern__node.is-active .gesture-pattern__dot {
  background: #409eff;
}
</style>
