# 星尘标尺：多普勒效应在北斗卫星导航系统中的应用（Stardust Ruler）

**全链路纯代码驱动 + Blender 4.2 LTS Cycles GPU 光线追踪 + Practical-RIFE v4.25 60fps 升格 + 分区羽化 Real-ESRGAN 4K 超分的硬核科学可视化短片开源工程**

本仓库完整开源 3 分钟（`180.0 s` / `10,800` 帧 `3840x2160@60fps`）科学纪录短片《星尘标尺：多普勒效应在北斗卫星导航系统中的应用》的全部前端三维物理仿真代码、Blender Cycles 光追场景脚本、云端 GPU 超分与光流补帧管线、以及程序化配乐混音工程。

## 1.作品简介与核心技术亮点

1.纯代码双引擎确定性渲染：通过 `src/main.js` 统一时间轴调度 `Three.js (WebGL)` 与 `Canvas2D`，以纯函数 `window.renderAt(t)` 在毫秒级时间戳上锁定每一帧的物理状态、磨砂光学玻璃公式铭牌、音乐节拍呼吸（`75.95 BPM`）与无边界光晕转场（`crossfade`、`matchcut`、`flash`）。
2.Blender 4.2 LTS Cycles CUDA/OptiX 真三维光追底板：四套独立可移植的 Python 场景生成器在云端 GPU 上产出高动态范围 `AgX` 实景序列，涵盖 8K NASA 地球与双层瑞利散射体积大气、微褶皱黄金 MLI 北斗三号星体、蓝宝石光学谐振腔、黄金时刻湿润 PBR 跨海斜拉大桥与物理 Nishita 夕照露天矿山。
3.数学锁死 `0.00 px` 跨引擎投影同步：Blender 与 Three.js 严格共享同一套手性映射变换 `Three.js (x_t, y_t, z_t) = Blender (x_b, z_b, -y_b)`、传感器 FOV 公式与逐帧相机轨迹，令 Three.js 渲染的 L 波段电磁波前、四星体积星光柱、六边形蜂窝护盾与欺骗脉冲环在透视运动中严丝合缝锁定目标。
4.Practical-RIFE v4.25 整数倍 60fps 光流升格与分区余弦羽化 4K 超分：Blender 30fps 光追序列经双向 TTA 精确 `2.0x` 升格至 `60.000 fps`（奇数帧保留光追原值，偶数帧由光流合成）；整片 4K 升格采用 `Act 0 / Act 8` 纯 Lanczos-3 护字与主体视口 `y in [140, 880]` 余弦羽化 Real-ESRGAN x4v3 混合推理，避免神经网络扭曲公式与文字笔画。
5.程序化声学合成与 `-14 LUFS` 侧链母带：内置 16 段时间窗自校准口播脚本、随多普勒几何实时变频的警笛声波、基于节拍网格的低频脉冲音效，以及两遍 EBU R128 `-14 LUFS` 侧链闪避混音管线。

## 2.全片 9 幕物理知识点拆解（0.0s至180.0s）

