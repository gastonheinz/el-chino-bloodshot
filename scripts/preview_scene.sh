#!/usr/bin/env bash
# Instant preview helper for any Bloodshot scene in this repository.
# Usage: ./scripts/preview_scene.sh <scene_name> [clay|color|glb|previs|all]
set -euo pipefail

SCENE="${1:-presidente}"
KIND="${2:-all}" # clay | color | glb | previs | all
WORK_DIR="${WORK_DIR:-/content/bloodshot_work}"
OUT_DIR="${OUT_DIR:-/content/${SCENE}_out/preview_fast}"
SIZE="${SIZE:-480x270}"
SPP="${SPP:-2}"
BOUNCES="${BOUNCES:-1}"
GLB_FRAME="${GLB_FRAME:-f0}"

BIN="$WORK_DIR/target/$SCENE"
if [[ ! -x "$BIN" ]]; then
  echo "Binary not found: $BIN — run ./scripts/render_linux.sh build $SCENE first." >&2
  exit 1
fi

if [[ -f /usr/lib64-nvidia/libGLX_nvidia.so.0 ]]; then
  mkdir -p /etc/glvnd/egl_vendor.d /etc/vulkan/icd.d
  printf '{"file_format_version":"1.0.0","ICD":{"library_path":"/usr/lib64-nvidia/libEGL_nvidia.so.0"}}\n' > /etc/glvnd/egl_vendor.d/10_nvidia.json
  printf '{"file_format_version":"1.0.0","ICD":{"library_path":"/usr/lib64-nvidia/libGLX_nvidia.so.0","api_version":"1.3.289"}}\n' > /etc/vulkan/icd.d/nvidia_icd.json
fi

export PATH="$HOME/.local/bin:$HOME/.local/opt/ffmpeg-8.1/bin:$PATH"
export LD_LIBRARY_PATH="$HOME/.local/opt/ffmpeg-8.1/lib:$HOME/.local/opt/wgpu-29/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
if [[ -d /usr/lib64-nvidia && ":$LD_LIBRARY_PATH:" != *":/usr/lib64-nvidia:"* ]]; then
  export LD_LIBRARY_PATH="$LD_LIBRARY_PATH:/usr/lib64-nvidia"
fi
export BLOODSHOT_TRACE="${BLOODSHOT_TRACE:-$([[ -e /dev/nvidia0 ]] && echo wgpu || echo cpu)}"
export BLOODSHOT_SPP="$SPP"
export BLOODSHOT_BOUNCES="$BOUNCES"

mkdir -p "$OUT_DIR"

EXTRA_ARGS=()
if "$BIN" --params 2>/dev/null | grep -q '^mist='; then
  EXTRA_ARGS+=(--set mist=0.0)
fi

run_glb() {
  echo "==> Exporting 3D GLB (${SCENE} @ ${GLB_FRAME})..."
  (cd "$WORK_DIR" && "$BIN" --no-audio --export-glb "$OUT_DIR/${SCENE}_${GLB_FRAME}.glb" --at "$GLB_FRAME")
}

run_strip_clay() {
  local args=("${EXTRA_ARGS[@]}")
  if "$BIN" --params 2>/dev/null | grep -q '^clay='; then
    args+=(--set clay=1.0)
  fi
  echo "==> Rendering 12-frame Clay strip (${SCENE}, ${SIZE}, ${SPP} spp, ${BOUNCES} bounce)..."
  (cd "$WORK_DIR" && "$BIN" --no-audio --size "$SIZE" --scale 1 "${args[@]}" --strip "$OUT_DIR/${SCENE}_strip_clay.png" --frames 12 --cols 4)
}

run_strip_color() {
  echo "==> Rendering 12-frame Color strip (${SCENE}, ${SIZE}, ${SPP} spp, ${BOUNCES} bounce)..."
  (cd "$WORK_DIR" && "$BIN" --no-audio --size "$SIZE" --scale 1 "${EXTRA_ARGS[@]}" --strip "$OUT_DIR/${SCENE}_strip_color.png" --frames 12 --cols 4)
}

run_previs() {
  echo "==> Rendering fast previs MP4 (${SCENE}, ${SIZE} @ 12 fps, ${SPP} spp, ${BOUNCES} bounce)..."
  (cd "$WORK_DIR" && "$BIN" --previs --size "$SIZE" --scale 1 --backend auto "${EXTRA_ARGS[@]}" -o "$OUT_DIR/${SCENE}_previs.mp4")
}

case "$KIND" in
  glb)    run_glb ;;
  clay)   run_strip_clay ;;
  color)  run_strip_color ;;
  previs) run_previs ;;
  all)    run_glb && run_strip_clay && run_strip_color && run_previs ;;
  *) echo "Usage: $0 <scene_name> [clay|color|glb|previs|all]" >&2; exit 2 ;;
esac

ls -lh "$OUT_DIR"
