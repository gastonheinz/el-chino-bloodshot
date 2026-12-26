#!/usr/bin/env bash
# Setup + resumable Linux/Colab renderer for "El Chino" (Bloodshot 3D path-traced film).
# Supports both Ubuntu 22.04 (Colab) and Ubuntu 24.04.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
WORK_DIR="${WORK_DIR:-$PWD/bloodshot_work}"
OUT_DIR="${OUT_DIR:-$PWD/el_chino_out}"
SIZE="${SIZE:-960x540}"
SPP="${SPP:-16}"
FILTER_GLOSSY="${FILTER_GLOSSY:-1.2}"
CRF="${CRF:-15}"
CHUNK="${CHUNK:-12}"
EXPOSURE="${EXPOSURE:-1.18}"
MIST="${MIST:-0.015}"
WETNESS="${WETNESS:-0.90}"
NEON_POWER="${NEON_POWER:-1.30}"
MODE="${1:-all}" # setup | stills | render | all

SUDO=""
if [[ "$(id -u)" -ne 0 ]] && command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
fi

setup_env() {
  echo "==> [1/4] Installing system dependencies + clang-20..."
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get update -qq
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    ca-certificates curl gnupg lsb-release wget \
    zlib1g-dev rsync unzip xz-utils glslc mesa-vulkan-drivers \
    libfribidi-dev libfreetype-dev libharfbuzz-dev libfontconfig-dev \
    libpng-dev libcairo2-dev libexif-dev libglu1-mesa-dev libicu-dev \
    libwayland-dev libxcb1-dev libxkbcommon-dev pkg-config \
    fonts-dejavu-core fonts-liberation

  if ! command -v clang-20 >/dev/null 2>&1; then
    if apt-cache show clang-20 >/dev/null 2>&1; then
      $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends clang-20
    else
      echo "==> Adding official LLVM 20 apt repository for $(lsb_release -cs)..."
      curl -fsSL https://apt.llvm.org/llvm-snapshot.gpg.key | $SUDO gpg --dearmor --yes -o /usr/share/keyrings/llvm-archive-keyring.gpg
      CODENAME="$(lsb_release -cs)"
      echo "deb [signed-by=/usr/share/keyrings/llvm-archive-keyring.gpg] http://apt.llvm.org/${CODENAME}/ llvm-toolchain-${CODENAME}-20 main" \
        | $SUDO tee /etc/apt/sources.list.d/llvm-20.list >/dev/null
      $SUDO env DEBIAN_FRONTEND=noninteractive apt-get update -qq
      $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends clang-20
    fi
  fi

  echo "==> [2/4] Downloading wgpu-native v29.0.1.1 and FFmpeg 8.1..."
  mkdir -p "$HOME/.local/opt/wgpu-29" "$HOME/.local/opt/ffmpeg-8.1" "$HOME/.local/bin" /tmp/bs-dl
  if [[ ! -f "$HOME/.local/opt/wgpu-29/include/webgpu/webgpu.h" ]]; then
    curl -fsSL --retry 3 -o /tmp/bs-dl/wgpu.zip \
      https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip
    unzip -qo /tmp/bs-dl/wgpu.zip 'include/webgpu/*' 'lib/*' -d "$HOME/.local/opt/wgpu-29"
  fi
  if [[ ! -x "$HOME/.local/opt/ffmpeg-8.1/bin/ffmpeg" ]]; then
    curl -fsSL --retry 3 -o /tmp/bs-dl/ffmpeg.tar.xz \
      https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45/ffmpeg-n8.1.3-1018-g945159fc5b-linux64-gpl-shared-8.1.tar.xz
    tar -xJf /tmp/bs-dl/ffmpeg.tar.xz -C "$HOME/.local/opt/ffmpeg-8.1" --strip-components=1 \
      --wildcards '*/include/*' '*/lib/*.so*' '*/bin/ffmpeg' '*/bin/ffprobe'
  fi
  rm -rf /tmp/bs-dl

  # User-space clang-20 wrapper injecting wgpu-native & FFmpeg 8.1 headers/libs cleanly.
  cat > "$HOME/.local/bin/clang" <<'WRAP'
#!/usr/bin/env bash
INC_FLAGS=(-isystem "$HOME/.local/opt/wgpu-29/include" -isystem "$HOME/.local/opt/ffmpeg-8.1/include")
LINK_FLAGS=(-L"$HOME/.local/opt/wgpu-29/lib" -L"$HOME/.local/opt/ffmpeg-8.1/lib" -Wl,-rpath,"$HOME/.local/opt/ffmpeg-8.1/lib" -Wl,-rpath,"$HOME/.local/opt/wgpu-29/lib")
is_compile_only=0
for arg in "$@"; do
  case "$arg" in
    -c|-S|-E|-fsyntax-only|--version|-v) is_compile_only=1 ;;
  esac
done
if [[ $is_compile_only == 1 ]]; then
  exec /usr/bin/clang-20 "${INC_FLAGS[@]}" "$@"
