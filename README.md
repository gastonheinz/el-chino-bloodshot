# 🎬 Bloodshot Studio — Escenas 3D *Path-Traced* en Google Colab (GPU Vulkan + Vista Previa Instantánea)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/gastonheinz/el-chino-bloodshot/blob/main/el_chino_colab.ipynb)

Repositorio listo para **crear, previsualizar en segundos y renderizar en GPU NVIDIA** escenas 3D *code-first* con [**anomalyco/bloodshot**](https://github.com/anomalyco/bloodshot) (lenguaje **Blood 0.0.23**): modelado procedural (SDF + torno), texturas generadas por código, *path tracing* físico (ReSTIR), CinemaGrade 35mm (**OCIO AgX + halación + bloom**) y audio procedural estéreo de 48 kHz.

---

## 🎞️ Escenas incluidas

### 1. `el_chino.blood` — *El Chino* (6 s · 144 frames @ 24 fps)
**23:47, Buenos Aires.** Después de una llovizna, Martín cruza una vereda porteña mojada y entra a un supermercado chino nocturno iluminado por tubos fluorescentes, farolillos rojos, heladeras de bebidas y góndolas de yerba mate y fernet.

| Beat 1 — *La Vereda* (`f6`) | Beat 2/3 — *La Caja y El Chino* (`f96`) |
|---|---|
| ![La Vereda](previews/01_la_vereda_720p.png) | ![El Chino](previews/02_el_chino_720p.png) |

![La Heladera](previews/03_la_heladera_720p.png)

### 2. `presidente.blood` — *Cadena Nacional* (20 s · 480 frames @ 24 fps)
**Salón Blanco, Casa Rosada.** Plano broadcast de 20 segundos con acercamiento lento de cámara: orador presidencial con banda argentina y animación de habla (mandíbula/labios, parpadeo, cejas y gestos de manos), atril de nogal con Escudo Nacional y micrófonos con LED rojo, banderas argentinas con Sol de Mayo e iluminación de estudio en 3 puntos. Incluye **`--set clay=1`** nativo para vista maqueta sin texturas.

| Previsualización instantánea — Clay (`11.2 s`) | Previsualización instantánea — Color (`17.4 s`) |
|---|---|
| ![Presidente Clay](previews/presidente_strip_clay.jpg) | ![Presidente Color](previews/presidente_strip_color.jpg) |

---

## ⚡ Aceleración GPU en Google Colab (Tesla T4 / L4 / A100)

Por defecto, los contenedores de Colab traen las librerías de NVIDIA en `/usr/lib64-nvidia`, pero **no incluyen los manifiestos ICD de EGL y Vulkan**, por lo que `wgpu` cae en `llvmpipe` (emulación CPU) y deja la GPU en `0%`.

Los scripts y el notebook de este repo solucionan esto automáticamente creando:
- `/etc/glvnd/egl_vendor.d/10_nvidia.json` → `/usr/lib64-nvidia/libEGL_nvidia.so.0`
- `/etc/vulkan/icd.d/nvidia_icd.json` → `/usr/lib64-nvidia/libGLX_nvidia.so.0`

Con eso, Bloodshot detecta **`Vulkan Tesla T4 (type=1)`** al **100% (~66–70 W)** y FFmpeg codifica el `.mp4` final con **`h264_nvenc`** (~2.7 s para 144 frames).

### Benchmarks reales medidos en Colab Tesla T4 (8 vCPUs Xeon)

| Flujo / Modo | Resolución & Calidad | Tiempo medido |
|---|---|---|
| **Export 3D `.glb`** (visor interactivo Clay/Wireframe) | Geometría completa | **`3.1 – 8.6 s`** |
| **Strip 12 frames Clay** (`--set clay=1`, `SPP=2`, `BOUNCES=1`) | `480×270` (12 frames) | **`11.2 s`** |
| **Strip 12 frames Color** (`SPP=4`, `BOUNCES=2`) | `480×270` (12 frames) | **`17.4 s`** |
| **Video Previs completo 20 s** (`--previs`, `12 fps`, `SPP=2`, `BOUNCES=1`) | `480×270` (240 frames) | **`58.5 s`** (~4.1 fps) |
| **Final 1080p `el_chino` con `mist=0`** (`SPP=16`, GPU + NVENC) | `1920×1080` (144 frames) | **`38 min 35 s`** (`16.0 s/f`) |
| **Final 1080p `el_chino` con `mist=0.015`** (`pt_shafts` en CPU) | `1920×1080` (144 frames) | ~`144 min` (`60.0 s/f`) |

> **Tip crítico de rendimiento:** en Linux, `Air3D` (`mist > 0`, `pt_shafts`) corre **100% en CPU** (~50 s/frame en 1080p). Manteniendo `mist = 0.0` (o sin `Air3D` en escenas nuevas), la GPU corre al 100% sin bloqueos (**~6× más rápido**). En Colab Pro, la **NVIDIA L4** (~30.3 TFLOPS FP32 vs ~8.1 de la T4) acelera el path tracing Vulkan otros **~2.5–3.5×**.

---

## 🚀 Uso rápido

### En Google Colab ([`el_chino_colab.ipynb`](el_chino_colab.ipynb))
1. **Celda 1:** verifica hardware (`nproc`, `nvidia-smi`) y monta Google Drive (opcional).
2. **Celda 2:** instala toolchain (`clang-20`, `wgpu-native`, `FFmpeg 8.1`, `bloodshot`), activa NVIDIA Vulkan/EGL y compila **todas** las escenas `*.blood` del repo.
3. **Celda 2.5 — Previsualización instantánea:** elige escena (`presidente` / `el_chino`) y modo:
   - `clay_3d + strip_color` / `clay_3d + strip_clay`: visor 3D WebGL interactivo (Clay / Wireframe / Texturas) + hoja de contactos de 12 frames.
   - `previs_mp4`: video completo en movimiento en ~1 minuto.
4. **Celda 3:** 3 *stills* hero en HD/1080p para ajustar parámetros (`exposure`, `clay`, `key_power`, etc.).
5. **Celda 4:** render final resumible en GPU + `h264_nvenc` (guarda cada frame `fN.png`).
6. **Celda 5:** reproduce y descarga el `.mp4` final o previs.

### Por terminal (Linux / Colab)
```bash
# Instalar todo y compilar todas las escenas *.blood del repo
./scripts/render_linux.sh setup

# Recompilar y verificar (--lint) una sola escena tras editarla (~10-15 s)
./scripts/render_linux.sh build presidente

# Vistas previas instantáneas (glb | clay | color | previs | all)
./scripts/preview_scene.sh presidente clay
./scripts/preview_scene.sh presidente color
./scripts/preview_scene.sh presidente previs

# Render final resumible en GPU Tesla T4 + NVENC (detecta frames automáticamente)
SCENE=presidente SIZE=1920x1080 SPP=16 RENDER_MODE=gpu python3 scripts/render_hybrid.py
```

---

## 🛠️ Cómo crear nuevas escenas rápido

Ver la guía completa paso a paso en **[`SCENES_GUIDE.md`](SCENES_GUIDE.md)**: plantilla mínima en Blood 0.0.23, modo `--set clay=1`, flujo de iteración en segundos (`build → preview_scene.sh → render_hybrid.py`) y trucos para evitar cuellos de botella en CPU.
