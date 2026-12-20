<p align="center">简体中文 ｜ <a href="./readme.md" >English</a></p>

# MCSR AUTO CLIP

本脚本支持自动剪辑 1.16 RSG、Ranked 和 Draftout 比赛，并按条件投稿。
效果可参考：https://space.bilibili.com/1578160350
使用教程：https://www.bilibili.com/video/BV1zDBXBkETV

本项目基于 Python3.13、OBS websocket、biliup 和 FFmpeg 等技术实现 


## Draftout

在「玩家和模式」中开启 Draftout 比赛。剪辑条件和投稿条件分别设置，每一项都可按排位、快速游戏、自定义房间独立配置。仅处理 `gameMode=draftout` 的比赛。

默认只接受正常完赛且我方获胜的对局，最低得分为 0。开启「允许投降局」会同时接受 `finished` 和 `forfeited`。最低得分包含等于阈值的情况。只有先通过剪辑条件的比赛才会判断投稿条件，因此允许投稿的对局也要在剪辑条件中放行。

开启简介后，视频目录 `draftout/<比赛 ID>/info.json` 会收录完整面板和得分时间线。时间从开局算起，比分按我方在前显示。长简介用任务编号引用面板。OBS 回放缓存需覆盖比赛时长、额外时间和接口延迟。

## 快速开始

### ① 下载可执行文件

从release中下载 `mcsr auto clip.zip`，解压后会得到一个文件夹`main`。`main`文件夹中的文件是主程序。

### ② OBS 配置

1. OBS 中开启WebSocket服务器
   ```
   OBS菜单栏 -> 工具 -> WebSocket服务器设置 -> 启用。如果开启身份验证，在系统设置中填写相同密码。密码会以明文保存在本机配置文件中。
   ```
2. 启用回放缓存：
   ```
   OBS控制按钮 -> 设置 -> 输出 -> 回放缓存 -> 启用，设置一个合理的回放时长（这个时长是用于剪辑的原素材文件时长，因此需要大于你剪辑成片的长度）
   ```
3. 记录 websocket 连接信息（默认：`localhost:4455`）

### ③ 启动切片脚本

双击 `main` 文件夹下的 `main.exe`，然后单击 Windows 通知区域的 M 图标打开管理页面。在启动设置中填写玩家名称并选择视频目录，回到首页启动自动剪辑。关闭浏览器不影响任务，右键托盘图标选择退出程序才会结束进程。可以收藏管理页面，端口变化时从托盘重新打开。本地 API 无需令牌，本机其他进程也可以访问。

关于其他设置，可以在下文的的配置文件说明中找到更详细的解释。

尽力打出你的pace吧！

### ④ 备注

- **哔哩哔哩登录** 在系统设置或投稿历史中点击「扫码登录」，使用哔哩哔哩 App 扫码并在手机上确认。开启自动投稿后，如果没有凭据或登录状态失效，启动剪辑时会自动提示扫码。

- 如果遇到了任何bug，请尽量详细地描述复现这个bug的流程，如果能提供日志是更好的

---

## 从源代码开始

### 1. 安装依赖组件
#### ① OBS 配置
1. OBS 中开启WebSocket服务器
   ```
   OBS菜单栏 -> 工具 -> WebSocket服务器设置 -> 启用。如果开启身份验证，在系统设置中填写相同密码。密码会以明文保存在本机配置文件中。
   ```
2. 启用回放缓存：
   ```
   OBS控制按钮 -> 设置 -> 输出 -> 回放缓存 -> 启用，设置一个合理的回放时长（这个时长是用于剪辑的原素材文件时长，因此需要大于你剪辑成片的长度）
   ```
3. 记录 websocket 连接信息（默认：`localhost:4455`）


#### ②安装相关依赖
- 双击 `./src/install-requirements.bat` ，脚本会自动安装python包
- 安装 Rust stable（MSVC）和 Visual Studio C++ 生成工具，在项目根目录运行 `python tools/uploader/build_extension.py`，基于 biliup v1.3.8 构建 `src/mcsr_uploader.pyd`。

