# Architecture

Diagram: `diagram.*` in this folder (not added yet).

## Components

| Component | Where | Notes |
|-----------|-------|-------|
| Workflow | this repo | Not built yet |
| Ollama | `vivobook:11434`, Docker | One model loaded, one request at a time, 8192 context |

## Host

AMD Ryzen 5 5600H (6 cores, 12 threads), 16 GB RAM. The Vega iGPU is not used, so inference runs on CPU.

## Models

| Model | Role | Speed on host |
|-------|------|---------------|
| `qwen3:4b` | Default. Text and tool calls | 14 tok/s, 4 s load |
| `nemotron-3.5-bolt:e4b` | Images and audio only | 6 to 9 tok/s, 10 s load |

Switching models reloads them, so a workflow should stay on one model where it can. `qwen3:4b` can print its reasoning even with `think: false`; strip it from output.
