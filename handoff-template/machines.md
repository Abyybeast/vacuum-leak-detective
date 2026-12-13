# Machines

Last probed: (fill in after running `uv run vld info` on each machine)

| | Laptop | Mac mini |
|---|---|---|
| Name | HP Victus (Windows) | Afifs-Mac-Mini (macOS) |
| LAN address | — | 192.168.0.199 (reserve it in the router) |
| Always on | No | Yes, headless, RustDesk + SSH |
| CPU / cores | unknown | Apple M6, unknown cores |
| GPU | unknown (check `nvidia-smi`) | M6 integrated (Metal) |
| RAM | unknown | 16 GB |
| handoff path | D:\handoff | unknown (check Syncthing on the Mac) |
| Exclusive tools | AutoCAD + AutoCAD MCP, Claude Code | always-on jobs (tmux) |

## Benchmark log

| date | task | machine | n scenarios | workers | duration | notes |
|---|---|---|---|---|---|---|

## Render benchmark (Blender)

| date | scene | mode | machine | device | resolution | samples | frames | sec/frame | wall-clock | notes |
|---|---|---|---|---|---|---|---|---|---|---|

## Split-render experiment

| date | frames | A laptop alone | B Mac alone | C both in parallel | split (laptop/Mac) | speed-up min(A,B)/C | notes |
|---|---|---|---|---|---|---|---|