|幕次|时间区间|幕名|核心物理方程与科学要点|核心视觉与渲染方案|
|---|---|---|---|---|
|Act 0|0.0s-6.0s|开场手稿宣言|以古典天文测绘卷轴引入 21,528 km 轨道标尺|Canvas2D 黄铜星盘、轨道手稿与鎏金主标题|
|Act 1|6.0s-22.0s|声波多普勒起源|声源高速运动导致迎面波前压缩蓝移、背离拉伸红移|Cycles 雨夜湿地柏油街景 + Three.js 10层 3D 声波墙与实时示波器|
|Act 2|22.0s-44.0s|北斗轨道电磁波前|`v_sat = sqrt(GM_E / (R_E + h)) = 3.779 km/s`，`f_d = -(f_0 / c) * v_los`|Cycles 8K 地球与瑞利蓝光体积大气 + BDS-3 螺旋阵列 + L 波段波前壳|
|Act 3|44.0s-68.0s|相对论原子钟频偏|广义快 `+46.35 us/d`、狭义慢 `-6.87 us/d`、净偏 `+39.48 us/d`（日差 `11.84 km`）|Cycles 蓝宝石光腔/铜亥姆霍兹线圈拉远至原子钟星体 + 双磨砂数字时钟卡|
|Act 4|68.0s-92.0s|双频过境S型演化|`B1C` 静态最大频移 `±4.54 kHz`，正天顶过零瞬时变化率 `-0.797 Hz/s`|Canvas2D 高亮羊皮纸坐标图 + 实时星下点过境切线追踪|
|Act 5|92.0s-116.0s|四星联合三维测速|`z = H * x_v + eps` 解耦本地晶振频漂 `c * df`，实现 `1-5 cm/s` 测速|Cycles 一镜到底：三轨 Walker 星座穿云俯冲至湿沥青跨海大桥 + 水晶误差椭球坍缩|
|Act 6|116.0s-140.0s|二维捕获与Hatch滤波|`-130 dBm` 弱信号下 `Sinc` 时频二维捕获与多普勒积分载波平滑伪距|Three.js 3D `Sinc(tau, f_d)` 能量山峰 + 动态 Hatch 噪声收敛曲线|
|Act 7|140.0s-164.0s|多普勒反欺骗盾|单天线共线矢量 `e_sp` 无法伪造四星立体投影，`T_d > chi^2` 毫秒拦截|Cycles 夕照露天矿山 3 矿卡与 SDR 铁塔 + Three.js 六边形蜂窝护盾击碎伪波|
|Act 8|164.0s-180.0s|星穹总结与致谢|经典多普勒定律从声学迈向大国北斗高精度时空体系|Canvas2D 极光星环礼堂 + 磨砂光学玻璃致谢铭牌|

## 3.核心制作方法全揭秘

### 3.1 Three.js + Canvas2D 双引擎确定性架构

`tools/render.mjs` 启动本地静态服务器并通过 Puppeteer 控制无头 Chrome/Chromium，逐帧注入全局时间 `t = frame / 60.0` 调用 `window.renderAt(t)`。每幕模块遵循统一的 `prepare(t, meta)` 与 `renderAt(ctx, local)` 契约：底层以 `toneMapped: false` 无损绘制 Blender `AgX` 光追底板，中层在对齐同一组相机内参的 Three.js 场景中叠加三维矢量物理波前与粒子场，顶层通过 Canvas2D 绘制高对比磨砂玻璃数学公式铭牌与电影字幕。

### 3.2 Blender 4.2 Cycles 光追与 OPTIX 提速策略

四份脚本（`blender/build_*_cycles.py`）均自动探测 `OPTIX -> CUDA -> CPU` 并启用 GPU `OPENIMAGEDENOISE`（`RGB_ALBEDO_NORMAL` 通道）、自适应采样（`noise_threshold = 0.035`）、`use_persistent_data = True` 与物理运动模糊（`motion_blur_shutter = 0.5`）。针对体积云、矿坑夕照薄雾与地球瑞利散射大气层，采用单次散射（`volume_bounces = 0`、`volume_step_rate = 3.0`）配合低幅度物理自发光散射补偿，在保留黄金时刻边缘透射质感的同时实现 6至8 倍渲染提速。

### 3.3 相机与世界坐标系 `0.00 px` 数学锁死（以第 7 幕为例）

Blender 采用右手 `Z` 向上坐标系，Three.js 采用右手 `Y` 向上坐标系。两者之间的无误差坐标变换矩阵为：

```text
Three.js (x_t, y_t, z_t) = Blender (x_b, z_b, -y_b)
```

同时水平传感器与焦距必须严格同步。当 Blender 设为 `lens = 28 mm`、`sensor_width = 36 mm`（`HORIZONTAL` 适配）且画幅为 `16:9` 时，Three.js 透视相机的垂直视场角精确锁定为：

```javascript
const CAM_FOV_DEG = (2 * Math.atan((36.0 / (16.0 / 9.0)) / (2.0 * 28.0)) * 180.0) / Math.PI; // 39.7594°
```

在 `blender/build_mine_3d_cycles.py` 与 `src/scenes/scene07_antispoof.js` 中，极坐标露天矿坑地形函数 `evalMineZWithRoad`、螺旋运矿道路采样 `roadPointB`、三台矿卡行程区间（`[0.76,0.96]`、`[0.56,0.74]`、`[0.42,0.58]`）及右山脊欺骗塔塔尖坐标 `(22.8, 15.0, z + 9.20)` 保持逐浮点一致（双精度误差 `< 1e-14`），并在 Blender 中逐帧烘焙 `LINEAR` 关键帧消除样条插值漂移。

