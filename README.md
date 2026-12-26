# 🎬 El Chino — Escena 3D *Path-Traced* estilo A24 en Bloodshot

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/gastonheinz/el-chino-bloodshot/blob/main/el_chino_colab.ipynb)

**23:47, Buenos Aires.** Después de una llovizna, Martín cruza una vereda porteña mojada y empuja la puerta de vidrio de un clásico supermercado chino de barrio.

Escrita **100% en código** con el estudio de cine *code-first* [**anomalyco/bloodshot**](https://github.com/anomalyco/bloodshot) (lenguaje **Blood**): modelado 3D procedural (SDF + torno), texturas y tipografía vectorial anti-aliased generadas desde cero, *path tracing* físico con ReSTIR, color grading 35mm estilo A24 (**OCIO AgX + halación rojiza + bloom anamórfico**) y banda sonora/foley procedural estéreo de 48 kHz.

---

## 📸 *Stills* HD (1280×720, 40 spp)

| Beat 1 — *La Vereda* (`f6`) | Beat 2/3 — *La Caja y El Chino* (`f96`) |
|---|---|
| ![La Vereda](previews/01_la_vereda_720p.png) | ![El Chino](previews/02_el_chino_720p.png) |

### Beat 3 — *La Heladera y Góndolas* (`f134`)
![La Heladera](previews/03_la_heladera_720p.png)

> También incluye un adelanto ya renderizado de ~2 s en [`previews/teaser_vereda_2s.mp4`](previews/teaser_vereda_2s.mp4) (960×540 @ 24 fps con audio sincronizado).

---

## ✨ Qué tiene la escena (`el_chino.blood`)

- **Exterior porteño nocturno:** vereda de baldosas húmedas con charcos reales (`Material3D.wetness`), niebla volumétrica exterior (`Air3D`), farola ámbar de sodio (2150 K), pizarrón de ofertas (`OFERTAS · CERVEZA BIEN FRIA · FERNET`), afiches amarillos (`OFERTA YERBA 1KG $2990`, `PROMO FERNET + COCA`), neón `ABIERTO` y marquesina retroiluminada `SUPERMERCADO · AUTOSERVICIO · BEBIDAS · ALMACEN`.
- **Interior argentino auténtico:** piso de mosaico granítico moteado, fluorescentes industriales 5400 K, cartel colgante `BEBIDAS · VINOS`, cartel de fondo `ALMACEN · BEBIDAS · FIAMBRERIA`, góndolas repletas de paquetes de **Yerba Mate**, botellas de **Fernet**, frascos de **Dulce de Leche** y cajas, heladeras exhibidoras azuladas con gaseosas y latas de cerveza tras puertas de vidrio real (`Scene3D.pane`).
- **La Caja:** cajero detrás del monitor POS (`$14850`), bandeja de alfajores/caramelos, **Maneki-neko dorado** moviendo la patita y dos **farolillos chinos rojos** colgantes con iluminación cálida rubí-ámbar.
- **Personaje y cámara A24:** Martín esculpido con SDF y caminata articulada (empuja la puerta giratoria de vidrio al entrar y se detiene frente a la heladera), filmado en un **plano secuencia Steadicam de 6 s a 24 fps** (30 mm, f/2.4) con grade **Kodak Vision3 500T** (`CinemaGrade`).
- **Sonido procedural (48 kHz, BS.1770-4):** cuerdas nocturnas en Re menor (`Ensemble`), pasos sincronizados (vereda húmeda → mosaico), empuje de puerta, clásico timbre *ding-dong* del chino y zumbido sutil de 50 Hz de heladeras y fluorescentes.

---

## 🚀 Cómo renderizarlo

### Opción 1 — Google Colab (1 clic, resumible con Google Drive)
Hacé clic en el botón **Open in Colab** arriba (o abrí [`el_chino_colab.ipynb`](el_chino_colab.ipynb)):
1. Monta Google Drive para guardar cada frame (`f0.png`..`f143.png`) y retomar si se corta la sesión.
2. Instala automáticamente `clang-20`, `wgpu-native`, `FFmpeg 8.1` y `anomalyco/bloodshot`.
3. Te deja ajustar parámetros en vivo (`exposure`, `mist`, `wetness`, `neon_power`), resolución (`960x540`, `1280x720`, `1920x1080`) y `SPP`.

### Opción 2 — Linux local (PC multi-núcleo)
```bash
git clone https://github.com/gastonheinz/el-chino-bloodshot.git
cd el-chino-bloodshot
SIZE=1280x720 SPP=24 ./scripts/render_linux.sh all
```

### Opción 3 — Mac Apple Silicon (MetalRT ⚡ ~1–2 min en 1080p!)
```bash
git clone --depth 1 https://github.com/anomalyco/bloodshot.git
cp el_chino.blood bloodshot/src/examples/flagship/el_chino.blood
cd bloodshot
./scripts/bloodshot setup
./scripts/bloodshot build el_chino
./target/el_chino --set exposure=1.18 --set wetness=0.90 -o target/el_chino_1080p.mp4
```

### Parámetros ajustables sin recompilar (`--set`)
- `exposure` (default `1.18`) — exposición lineal de cámara
- `mist` (default `0.015`) — densidad de neblina nocturna exterior (`Air3D`)
- `wetness` (default `0.90`) — intensidad de charcos en la vereda
- `neon_power` (default `1.30`) — potencia lumínica de la marquesina y el neón `ABIERTO`
