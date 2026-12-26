#!/usr/bin/env python3
"""Hybrid GPU (Tesla T4 via Vulkan/wgpu) + CPU multi-core resumable renderer for El Chino.

Uses dynamic work-stealing micro-batches so neither device sits idle at the tail,
and isolates physical core 0 (SMT siblings 0,4) for GPU dispatch while giving
the remaining physical cores (1,2,3,5,6,7) to the CPU path tracer.
"""
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

SCENE = os.environ.get("SCENE", "el_chino")
WORK_DIR = Path(os.environ.get("WORK_DIR", "/content/bloodshot_work"))
OUT_DIR = Path(os.environ.get("OUT_DIR", f"/content/{SCENE}_out"))
FRAMES_DIR = OUT_DIR / "frames"
MP4_PATH = OUT_DIR / f"{SCENE}.mp4"
WAV_PATH = WORK_DIR / "target" / f"{SCENE}.wav"
BIN = WORK_DIR / "target" / SCENE

SIZE = os.environ.get("SIZE", "1920x1080")
SPP = os.environ.get("SPP", "16")
FILTER_GLOSSY = os.environ.get("FILTER_GLOSSY", "1.2")
CRF = os.environ.get("CRF", "15")
ENCODER = os.environ.get("ENCODER", "auto")
MODE = os.environ.get("RENDER_MODE", "gpu")  # gpu | hybrid | cpu
GPU_BATCH = int(os.environ.get("GPU_BATCH", "6"))
CPU_BATCH = int(os.environ.get("CPU_BATCH", "4"))
EXPOSURE = os.environ.get("EXPOSURE", "1.18")
MIST = os.environ.get("MIST", "0.0")
WETNESS = os.environ.get("WETNESS", "0.90")
NEON_POWER = os.environ.get("NEON_POWER", "1.30")
CLAY = os.environ.get("CLAY", "0.0")
KEY_POWER = os.environ.get("KEY_POWER", "1.0")
GESTURE_AMP = os.environ.get("GESTURE_AMP", "1.0")
def detect_total_frames() -> int:
    if os.environ.get("TOTAL_FRAMES"):
        return int(os.environ["TOTAL_FRAMES"])
    try:
        out = subprocess.check_output(
            [str(BIN), "--lint"], cwd=WORK_DIR, env=runtime_env("cpu"),
            text=True, stderr=subprocess.STDOUT,
        )
        m = re.search(r"\((\d+)\s+frames", out)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return 480 if SCENE == "presidente" else 144


TOTAL_FRAMES = 144  # resolved dynamically in main() via --lint


def ensure_nvidia_icds() -> bool:
    if not Path("/usr/lib64-nvidia/libGLX_nvidia.so.0").exists():
        return False
    egl_dir = Path("/etc/glvnd/egl_vendor.d")
    vk_dir = Path("/etc/vulkan/icd.d")
    egl_dir.mkdir(parents=True, exist_ok=True)
    vk_dir.mkdir(parents=True, exist_ok=True)
    (egl_dir / "10_nvidia.json").write_text(
        '{"file_format_version":"1.0.0","ICD":{"library_path":"/usr/lib64-nvidia/libEGL_nvidia.so.0"}}\n'
    )
    (vk_dir / "nvidia_icd.json").write_text(
        '{"file_format_version":"1.0.0","ICD":{"library_path":"/usr/lib64-nvidia/libGLX_nvidia.so.0","api_version":"1.3.289"}}\n'
    )
    return True