### 3.4 Practical-RIFE v4.25 60fps 升格与分区羽化 4K 超分

1.精确 2.0x 整数倍光流补帧（`tools/colab_cycles_a100_factory.py`）：`Practical-RIFE v4.25` 以全分辨率 `scale = 1.0` + 双向 TTA 推理生成中间帧，输出序列奇数帧 100% 保持 Cycles 原始光追真值，偶数帧为高精度双向光流中点插值，消除常规抽帧插值带来的周期性卡顿。
2.分区余弦羽化 4K 超分护字（`tools/colab_full_film_render_and_master.py`）：直接对整帧运行超分模型会使静态文字、角标与公式边缘产生锐化伪影。本管线在 GPU 上构建全帧可分离 Lanczos-3 缩放矩阵将 `1920x1080` 升至 `3840x2160`，同时仅裁剪主视口内容带 `y in [120, 900]` 经混合权重 `Real-ESRGAN x4v3`（`0.72 * general + 0.28 * wdn`）推理后再降采至 `4K` 对应区域，并在上下边界 `80 px` 过渡区内以余弦函数平滑融合（`Act 0` 与 `Act 8` 纯文字幕次权重强制设为 `0.0`）。

### 3.5 程序化音频合成与 `-14 LUFS` 侧链母带

`audio/make_cinema_score.py` 按 9 幕和声进行生成 180 秒交响电声铺底与第 1 幕真实多普勒变频警笛；`audio/make_vibe_sfx.py` 对齐 `audio/beat_markers.json` 节拍生成脉冲鼓点、转场重击与第 7 幕 `1.8 Hz` 欺骗脉冲微警；`audio/make_narration_all.py` 按时间窗自动调节语速合成 16 段解说并对齐 `.srt`；最后经 `audio/mix.py` / `audio/mix_vibe_master.py` 执行 `sidechaincompress` 动态避让与两遍 `loudnorm (I=-14 LUFS, TP=-1.5 dBFS)` 标准化输出。

## 4.仓库目录结构

```text
stardust-ruler-beidou-doppler/
├── package.json                               # Node.js 渲染与脚本入口
├── LICENSE                                    # MIT 开源协议
├── public/
│   ├── index.html                             # 渲染宿主页面
│   └── timeline.json                          # 9 幕时间线、转场与字幕配置
├── src/
│   ├── main.js                                # 双引擎调度器、光学转场与字幕渲染
│   ├── kit.js                                 # 数学缓动、随机数与基础转场工具
│   ├── studio/                                # 节拍时钟、材质、粒子、底板加载与磨砂铭牌
│   └── scenes/                                # Act 0 至 Act 8 全 9 幕独立场景模块
├── blender/
│   ├── build_street_cycles.py                 # Act 1 雨夜街道 Cycles 场景生成器
│   ├── build_space_3d_cycles.py               # Act 2 轨道 & Act 5 穿云跨海大桥生成器
│   ├── build_atomic_clock_cycles.py           # Act 3 蓝宝石光腔与原子钟卫星生成器
│   └── build_mine_3d_cycles.py                # Act 7 夕照露天矿山 Cycles 场景生成器
├── audio/
│   ├── beat_markers.json                      # 75.95 BPM 节拍时间点索引
│   ├── make_cinema_score.py                   # 180s 多普勒交响电声配乐与警笛合成
│   ├── make_vibe_sfx.py                       # 节拍脉冲、转场与物理交互音效合成
│   ├── make_narration_all.py                  # 16 段解说时间窗校准与 SRT 生成
│   ├── mix.py                                 # Sidechain 闪避混音与 -14 LUFS 标准化
│   └── mix_vibe_master.py                     # 两遍 loudnorm 精校母带脚本
└── tools/
    ├── _server.mjs / serve.mjs                # 本地 HTTP 静态服务与实时时间轴预览器
    ├── shot.mjs / sheet.mjs                   # 单帧抓拍与多时间戳接触表抽检
    ├── render.mjs / encode.mjs                # 逐帧捕获与 FFmpeg BT.709 封装
    ├── qa.py / clean_mp4_meta_and_lufs.py     # 帧质检、元数据清理与响度核验
    ├── colab_cycles_a100_factory.py           # 云端 Blender Cycles + RIFE 60fps 工厂
    ├── colab_full_film_render_and_master.py   # 云端全片渲染与分区羽化 4K60 母带管线
    └── beidou_a100_cycles_ultra.ipynb         # Colab 一键执行 Notebook
```

