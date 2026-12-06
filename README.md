# 河南省地级行政区划 2D 模型

> 线上地址：**https://ggbondyzh.github.io/henan-map/**
> 一个纯静态、零依赖、可离线运行的交互式河南行政区划模型。

## 这是什么

基于真实行政区划矢量数据构建的**两级嵌套 2D 模型**：

- **省级视图**：中原文化五大子文化区拼成的河南轮廓（不含市界）
- **分区视图**：点任一文化分区 → 该分区展开到市级，其余分区保持分区图形态
- **市级视图**：点任一城市 → 选中高亮，并显示该市的文化坐标

## 数据与配色

| 项 | 来源 |
|---|---|
| 边界 | [DataV.GeoAtlas](https://datav.aliyun.com/portal/school/atlas/area_selector) 河南省行政区划 GeoJSON（WGS84） |
| 投影 | 墨卡托投影（Web Mercator） |
| 配色 | 由原始河南地图扫描件逐市取色还原（郑州淡紫粉、洛阳淡桃、开封/平顶山/信阳米黄、三门峡/安阳/焦作/许昌/驻马店绿、新乡/周口橙黄、济源土黄…） |
| 分区边界 | 成员城市多边形的真实并集（shapely 计算），非描边拼接 |
| 标注定位 | 最大内切点算法 + 人工微调，保证每个地名落在自己图块内 |

## 文化分区（五大子文化区）

| 方位板块 | 子文化区 | 成员市 |
|---|---|---|
| 豫北 | 河内文化区 | 安阳、鹤壁、新乡、濮阳、焦作、济源 |
| 豫西 | 河洛文化区 | 洛阳、三门峡、平顶山 |
| 豫中 | 天中文化区 | 郑州、许昌、漯河 |
| 豫东 | 黄淮文化区 | 开封、商丘、周口 |
| 豫南 | 楚文化区 | 南阳、信阳、驻马店 |

## 目录结构

```
index.html              模型本体（单文件自包含：SVG + JS + 数据全部内联）
favicon.svg             用五大文化分区真实轮廓生成的省徽图标
henan_2d_model.geojson  18 个市级图块矢量数据（WGS84），页面「下载数据」按钮指向它
部署说明.md             各平台部署操作步骤
src/
  build_model.py        生成脚本：GeoJSON → 投影 → 路径 → 注入模板 → 输出
  model_simple.html     页面模板（数据以 /*__DATA__*/ 占位符注入）
  henan_full.json       边界源数据
```

## 重新生成与更新线上站点

```powershell
pip install numpy shapely
python src\build_model.py                 # 重新生成 index.html 与 geojson
pwsh -File deploy_github.ps1 -Repo henan-map -User ggbondyzh
```

推送后 GitHub Pages 自动重新构建（约 1–2 分钟），无需任何其他设置。

> 注：本机 Watt Toolkit 会劫持 `github.com:22/443` 导致 SSH 公钥认证失败，
> 部署脚本已改走 `ssh.github.com:443`（用 `HostName` 覆盖，不修改全局 ssh 配置）。

## 数据字段（GeoJSON properties）

- `level`：`city`
- `parent`：河南省
- `color`：原图取色（HEX）
- `board_culture`：方位板块（豫北/豫西/豫中/豫东/豫南）
- `sub_culture`：子文化区（河内/河洛/天中/黄淮/楚文化区）
- `cult_tags`：该市文化坐标（代表遗址、古国都城、文化符号）

## 交互说明

- 点击地图分区 / 顶部标签 / 右侧条目 → 进入该分区
- 点击城市 → 选中，右栏显示文化坐标
- 返回分区视图：左上角「← 返回分区图」、底部面包屑、Esc 键、点击省外空白
- 滚轮缩放、拖动平移、「拼接 / 拆分」切换图块