def runtime_env(trace_backend: str) -> dict:
    home = Path.home()
    env = os.environ.copy()
    path_prefix = f"{home}/.local/bin:{home}/.local/opt/ffmpeg-8.1/bin"
    env["PATH"] = f"{path_prefix}:{env.get('PATH', '')}"
    ld_parts = [
        f"{home}/.local/opt/ffmpeg-8.1/lib",
        f"{home}/.local/opt/wgpu-29/lib",
    ]
    if env.get("LD_LIBRARY_PATH"):
        ld_parts.append(env["LD_LIBRARY_PATH"])
    if Path("/usr/lib64-nvidia").is_dir() and "/usr/lib64-nvidia" not in env.get("LD_LIBRARY_PATH", "").split(":"):
        ld_parts.append("/usr/lib64-nvidia")
    env["LD_LIBRARY_PATH"] = ":".join(ld_parts)
    env["BLOODSHOT_SPP"] = str(SPP)
    env["BLOODSHOT_FILTER_GLOSSY"] = str(FILTER_GLOSSY)
    env["BLOODSHOT_TRACE"] = trace_backend
    env["BLOODSHOT_GPU_INFO"] = "1"
    return env


def detect_cpu_split():
    """Return (gpu_cpus, cpu_cpus) keeping SMT siblings together when possible."""
    try:
        out = subprocess.check_output(["lscpu", "-p=CPU,CORE"], text=True)
        cores = {}
        for line in out.splitlines():
            if line.startswith("#") or not line.strip():
                continue
            cpu, core = line.strip().split(",")
            cores.setdefault(int(core), []).append(int(cpu))
        core_ids = sorted(cores.keys())
        if len(core_ids) >= 2:
            gpu_cpus = ",".join(str(c) for c in cores[core_ids[0]])
            cpu_cpus = ",".join(str(c) for cid in core_ids[1:] for c in cores[cid])
            return gpu_cpus, cpu_cpus
    except Exception:
        pass
    return None, None


def frame_done(idx: int) -> bool:
    p = FRAMES_DIR / f"f{idx}.png"
    return p.exists() and p.stat().st_size > 0


def scene_set_args() -> list[str]:
    if SCENE == "presidente":
        return [
            "--set", f"exposure={EXPOSURE}",
            "--set", f"clay={CLAY}",
            "--set", f"key_power={KEY_POWER}",
            "--set", f"gesture_amp={GESTURE_AMP}",
        ]
    return [
        "--set", f"exposure={EXPOSURE}",
        "--set", f"mist={MIST}",
        "--set", f"wetness={WETNESS}",
        "--set", f"neon_power={NEON_POWER}",
    ]