## 5.快速复现指南

### 5.1 环境准备

1.Node.js 20+ 与 Chrome / Chromium（用于 WebGL + Canvas2D 逐帧渲染）。
2.Python 3.10+（推荐安装 `numpy`、`scipy`、`soundfile`、`pillow`、`edge-tts`、`torch`、`spandrel`）。
3.Blender 4.2 LTS（用于渲染 Act 1/2/3/5/7 的 Cycles 光追底板，支持 NVIDIA OptiX / CUDA）。
4.FFmpeg & FFprobe（支持 `h264_nvenc` 或 `libx264` 与 `ebur128` 滤镜）。
5.外部纹理资产：本仓库不含大体积二进制贴图，请从 [NASA Visible Earth](https://visibleearth.nasa.gov/) 与 [Poly Haven (CC0)](https://polyhaven.com/) 获取 8K 地球纹理（`earth_day_8k.jpg`、`earth_night_8k.jpg`、`earth_normal_8k.tif`、`earth_specular_8k.tif`、`earth_clouds_8k.jpg`）、夕照/夜景 HDRI（`hdri_belfast_sunset_puresky_2k.hdr`、`hdri_shanghai_bund_2k.hdr` 等）及 2K PBR 贴图（`pbr_asphalt_02_*`、`pbr_rock_face_03_*`、`pbr_red_laterite_soil_stones_*`）置于本地 `assets/` 目录并通过 `--assets-dir` 指定。

### 5.2 本地调试与渲染命令

```bash
# 1. 安装前端依赖并启动实时时间轴预览
npm install
npm run preview

# 2. 单帧抽检或生成多时间戳接触表
node tools/shot.mjs 32.2 output/shot_act02.png
node tools/sheet.mjs --out output/sheet.png --times 3,15,32,55,80,108,125,152,172

# 3. 渲染 Blender 4.2 Cycles 光追底板（示例：第 2 幕与第 7 幕 4 帧快速预览）
blender -b -noaudio -P blender/build_space_3d_cycles.py -- --act 2 --assets-dir ./assets --out-dir ./inputs/blender_renders --samples 48 --preview
blender -b -noaudio -P blender/build_mine_3d_cycles.py -- --assets-dir ./assets --out ./inputs/blender_renders/act07_mine --samples 48 --preview

# 4. 合成配乐、音效、解说并执行 -14 LUFS 侧链母带混音
python audio/make_cinema_score.py
python audio/make_vibe_sfx.py
python audio/make_narration_all.py
python audio/mix.py --bgm audio/bgm_sfx_raw.wav --sfx audio/vibe_sfx_track.wav --voice audio/narration_track.wav --out audio/master_voiced.wav

# 5. 全片逐帧渲染、质检与编码封装
node tools/render.mjs --from 0 --to 10799 --workers 1 --dir frames --resume
python tools/qa.py frames
node tools/encode.mjs frames output/stardust_ruler_1080p60.mp4 audio/master_voiced.wav
python tools/qa.py output/stardust_ruler_1080p60.mp4
```

### 5.3 云端 GPU（Colab）全流程

若使用 Google Colab（A100 / L4 / G4），可直接运行 `tools/beidou_a100_cycles_ultra.ipynb` 或依次执行：

```bash
python3 tools/colab_cycles_a100_factory.py env
python3 tools/colab_cycles_a100_factory.py preview
python3 tools/colab_cycles_a100_factory.py render
python3 tools/colab_cycles_a100_factory.py rife
python3 tools/colab_full_film_render_and_master.py --workers 8
```

## 6.致谢与开源协议

本项目基于 [MIT License](LICENSE) 开源。行星影像素材致谢 NASA Earth Observatory / Visible Earth，环境 HDRI 与地面/岩石 PBR 材质致谢 Poly Haven（CC0 公共领域）。欢迎在遵守协议的前提下二次创作、复现与交流物理可视化方法！