- 在 `src` 同目录下，需要包含一个 `assets` 文件夹，其中的内容包含：

```
assets
└───ffmpeg
    ├── bin
    │─────  ffmpeg.exe
    │─────  配套 DLL
    └─────  ffprobe.exe
```

#### ③运行
- 双击 `./src/start.bat`

### 2. 配置文件说明
 `config.json` 文件：

```json
{
  "player": {
    "name": "Cmeans",
    "uuid": "3affdb407396456abcca42dbeb102331"
  },
  "clip_setting": {
    "ranked": {
      "RANKED_MATCH": {
        "max_time": 720000,
        "seed_type": ["BURIED_TREASURE", "SHIPWRECK", "VILLAGE", "DESERT_TEMPLE", "RUINED_PORTAL"],
        "bastion_type": ["BRIDGE", "STABLES", "HOUSING", "TREASURE"]
      }
       // 其他模式配置...
    },
    "rsg": {
      "rsg.enter_nether": 0,
      "rsg.enter_bastion": 0,
      "rsg.enter_fortress": 0,
      "rsg.first_portal": 540000,
      "rsg.enter_stronghold": 660000,
      "rsg.enter_end": 720000,
      "rsg.credits": 900000
    }
  },
  "upload_setting": {
    // 上传配置同上...
  },
  "base_dir": "<桌面>/mcsr videos",
  "lang": "en",

  "host": "localhost",
  "port": 4455,

  "auto_start": true,
  "use_cover": false, 
  "use_description": false,
  "use_upload": false,
  "use_rsg_pb": false,
  "extra_seconds_ranked": 15,
  "extra_seconds_draftout": 15,
  "extra_seconds_rsg": 0,
  "wait_for_datapack": 20,
  
  "clean_raw_file": true,
  "use_death_clip": true, 
  "ranked_job": true,
  "rsg_job": true,
  "death_clip_duration": 20,
  "death_clip_ahead_seconds": 0
}
```
该文件位于 `C:\Users\<用户名>\AppData\Roaming\mcsr auto clip` 文件夹中

#### 配置字段说明
| 字段                               | 类型      | 说明                                                                       |
|----------------------------------|---------|--------------------------------------------------------------------------|
| `player`                         | Object  | 玩家信息                                                                     |
| `player.name`                    | String  | Minecraft 游戏昵称                                                           |
| `player.uuid`                    | String  | 玩家 UUID(不要带'-')，可以从这里查：<br/>https://mcsrranked.com/api/users/{your_name} |
| `clip_setting`                   | Object  | 视频切片规则                                                                   |
| `upload_setting`                 | Object  | 视频上传规则                                                                   |
| `ranked.MATCH_TYPE.max_time`     | Number  | 最大允许时长（毫秒）                                                               |
| `ranked.MATCH_TYPE.seed_type`    | Array   | 有效主世界类型白名单                                                               |
| `ranked.MATCH_TYPE.bastion_type` | Array   | 有效猪堡类型白名单                                                                |
| `rsg.rsg.enter_nether`           | Number  | rsg进下界最大允许时长（毫秒）                                                         |
| `rsg.rsg.enter_bastion`          | Number  | rsg进猪堡最大允许时长（毫秒）                                                         |
| `rsg.rsg.enter_fortress`         | Number  | rsg阴森的要塞最大允许时长（毫秒）                                                       |
| `rsg.rsg.first_portal`           | Number  | rsg盲传最大允许时长（毫秒）                                                          |
| `rsg.rsg.enter_stronghold`       | Number  | rsg隔墙有眼最大允许时长（毫秒）                                                        |
| `rsg.rsg.enter_end`              | Number  | rsg进末地最大允许时长（毫秒）                                                         |
| `rsg.rsg.credits`                | Number  | rsg结束最大允许时长（毫秒）                                                          |
| `base_dir`                       | String  | 工作目录路径                                                                   |
| `lang`                           | String  | 语言，目前支持`zh_CN`                                                           |
| `host`                           | String  | OBS websocket 主机地址                                                       |
| `port`                           | Number  | OBS websocket 端口                                                         |
| `auto_start`                     | Boolean | 是否自动启动脚本                                                                 |
| `use_cover`                      | Boolean | 保存回放后截取 OBS 当前输出场景作为封面底图。截图失败时继续剪辑和投稿，不上传自定义封面。 |
| `use_description`                | Boolean | 是否生成视频简介                                                                 |
| `use_upload`                     | Boolean | 是否启用上传至哔哩哔哩                                                              |
| `use_rsg_pb`                     | Boolean | 是否启用rsg_pb检测功能                                                           |
| `extra_seconds_ranked` | Number | Ranked 和死亡剪辑在原区间前后各增加的秒数，默认各 15 秒。 |
| `extra_seconds_draftout` | Number | Draftout 比赛首尾各增加的秒数，默认各 15 秒。 |
| `extra_seconds_rsg` | Number | RSG 首尾各增加的秒数，默认 0。负数表示两端各裁掉相应秒数。 |
| `wait_for_datapack`              | Number  | rsg完成一场速通后，会等待一段时间再结束录像，期间可以输入种子、datapack list等。默认值为30（秒）                |
| `clean_raw_file`                 | Boolean | 是否要清理原始文件                                                                |
| `use_death_clip`                 | Boolean | 是否启用死亡切片                                                                 |
| `ranked_job`                     | Boolean | 是否启用ranked切片功能                                                           |
| `rsg_job`                        | Boolean | 是否启用rsg切片功能                                                              |
| `death_clip_duration`            | Number  | 死亡切片时长（秒）                                                                |
| `death_clip_ahead_seconds`       | Number  | 切片起始点的提前时间量                                                              |

 - `clip_setting` 和 `upload_setting` 中的字段是相互对应的
 - 其中，`upload_setting` 中的最大允许时长一定是小于等于 `clip_setting` 中的最大允许时长，否则没有意义