else
  exec /usr/bin/clang-20 "${INC_FLAGS[@]}" "$@" "${LINK_FLAGS[@]}"
fi
WRAP
  chmod +x "$HOME/.local/bin/clang"

  echo "==> [3/4] Cloning anomalyco/bloodshot & installing Blood 0.0.23..."
  mkdir -p "$(dirname "$WORK_DIR")"
  if [[ ! -d "$WORK_DIR/.git" ]]; then
    git clone --depth 1 https://github.com/anomalyco/bloodshot.git "$WORK_DIR"
  fi
  cp "$REPO_DIR/el_chino.blood" "$WORK_DIR/src/examples/flagship/el_chino.blood"
  (cd "$WORK_DIR" && ./scripts/bloodshot setup)

  echo "==> [4/4] Building & CPU-verifying el_chino..."
  mkdir -m 700 -p /tmp/blood-cache
  export BLOOD_CC="$HOME/.local/bin/clang"
  export CC="$HOME/.local/bin/clang"
  export BLOOD_CACHE_DIR=/tmp/blood-cache
  export WGPU_HOME="$HOME/.local/opt/wgpu-29"
  export PATH="$HOME/.local/bin:$HOME/.local/opt/ffmpeg-8.1/bin:$PATH"
  export LD_LIBRARY_PATH="$HOME/.local/opt/ffmpeg-8.1/lib:$HOME/.local/opt/wgpu-29/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  (cd "$WORK_DIR" && ./scripts/bloodshot build el_chino && ./target/el_chino --lint)
  echo "==> Setup & build COMPLETE!"
}

export_runtime() {
  export PATH="$HOME/.local/bin:$HOME/.local/opt/ffmpeg-8.1/bin:$PATH"
  export LD_LIBRARY_PATH="$HOME/.local/opt/ffmpeg-8.1/lib:$HOME/.local/opt/wgpu-29/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
}

render_stills() {
  export_runtime
  mkdir -p "$OUT_DIR/stills"
  echo "==> Rendering 3 hero stills (${SIZE}, ${SPP} spp)..."
  (cd "$WORK_DIR" && BLOODSHOT_SPP="$SPP" BLOODSHOT_FILTER_GLOSSY="$FILTER_GLOSSY" ./target/el_chino \
    --size "$SIZE" --scale 1 \
    --set "exposure=$EXPOSURE" --set "mist=$MIST" --set "wetness=$WETNESS" --set "neon_power=$NEON_POWER" \
    --stills "$OUT_DIR/stills" --at f6,f96,f134)
  ls -lh "$OUT_DIR/stills"
}

render_movie() {
  export_runtime
  mkdir -p "$OUT_DIR/frames"
  echo "==> Resumable render of 144 frames (${SIZE} @ 24fps, ${SPP} spp) -> $OUT_DIR/el_chino.mp4"
  local missing=()
  for i in $(seq 0 143); do
    if [[ ! -s "$OUT_DIR/frames/f${i}.png" ]]; then
      missing+=("f${i}")
    fi
  done
  echo "    Missing frames: ${#missing[@]} / 144"

  local idx=0
  local total="${#missing[@]}"
  while [[ $idx -lt $total ]]; do
    local slice=("${missing[@]:$idx:$CHUNK}")
    local joined
    joined="$(IFS=,; echo "${slice[*]}")"
    echo "    Rendering batch: ${slice[0]}..${slice[-1]} (${#slice[@]} frames)..."
    (cd "$WORK_DIR" && BLOODSHOT_SPP="$SPP" BLOODSHOT_FILTER_GLOSSY="$FILTER_GLOSSY" ./target/el_chino \
      --size "$SIZE" --scale 1 \
      --set "exposure=$EXPOSURE" --set "mist=$MIST" --set "wetness=$WETNESS" --set "neon_power=$NEON_POWER" \
      --stills "$OUT_DIR/frames" --at "$joined")
    idx=$((idx + CHUNK))
  done

  echo "==> Muxing 144 frames + 48 kHz mastered audio -> $OUT_DIR/el_chino.mp4"
  ffmpeg -y -framerate 24 -i "$OUT_DIR/frames/f%d.png" \
    -i "$WORK_DIR/target/el_chino.wav" \
    -frames:v 144 -shortest -c:v libx264 -crf "$CRF" -pix_fmt yuv420p -movflags +faststart \
    -c:a aac -b:a 192k "$OUT_DIR/el_chino.mp4"
  ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate,sample_rate,channels \
    -of default=noprint_wrappers=1 "$OUT_DIR/el_chino.mp4"
  echo "==> DONE: $OUT_DIR/el_chino.mp4"
}

case "$MODE" in
  setup)  setup_env ;;
  stills) render_stills ;;
  render) render_movie ;;
  all)    setup_env && render_movie ;;
  *) echo "Usage: $0 [setup|stills|render|all]" >&2; exit 2 ;;
esac
