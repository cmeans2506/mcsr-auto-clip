<p align="center">English ｜ <a href="./readme_zh_CN.md" >简体中文</a></p>

# MCSR AUTO CLIP

This script automatically clips 1.16 RSG runs, Ranked matches and Draftout matches. It can upload clips that meet your posting criteria.

  * **Demo:** [Bilibili Space](https://space.bilibili.com/1578160350)
  * **Tutorial:** [Bilibili Video](https://www.bilibili.com/video/BV1zDBXBkETV)

This project is built using **Python 3.13**, **OBS WebSocket**, **biliup**, and **FFmpeg**.

## Draftout

Enable Draftout under Player & modes. Set clip and upload rules separately for Competitive, Quick play and Lobby. Only Draftout boards qualify. Each queue defaults to finished wins with a minimum score of zero. You can include forfeits, allow losses or set an inclusive minimum score. Uploads must also pass the clip rules.

Enable descriptions to include the numbered board and scoring timeline in `draftout/<match ID>/info.json`. Times start at match start and the configured player's score appears first. Long timelines refer to tasks by board number. Allow enough OBS replay time for the entire match, offset and API delay.

-----

## Quick Start

### 1\. Download Executable

Download `mcsr auto clip.zip` from the Releases page. Extract it to find the `main` folder, which contains the main program.

### 2\. OBS Configuration

1.  **Enable WebSocket Server:**
      * Go to OBS Menu -\> Tools -\> WebSocket Server Settings.
      * Check **Enable WebSocket Server**.
      * Set **Server Port** (default: `4455`).
      * If authentication is enabled, enter the same password in System settings. The local config file stores it in plain text.
2.  **Enable Replay Buffer:**
      * Go to Settings -\> Output -\> Replay Buffer.
      * Check **Enable Replay Buffer**.
      * Set a **Maximum Replay Time** (this is the source duration for clips; ensure it is longer than your desired final clip length).

### 3\. Launch the Script

Run main.exe, then click the M icon in the Windows notification area. In Launch settings, enter your player name and select the video folder. Start clipping from Overview or the tray. Closing the browser leaves the application running. Right-click the icon and choose Exit to quit. You can bookmark the dashboard. If the port changes, reopen it from the tray. The local API requires no token and is accessible to other processes on this computer.

For advanced settings, refer to the `Configuration Guide` below. Good luck with your pace\!

### 4\. Notes

  * **Bilibili login** Open System Settings or Upload History and choose Sign in with QR. Scan with the Bilibili app and confirm on your phone. With automatic uploads enabled, starting clipping also prompts for missing or invalid credentials.
  * **Bug Reports:** If you meet bugs, please describe the reproduction steps in detail and provide log files if possible.

-----

## Build from Source

### 1\. Requirements & Setup

#### OBS Configuration

Follow the same steps above.

#### Dependency Installation

  * Double-click `./src/install-requirements.bat` to install necessary Python packages.
  * Install Rust stable (MSVC) and Visual Studio C++ Build Tools. From the project root run `python tools/uploader/build_extension.py` to build `src/mcsr_uploader.pyd` from biliup v1.3.8.

  * Ensure an `assets` folder exists in the same directory as `src` with the following structure:

```text
assets
└───ffmpeg
    ├── bin
    │─────  ffmpeg.exe
    │─────  shared DLLs
    └─────  ffprobe.exe
```

#### Running

  * Double-click `./src/start.bat`.

-----

### 2\. Configuration Guide

The `config.json` file is located at:
`C:\Users\<Username>\AppData\Roaming\mcsr auto clip`

#### JSON Structure Example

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
      // other mode settings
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
    // upload setting is the same as above...
  },
  "base_dir": "<desktop>/mcsr videos",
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

### Configuration Field Descriptions

| Field                            | Type    | Description                                                                                                           |
|:---------------------------------|:--------|:----------------------------------------------------------------------------------------------------------------------|
| `player`                         | Object  | Player information.                                                                                                   |
| `player.name`                    | String  | Minecraft in-game nickname.                                                                                           |
| `player.uuid`                    | String  | Player UUID (without hyphens `-`). Can be retrieved from: `https://mcsrranked.com/api/users/{your_name}`              |
| `clip_setting`                   | Object  | Rules for video clipping.                                                                                             |
| `upload_setting`                 | Object  | Rules for video uploading.                                                                                            |
| `ranked.MATCH_TYPE.max_time`     | Number  | Maximum allowed time (ms).                                                                                            |
| `ranked.MATCH_TYPE.seed_type`    | Array   | Whitelist of valid Overworld seed types.                                                                              |
| `ranked.MATCH_TYPE.bastion_type` | Array   | Whitelist of valid Bastion types.                                                                                     |
| `rsg.rsg.enter_nether`           | Number  | RSG: Max allowed time to enter the Nether (ms).                                                                       |
| `rsg.rsg.enter_bastion`          | Number  | RSG: Max allowed time to enter the Bastion (ms).                                                                      |
| `rsg.rsg.enter_fortress`         | Number  | RSG: Max allowed time to enter the Fortress (ms).                                                                     |
| `rsg.rsg.first_portal`           | Number  | RSG: Max allowed time blind (ms).                                                                                     |
| `rsg.rsg.enter_stronghold`       | Number  | RSG: Max allowed time to enter the Stronghold (ms).                                                                   |
| `rsg.rsg.enter_end`              | Number  | RSG: Max allowed time to enter the End (ms).                                                                          |
| `rsg.rsg.credits`                | Number  | RSG: Max allowed time to finish the run (ms).                                                                         |
| `base_dir`                       | String  | Path to the working directory.                                                                                        |
| `lang`                           | String  | language，`zh_CN` is supported now                                                                                       |
| `host`                           | String  | OBS WebSocket host address.                                                                                           |
| `port`                           | Number  | OBS WebSocket port.                                                                                                   |
| `auto_start`                     | Boolean | Whether to automatically start the script.                                                                            |
| `use_cover`                      | Boolean | Capture the current OBS program scene after saving the replay. If capture fails, continue without a custom cover. |
| `use_description`                | Boolean | Whether to generate a video description.                                                                              |
| `use_upload`                     | Boolean | Whether to enable video uploading to bilibili.                                                                        |
| `use_rsg_pb`                     | Boolean | Whether to enable the RSG PB detection feature.                                                                       |
| `extra_seconds_ranked` | Number | Seconds added at each end of Ranked and death clips. Defaults to 15 per side. |
| `extra_seconds_draftout` | Number | Seconds added at each end of Draftout matches. Defaults to 15 per side. |
| `extra_seconds_rsg` | Number | Seconds added at each end of RSG clips. Defaults to 0. Negative values trim both ends. |
| `wait_for_datapack`              | Number  | Seconds to wait after an RSG run before stopping the recording (to show seeds, datapack lists, etc.). Default is 30s. |
| `clean_raw_file`                 | Boolean | Whether to delete the original raw video files after processing.                                                      |
| `use_death_clip`                 | Boolean | Whether to enable clipping for player deaths in mcsr ranked.                                                          |
| `ranked_job`                     | Boolean | Whether to enable the Ranked clipping task.                                                                           |
| `rsg_job`                        | Boolean | Whether to enable the RSG clipping task.                                                                              |
| `death_clip_duration`            | Number  | Duration of the death clip (seconds).                                                                                 |
| `death_clip_ahead_seconds`       | Number  | Time lead-in for the start of the death clip (seconds).                                                               |

---
> **Note:** Fields in `clip_setting` and `upload_setting` correspond to each other. Values in `upload_setting` must be less than or equal to `clip_setting` values.

-----
* `./scripts/concat.bat` is a script used to merge all death clips. 
Double-click the script in the `death_clip` folder to run; it will generate `output.mp4`.

---

### `pb.json` 
This file stores your Personal Best information and is located in the `C:\Users\<Username>\AppData\Roaming\mcsr auto clip` folder.

```json
{
   "rsg.first_portal": {
        "id": 0,
        "igt": 0,
        "bvid": null,
        "time": 0
   }
   // Other configurations...
}
```

#### Field Descriptions
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | int | The World ID of this run in Paceman. |
| `igt` | int | In-game time (IGT) in milliseconds (Default: 0). |
| `bvid` | String | The Bilibili video ID (BVID) corresponding to this PB. |
| `time` | int | The timestamp (in seconds) when this PB was achieved. |

---

### 3. Directory Structure
After the project starts, the following folders and files will be generated in the working directory:

* **`logs/`**: Stores script output log files.
* **`rsg/`**: Stores all 1.16 any% speedrun videos, grouped by ID. Files are named `video.mp4`.
* **`ranked/`**: Stores all Ranked speedrun match videos, grouped by ID. Files are named `video.mp4`.
* **`death_clip/`**: Stores all death clips grouped by date. Files are named `match[<Match ID>]<Timestamp>.mp4`. A `filelist.txt` is generated in the date directory for merging purposes.
* **`up_history.json`**: Upload history record.

#### Visual Structure:
```text
Working Directory/
├── logs/                  # Logs folder
│   └── mcsr_auto_clip_YYYYMMDD.log
├── rsg/                   # RSG video storage
│   └── <World ID>/
│       ├── video.mp4
│       ├── bg.jpg
│       ├── cover.jpg
│       └── info.json
├── ranked/                # Ranked video storage
│   └── <Match ID>/
│       ├── video.mp4
│       ├── bg.jpg
│       ├── cover.jpg
│       └── info.json
├── death_clip/            # Death clips
│   └── YYYYMMDD/          # Categorized by date
│       ├── match[<Match ID>]<Timestamp>.mp4
│       ├── concat.bat     # Script for video merging  
│       └── filelist.txt   # List used for fast video merging
└── up_history.json        # Upload history record
```

---