---

 - `./scripts/concat.bat` 是用于合并所有死亡切片的脚本，在 `death_clip` 文件夹下，双击运行，会产生`output.mp4`

---

 `pb.json` 文件：
存储你的pb信息，该文件位于 `C:\Users\<用户名>\AppData\Roaming\mcsr auto clip` 文件夹中
```json
{
   "rsg.first_portal": {
        "id": 0,
        "igt": 0,
        "bvid": null,
        "time": 0
   }
   // 其他配置...
}
```

#### 配置字段说明
| 字段     | 类型     | 说明                 |
|--------|--------|--------------------|
| `id`   | int    | paceman中，本场速通的世界id |
| `igt`  | int    | igt，单位毫秒，默认0       |
| `bvid` | String | 本次pb对应的视频          |
| `time` | int    | 打出本次pb的时间，时间戳，单位秒  |


### 3. 目录结构
项目启动后。会在目录中产生
- `logs/` ，用于脚本输出日志文件
- `rsg/` ，存储所有 1.16 any% 速通视频。视频按 ID 分目录保存。`video.mp4`
- `ranked/` ，存储所有 ranked 速通比赛视频。视频按 ID 分目录保存。`video.mp4`
- `death_clip/` ，用于存储所有死亡切片。视频按日期保存。产生`match[<比赛ID>]<时间节点>.mp4`文件。日期目录下还会产生`filelist.txt`文件，这是用于合并所有切片用到的文件。
- `up_history.json`上传记录
```
工作目录/
├── logs/                  # 日志文件夹
│   └── mcsr_auto_clip_YYYYMMDD.log
├── rsg/                   # 视频存储
│   └── <世界ID>/
│       ├── video.mp4
│       ├── bg.jpg
│       ├── cover.jpg
│       └── info.json
├── ranked/                # 视频存储
│   └── <比赛ID>/
│       ├── video.mp4
│       ├── bg.jpg
│       ├── cover.jpg
│       └── info.json
├── death_clip/            # 死亡切片
│   └── YYYYMMDD/          # 按日期分类
│       ├── match[<比赛ID>]<时间节点>.mp4
│       ├── concat.bat     # 用于视频合并的脚本
│       └── filelist.txt   # 视频列表，用于快速合并视频
└── up_history.json        # 上传记录
```