def run_batch(worker_name: str, trace_backend: str, frames: list[int], cpu_pin: str | None, write_audio: bool):
    joined = ",".join(f"f{i}" for i in frames)
    cmd = []
    if cpu_pin and shutil.which("taskset"):
        cmd += ["taskset", "-c", cpu_pin]
    cmd += [
        str(BIN),
        "--size", SIZE,
        "--scale", "1",
        *scene_set_args(),
        "--stills", str(FRAMES_DIR),
        "--at", joined,
    ]
    if not write_audio:
        cmd.insert(cmd.index("--size"), "--no-audio")

    env = runtime_env(trace_backend)
    t0 = time.monotonic()
    print(f"[{worker_name}] start batch {frames[0]}..{frames[-1]} ({len(frames)} frames, cpus={cpu_pin or 'all'})", flush=True)
    proc = subprocess.Popen(cmd, cwd=WORK_DIR, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    done_seen = sum(1 for i in range(TOTAL_FRAMES) if frame_done(i))
    first_done_at = None
    first_done_count = done_seen
    stop_mon = threading.Event()

    def monitor():
        nonlocal done_seen, first_done_at, first_done_count
        while not stop_mon.wait(30.0):
            cur = sum(1 for i in range(TOTAL_FRAMES) if frame_done(i))
            if cur != done_seen:
                now = time.monotonic()
                if first_done_at is None:
                    first_done_at = now
                    first_done_count = cur
                    spf_txt = "measuring"
                    eta_txt = "measuring"
                else:
                    delta_f = cur - first_done_count
                    delta_t = now - first_done_at
                    if delta_f > 0:
                        spf = delta_t / delta_f
                        rem = TOTAL_FRAMES - cur
                        spf_txt = f"{spf:.1f}s/f"
                        eta_txt = f"{(rem * spf) / 60:.1f}m"
                    else:
                        spf_txt = "measuring"
                        eta_txt = "measuring"
                done_seen = cur
                print(
                    f"[PROGRESS] {cur}/{TOTAL_FRAMES} | {worker_name} active | "
                    f"rate={spf_txt} | batch_elapsed={(now - t0)/60:.1f}m | ETA={eta_txt}",
                    flush=True,
                )

    mon = threading.Thread(target=monitor, daemon=True)
    mon.start()
    out, err = proc.communicate()
    stop_mon.set()
    mon.join(timeout=2.0)
    dt = time.monotonic() - t0
    if proc.returncode != 0:
        tail = "\n".join((out + "\n" + err).splitlines()[-20:])
        raise RuntimeError(f"[{worker_name}] failed (rc={proc.returncode}) on {joined}:\n{tail}")
    for line in err.splitlines():
        if line.startswith("compute:"):
            print(f"[{worker_name}] {line}", flush=True)
    done_ok = sum(1 for i in frames if frame_done(i))
    if done_ok != len(frames):
        raise RuntimeError(f"[{worker_name}] expected {len(frames)} PNGs, got {done_ok} for {joined}")
    print(f"[{worker_name}] finished {len(frames)} frames in {dt:.1f}s ({dt / len(frames):.1f} s/frame)", flush=True)
    return dt


def ensure_audio():
    if WAV_PATH.exists() and WAV_PATH.stat().st_size > 0:
        print(f"==> Audio already present: {WAV_PATH} ({WAV_PATH.stat().st_size // 1024} KiB)", flush=True)
        return
    print("==> Generating 48 kHz mastered audio WAV...", flush=True)
    env = runtime_env("cpu")
    env["BLOODSHOT_SPP"] = "1"
    tmp_dir = OUT_DIR / "_audio_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [str(BIN), "--size", "64x36", "--scale", "1", "--stills", str(tmp_dir), "--at", "f0"],
            cwd=WORK_DIR, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    if not WAV_PATH.exists() or WAV_PATH.stat().st_size == 0:
        raise RuntimeError(f"Failed to generate audio WAV at {WAV_PATH}")


def mux_mp4():
    env = runtime_env("cpu")
    ffmpeg = shutil.which("ffmpeg", path=env["PATH"]) or "ffmpeg"
    ffprobe = shutil.which("ffprobe", path=env["PATH"]) or "ffprobe"
    vcodec_args = ["-c:v", "libx264", "-crf", str(CRF)]
    if ENCODER == "nvenc" or (ENCODER == "auto" and Path("/dev/nvidia0").exists()):
        probe = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi",
             "-i", "color=c=black:s=256x256:d=0.05", "-c:v", "h264_nvenc", "-f", "null", "-"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if probe.returncode == 0:
            print(f"==> Muxing with GPU encoder: h264_nvenc (CQ {CRF})", flush=True)
            vcodec_args = ["-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", str(CRF), "-b:v", "0"]
        else:
            print(f"==> NVENC unavailable, muxing with libx264 (CRF {CRF})", flush=True)
    else:
        print(f"==> Muxing with libx264 (CRF {CRF})", flush=True)

    cmd = [
        ffmpeg, "-y", "-framerate", "24",
        "-i", str(FRAMES_DIR / "f%d.png"),
        "-i", str(WAV_PATH),
        "-frames:v", str(TOTAL_FRAMES),
        "-shortest",
        *vcodec_args,
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "192k",
        str(MP4_PATH),
    ]
    subprocess.run(cmd, env=env, check=True)
    info = subprocess.check_output(
        [ffprobe, "-v", "error",
         "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate,sample_rate,channels",
         "-of", "default=noprint_wrappers=1", str(MP4_PATH)],
        env=env, text=True,
    )
    print(info.strip(), flush=True)
    print(f"==> DONE: {MP4_PATH}", flush=True)


def main():
    global TOTAL_FRAMES
    TOTAL_FRAMES = detect_total_frames()
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    has_gpu = ensure_nvidia_icds() and Path("/dev/nvidia0").exists()
    missing = [i for i in range(TOTAL_FRAMES) if not frame_done(i)]
    print(
        f"==> {SCENE} render ({MODE}) | {SIZE} @ 24fps, {SPP} spp | "
        f"missing {len(missing)}/{TOTAL_FRAMES} frames | GPU={'yes' if has_gpu else 'no'}",
        flush=True,
    )
    if missing:
        ensure_audio()

    start_all = time.monotonic()
    effective_mode = MODE
    if effective_mode == "hybrid" and not has_gpu:
        effective_mode = "cpu"
    if effective_mode == "gpu" and not has_gpu:
        raise RuntimeError("RENDER_MODE=gpu requested but no NVIDIA GPU found")

    if missing:
        if effective_mode == "gpu":
            run_batch("GPU", "wgpu", missing, None, write_audio=False)
        elif effective_mode == "cpu":
            run_batch("CPU", "cpu", missing, None, write_audio=False)
        else:
            # Dynamic work-stealing queue: GPU pops from the front, CPU pops from the back.
            lock = threading.Lock()
            queue = list(missing)
            stats = {"GPU": [0, 0.0], "CPU": [0, 0.0]}
            errors = []
            stop = threading.Event()
            gpu_cpus, cpu_cpus = None, None
            print("==> Core pinning: disabled (GPU worker needs all cores for post-processing/denoise)", flush=True)

            def claim(worker_name: str, batch_size: int) -> list[int]:
                with lock:
                    if not queue or stop.is_set():
                        return []
                    # Shrink batch near the tail to avoid one device finishing far after the other.
                    remaining = len(queue)
                    take = min(batch_size, max(1, remaining // 2)) if remaining > 2 else 1
                    if worker_name == "GPU":
                        chunk = queue[:take]
                        del queue[:take]
                    else:
                        chunk = queue[-take:]
                        del queue[-take:]
                    return chunk

            def worker_loop(name: str, backend: str, batch_size: int, cpu_pin: str | None):
                while not stop.is_set():
                    batch = claim(name, batch_size)
                    if not batch:
                        break
                    try:
                        dt = run_batch(name, backend, batch, cpu_pin, write_audio=False)
                    except Exception as exc:
                        errors.append(exc)
                        stop.set()
                        break
                    with lock:
                        stats[name][0] += len(batch)
                        stats[name][1] += dt
                        done_total = sum(1 for i in range(TOTAL_FRAMES) if frame_done(i))
                        elapsed = time.monotonic() - start_all
                        g_n, g_t = stats["GPU"]
                        c_n, c_t = stats["CPU"]
                        # Combined throughput (frames/s) once both have completed >=1 batch.
                        rate = 0.0
                        if g_n > 0 and g_t > 0:
                            rate += g_n / g_t
                        if c_n > 0 and c_t > 0:
                            rate += c_n / c_t
                        rem = TOTAL_FRAMES - done_total
                        eta = (rem / rate) if rate > 0 else 0.0
                        g_spf = f"{g_t / g_n:.1f}s/f" if g_n else "warming"
                        c_spf = f"{c_t / c_n:.1f}s/f" if c_n else "warming"
                        print(
                            f"[PROGRESS] {done_total}/{TOTAL_FRAMES} | "
                            f"GPU={g_n} ({g_spf}) | CPU={c_n} ({c_spf}) | "
                            f"elapsed={elapsed/60:.1f}m | ETA={eta/60:.1f}m",
                            flush=True,
                        )

            tg = threading.Thread(target=worker_loop, args=("GPU", "wgpu", GPU_BATCH, gpu_cpus), daemon=False)
            tc = threading.Thread(target=worker_loop, args=("CPU", "cpu", CPU_BATCH, cpu_cpus), daemon=False)
            tg.start()
            tc.start()
            tg.join()
            tc.join()
            if errors:
                raise errors[0]

    still_missing = [i for i in range(TOTAL_FRAMES) if not frame_done(i)]
    if still_missing:
        raise RuntimeError(f"Still missing frames after render: {still_missing}")

    mux_mp4()


if __name__ == "__main__":
    main()
