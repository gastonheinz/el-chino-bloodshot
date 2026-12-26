# 🛠️ Guía rápida para crear nuevas escenas en Bloodshot

Este repositorio está armado para que puedas agregar una nueva escena 3D en minutos, **previsualizarla en segundos** (en modo Clay sin texturas, 3D interactivo o video previs) y recién después lanzar el render final en `1080p` con GPU + `h264_nvenc`.

---

## 1. Flujo de trabajo recomendado (iteración en segundos)

1. **Creá `<mi_escena>.blood`** en la raíz del repositorio (podés tomar `presidente.blood` como base limpia).
   - Usá `namespace bloodshot.<mi_escena>`.
   - Definí `DURATION_MS` y `FPS` (por ej. `20000` ms @ `24` fps = 480 frames).
   - En `run()`, pasá `"target/<mi_escena>.wav"` a `build_film(...)`.
2. **Compilá y validá con `--lint` (~10–15 s):**
   ```bash
   ./scripts/render_linux.sh build mi_escena
   ```
   Esto copia `mi_escena.blood` a `bloodshot_work/src/examples/flagship/`, activa NVIDIA Vulkan/EGL si falta, compila `./target/mi_escena` y ejecuta `--lint` sobre todos los frames.
3. **Previsualizá al instante antes de renderizar en 1080p:**
   ```bash
   # Hoja de 12 frames sin texturas / maqueta Clay (~10-12 s)
   ./scripts/preview_scene.sh mi_escena clay

   # Hoja de 12 frames a color (~15-18 s)
   ./scripts/preview_scene.sh mi_escena color

   # Exportar geometría 3D (.glb) para rotar en Clay/Wireframe (~3-8 s)
   ./scripts/preview_scene.sh mi_escena glb

   # Video previs completo en movimiento (480x270 @ 12 fps, ~1 min para 20 s)
   ./scripts/preview_scene.sh mi_escena previs
   ```
   O desde Colab usando la **Celda 2.5** (visor 3D interactivo Three.js + strip + previs).
4. **Render final resumible en GPU + NVENC:**
   ```bash
   SCENE=mi_escena SIZE=1920x1080 SPP=16 RENDER_MODE=gpu python3 scripts/render_hybrid.py
   ```
   `render_hybrid.py` detecta automáticamente la cantidad total de frames desde `--lint`, retoma donde quedó si se corta y muxea el `.mp4` final con **`h264_nvenc`**.

---

## 2. Reglas de oro para que vuele en GPU (Colab / Linux)

1. **Evitá `Air3D` (`mist > 0`) salvo que lo necesites de verdad:**
   En Linux, `pt_shafts` (`src/linux/trace/shafts.c`) corre **100% en CPU**. Con `steps: 20` agrega ~50 s/frame en 1080p. Sin `Air3D` (o con `--set mist=0.0`), la Tesla T4 corre al **100%** (~10–16 s/frame en 1080p, **~4–6× más rápido**).
2. **Agregá siempre el control `--set clay=1`:**
   Te permite inspeccionar volúmenes, siluetas, encuadre y animación como "mapa en construcción" sin texturas:
   ```blood
   priv fn apply_clay(clay_amt: f32, m: bloodshot.Material3D) -> bloodshot.Material3D {
       if clay_amt >= 0.5f32 {
           bloodshot.Material3D { albedo: srgb(188u8, 192u8, 198u8), roughness: 0.78 }
       } else {
           m
       }
   }
   ```
3. **Mantené livianas las grillas SDF (`nx/ny/nz` de `18..38`):**
   Así el `.glb` queda en ~1–3 MB (<300K triángulos) y gira a 60 fps en el visor 3D del navegador.
4. **No corras CPU + GPU a la vez en la misma escena cuando GPU ya está al 100%:**
   En instancias con 4 núcleos físicos / 8 hilos (como Colab T4), un worker CPU adicional compite por caché L3/RAM y frena a la GPU más de lo que suma. Usá `RENDER_MODE=gpu` (por defecto).
5. **No uses `--backend nvenc` directo en el binario Bloodshot en Linux:**
   El flag `--backend nvenc` de Bloodshot es solo para Windows; en Linux usá `--backend auto` (para `--previs`) o `render_hybrid.py` (que invoca FFmpeg 8.1 con `-c:v h264_nvenc`).

---

## 3. Detalles de sintaxis Blood 0.0.23 (errores comunes)

- **Sin `let mut`:** en Blood 0.0.23 se escribe `let x = 0.0f32` (las variables locales son mutables hasta que se prestan).
- **Dominios válidos en `FloatParam.domain`:** usar `.Look`, `.Geo`, `.Sim` o `.All` (no existe `.Motion`).
- **Sufijos explícitos en floats/enteros:** `0.0f32`, `24u32`, `0u64` evitan ambigüedades de inferencia.
- **UV limpias en carteles/banderas:** usá `bloodshot.Mesh3D.slab_arclen(v(w, h, d), r)` en lugar de SDF cuando quieras mapear una textura 2D con `albedo_map`.
- **Variables de entorno útiles de Bloodshot:**
  - `BLOODSHOT_TRACE=wgpu|auto|cpu` — fuerza GPU Vulkan o CPU
  - `BLOODSHOT_SPP=2..64` — sobreescribe *samples per pixel* sin recompilar
  - `BLOODSHOT_BOUNCES=1..8` — sobreescribe rebotes de luz sin recompilar
  - `BLOODSHOT_GPU_INFO=1` — imprime adaptador Vulkan y estadísticas de buffers

---

## 4. Qué GPU elegir en Colab según tu objetivo

| GPU Colab | Velocidad relativa (`mist=0`, Vulkan) | Cuándo conviene |
|---|---|---|
| **Tesla T4** (gratis) | **1×** (~10–16 s/f en 1080p, ~58 s previs 20 s) | Desarrollo, vistas previas y renders cortos. |
| **NVIDIA L4** | **~2.5–3.5×** (~3–6 s/f en 1080p) | **Mejor relación costo/velocidad** para renders largos en 1080p. |
| **NVIDIA A100** | **~2–3×** | Más cara en créditos; solo rinde extra frente a L4 si además usás IA/Tensor Cores. |
| **TPU** | No compatible | Bloodshot requiere Vulkan/WebGPU o CPU. |
